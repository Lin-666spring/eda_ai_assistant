"""
通用 LLM API 客户端 — 兼容 OpenAI/DeepSeek/通义千问/智谱/Kimi 等厂商

支持两种配置方式：
1. 厂商预设：设置 LLM_PROVIDER=deepseek 自动填入 base_url 和 model
2. 手动指定：直接设置 LLM_BASE_URL / LLM_MODEL 覆盖预设
"""

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Optional, Generator, Callable

import requests

from ..constants import LLM_PROVIDER_PRESETS, DEFAULT_PROVIDER

logger = logging.getLogger(__name__)

# 429/5xx 是瞬态失败（限流/网关抖动），值得退避重试；4xx 参数类错误重试无意义。
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}
_RETRY_DELAYS = (1.5, 4.0)

# 进程级 LLM token 用量累计（供实验脚本读取）。
# 2026-10-08（P1-11）：多智能体审查 5 线程并发调用同一客户端，+= 不是原子
# 操作会丢计数 —— 用量读写统一走这把锁。
_USAGE_LOCK = threading.Lock()
_LLM_USAGE = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "calls": 0}


def _record_usage(usage) -> None:
    if not isinstance(usage, dict):
        return
    with _USAGE_LOCK:
        _LLM_USAGE["calls"] += 1
        for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
            v = usage.get(k)
            if isinstance(v, (int, float)):
                _LLM_USAGE[k] += int(v)


def get_total_usage() -> dict:
    """返回累计 token 用量与调用次数（副本）。"""
    with _USAGE_LOCK:
        return dict(_LLM_USAGE)


def reset_total_usage() -> None:
    with _USAGE_LOCK:  # 与其余读写同锁（2026-10-10 稳定性批）
        for k in _LLM_USAGE:
            _LLM_USAGE[k] = 0

# ══════════════════════════════════════════════════════
#  数据类
# ══════════════════════════════════════════════════════

@dataclass
class ChatRequest:
    """一次对话请求的参数对象"""
    messages: list[dict]
    temperature: float = 0.7
    # None = 不限制输出 token（不传该字段，由服务端按模型上限放开）。
    # 思考型模型的 reasoning 与正文共享输出预算：本地再设小上限会出现
    # 「思考烧光预算、正文为空」（2026-10-25 pcb_analysis 空回复根因：
    # glm-5.3-flash 对 8000 字符 PCB repr 思考 4095 token 顶格，
    # finish_reason=length 且 content=""，全程无异常）。思考时长改由
    # reasoning_effort 限制，见 _REASONING_EFFORT。
    max_tokens: Optional[int] = None
    stream: bool = False

    def build_payload(self, model: str, **extra_fields) -> dict:
        """构建 API 请求体"""
        base = {
            "model": model,
            "messages": self.messages,
            "temperature": self.temperature,
            "stream": self.stream,
        }
        if self.max_tokens is not None:
            base["max_tokens"] = self.max_tokens
        base.update(extra_fields)
        return base


@dataclass
class StreamToken:
    """流式响应的单个 token"""
    content: str = ""
    is_done: bool = False


# ══════════════════════════════════════════════════════
#  纯函数：响应解析
# ══════════════════════════════════════════════════════

def _extract_reply_text(response: dict) -> str:
    """从 API 响应中提取回复文本"""
    return response["choices"][0]["message"]["content"]


def _parse_tool_call_from_response(response: dict) -> dict:
    """从 API 响应中解析 Function Calling 结果"""
    tool_calls = response["choices"][0]["message"].get("tool_calls", [])
    if not tool_calls:
        return {"name": "", "arguments": {}}
    func = tool_calls[0]["function"]
    return {
        "name": func["name"],
        "arguments": json.loads(func["arguments"]),
    }


def _parse_stream_line(line: str) -> StreamToken:
    """解析单行 SSE 数据，返回 StreamToken"""
    if not line or not line.startswith("data: "):
        return StreamToken()
    data_str = line[6:]
    if data_str == "[DONE]":
        return StreamToken(is_done=True)
    try:
        data = json.loads(data_str)
        delta = data["choices"][0].get("delta", {})
        return StreamToken(content=delta.get("content", ""))
    except (json.JSONDecodeError, KeyError, IndexError):
        return StreamToken()


# ── 采样参数兼容 ──
# 新一代推理模型（如 OpenAI gpt-6-astra）已**移除** temperature / top_p /
# logprobs，传了会直接 400。与其为某个型号写死分支，不如在收到这类报错时
# 自动去掉采样参数重试一次（2026-09 适配）。
_SAMPLING_KEYS = (
    "temperature", "top_p", "top_k", "frequency_penalty", "presence_penalty",
)


def _strip_sampling_params(payload: dict) -> dict:
    return {k: v for k, v in payload.items() if k not in _SAMPLING_KEYS}


# ── 思考强度（reasoning effort）──
# 策略（2026-10-25）：不对 token 数做限制（payload 不带 max_tokens），
# 只限制思考强度。实测智谱 glm-5.3-flash 接受 OpenAI 风格 reasoning_effort：
#   low    → 思考几乎归零（近似关思考，违背「保留思考」的意图）
#   medium → 思考照常但封顶（真实 PCB 分析：1241 思考 token + 3453 字
#            正文，finish=stop），故取 medium。
# 白名单口径（2026-10-25 实测）：glm 生效；openai / openrouter 是
# 官方文档明确支持的同名参数；custom（自定义 OpenAI 兼容供应商）一并
# 注入，端点不认识时由 _open 的 400 降级重试自动去掉。
# 实测排除：qwen 接受该参数但完全无视（low 档思考量 2100 vs 无参数
# 1964，没有压低）；deepseek Key 失效无法验证，均不加入。
_REASONING_EFFORT = "medium"
_REASONING_EFFORT_PROVIDERS = {"glm", "openai", "openrouter", "custom"}


def _looks_like_unsupported_param(error_text: str) -> bool:
    """判断 400 报错是不是「不支持采样/思考强度参数」引起的。"""
    text = (error_text or "").lower()
    if not any(k in text for k in (
            "temperature", "top_p", "sampling", "logprobs", "reasoning_effort")):
        return False
    return any(
        marker in text
        for marker in ("unsupported", "not supported", "does not support",
                       "unrecognized", "unknown parameter", "extra fields",
                       "invalid", "removed")
    )


def _downgrade_unsupported_params(payload: dict, error_text: str) -> Optional[dict]:
    """按 400 报错指向去掉可降级参数（采样参数 / reasoning_effort）。

    返回去除后的 payload；报错与可降级参数无关、或报错提到的参数本就
    不在 payload 里时返回 None（不重试）。只删报错点名的参数，避免
    「因 temperature 400 却顺带丢掉 reasoning_effort」。
    """
    if not _looks_like_unsupported_param(error_text):
        return None
    text = (error_text or "").lower()
    drop = [k for k in (*_SAMPLING_KEYS, "reasoning_effort")
            if k in payload and k in text]
    if not drop:
        return None
    return {k: v for k, v in payload.items() if k not in drop}


def _safe_response_text(error: Exception) -> str:
    try:
        return (error.response.text or "")[:300]  # type: ignore[attr-defined]
    except Exception:
        return ""


# ══════════════════════════════════════════════════════
#  厂商预设解析
# ══════════════════════════════════════════════════════

def resolve_provider(
    provider: Optional[str] = None,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
) -> tuple[str, str]:
    """解析厂商预设：provider 提供默认值，base_url/model 可覆盖"""
    preset = LLM_PROVIDER_PRESETS.get((provider or DEFAULT_PROVIDER).lower())
    if preset is None:
        preset = LLM_PROVIDER_PRESETS[DEFAULT_PROVIDER]
    return (
        base_url or preset.base_url,
        model or preset.default_model,
    )


# ══════════════════════════════════════════════════════
#  客户端
# ══════════════════════════════════════════════════════

class LLMClient:
    """通用大语言模型 API 客户端 — 兼容 OpenAI/DeepSeek/通义千问/智谱/Kimi 等"""

    DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
    DEFAULT_MODEL = "deepseek-chat"
    HISTORY_MAX_TURNS = 20
    API_ENDPOINT = "/chat/completions"

    def __init__(
        self,
        api_key: str,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        tool_executor: Optional[Callable[[str, dict], str]] = None,
    ):
        self.api_key = api_key
        resolved_url, resolved_model = resolve_provider(provider, base_url, model)
        self.base_url = resolved_url
        self.model = resolved_model
        self.provider_name = provider or DEFAULT_PROVIDER
        self._history: list[dict] = []
        self.tool_executor = tool_executor
        # P1-11（2026-10-08）：_history 并发保护 —— 多智能体审查 5 线程
        # 共享同一租借客户端（33f8daa），历史读写需要互斥。
        self._history_lock = threading.Lock()

    @property
    def provider_label(self) -> str:
        """当前厂商的可读名称"""
        return self.provider_name

    # ── 公开方法 ──

    def chat(
        self,
        user_message: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        use_history: bool = False,
    ) -> str:
        """单轮对话（use_history=True 时附带已记录的历史）"""
        request = self._prepare_request(
            user_message, system_prompt, temperature, max_tokens, stream,
            use_history=use_history,
        )
        reply = self._execute(request)
        self._record_turn(user_message, reply)
        return reply

    def chat_with_history(
        self,
        user_message: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> str:
        """带历史的多轮对话"""
        request = self._prepare_request(
            user_message, system_prompt, temperature, max_tokens,
            use_history=True,
        )
        reply = self._execute(request)
        self._record_turn(user_message, reply)
        return reply

    def chat_stream(
        self,
        user_message: str,
        system_prompt: Optional[str] = None,
        on_token: Optional[Callable[[str], None]] = None,
        use_history: bool = False,
    ) -> str:
        """流式对话（use_history=True 时附带已记录的历史）"""
        request = self._prepare_request(
            user_message, system_prompt, stream=True, use_history=use_history,
        )
        reply = self._execute_stream(request, on_token)
        self._record_turn(user_message, reply)
        return reply

    def chat_multimodal(
        self,
        user_message: str,
        image_b64: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> str:
        """多模态对话 — 发送文本 + 图片给视觉 LLM

        Args:
            user_message: 用户文本（如 "帮我分析这张PCB"）
            image_b64: Base64 编码的图片 (data URI 或纯 base64)
            system_prompt: 系统提示词
        """
        request = self._prepare_multimodal_request(
            user_message, image_b64, system_prompt, temperature, max_tokens,
        )
        reply = self._execute(request)
        self._record_turn(user_message, reply)
        return reply

    def _prepare_multimodal_request(
        self,
        user_message: str,
        image_b64: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> ChatRequest:
        """构建多模态请求 — content 数组格式"""
        # 确保 image 是完整的 data URI
        if not image_b64.startswith("data:"):
            image_b64 = f"data:image/png;base64,{image_b64}"

        # 构建 content 数组
        content: list[dict] = [
            {"type": "text", "text": user_message},
            {"type": "image_url", "image_url": {"url": image_b64}},
        ]

        messages: list[dict] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": content})

        return ChatRequest(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
        )

    # [PLANNED] Agent Loop 接入 — 见 src/agent/tools.py 集成点注释
    def function_call(
        self,
        user_message: str,
        functions: list[dict],
        system_prompt: Optional[str] = None,
    ) -> dict:
        """Function Calling — 已就绪，待 Agent Loop 接入"""
        request = self._prepare_request(user_message, system_prompt)
        payload = request.build_payload(
            self.model,
            tools=[{"type": "function", "function": f} for f in functions],
            tool_choice="auto",
        )
        response = self._post(payload)
        return _parse_tool_call_from_response(response)

    def chat_with_tools(
        self,
        user_message: str,
        functions: list[dict],
        system_prompt: Optional[str] = None,
        on_token: Optional[Callable[[str], None]] = None,
        use_history: bool = False,
        max_iterations: int = 5,
    ) -> str:
        """多轮 Function Calling Agent Loop

        LLM 在每轮中决定调用工具或直接回复文本。工具执行结果会
        作为 tool 消息追加回对话，LLM 可以基于结果继续推理。

        Args:
            user_message: 用户输入
            functions: OpenAI 兼容的 function definitions
            system_prompt: 系统提示词
            on_token: 流式输出回调（最终文本回复时模拟流式 token 输出）
            use_history: 是否附带历史对话
            max_iterations: 最大工具调用轮数（防止无限循环）

        Returns:
            LLM 的最终文本回复
        """
        if self.tool_executor is None:
            raise RuntimeError(
                "LLMClient.tool_executor not set — Agent Loop requires a tool executor. "
                "Pass tool_executor=<callable> to LLMClient(...) or set client.tool_executor manually."
            )

        # 构建初始 messages（含历史 + 当前用户输入）
        messages: list[dict] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if use_history:
            with self._history_lock:
                messages.extend(self._history[-self.HISTORY_MAX_TURNS * 2:])
        messages.append({"role": "user", "content": user_message})

        iteration = 0
        last_results: list[str] = []  # 收集所有工具执行结果

        while iteration < max_iterations:
            iteration += 1
            payload = self._build_tool_payload(messages, functions)
            response = self._post(payload)
            msg = response["choices"][0]["message"]

            # 情况1：LLM 要求调用工具
            if msg.get("tool_calls"):
                # 记录 assistant 消息（含 tool_calls）
                messages.append({
                    "role": "assistant",
                    "content": msg.get("content"),
                    "tool_calls": msg["tool_calls"],
                })

                for tc in msg["tool_calls"]:
                    func_name = tc["function"]["name"]
                    try:
                        func_args = json.loads(tc["function"]["arguments"])
                    except json.JSONDecodeError:
                        func_args = {}
                    try:
                        result = self.tool_executor(func_name, func_args)
                        last_results.append(f"[{func_name}] {result}")
                        logger.info(
                            "Agent tool: %s(%s) → %s",
                            func_name,
                            json.dumps(func_args, ensure_ascii=False),
                            result[:120],
                        )
                    except Exception as exc:
                        result = f"工具执行失败: {exc}"
                        logger.error("Tool %s failed: %s", func_name, exc)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": result,
                    })
                continue  # 回到循环顶部，让 LLM 消化工具结果

            # 情况2：LLM 返回纯文本（最终回复）
            full_text = msg.get("content", "")
            if on_token and full_text:
                # 模拟流式输出：字符级分块
                chunk_size = 3
                for i in range(0, len(full_text), chunk_size):
                    on_token(full_text[i:i + chunk_size])
            self._record_turn(user_message, full_text)
            return full_text

        # 超出 max_iterations → 返回工具执行结果摘要
        logger.warning(
            "Agent loop hit max_iterations=%d after %d tool calls",
            max_iterations, iteration,
        )
        summary = "已达到最大操作步数限制。以下是我已完成的操作：\n\n"
        summary += "\n".join(f"{i}. {r}" for i, r in enumerate(last_results, 1))
        if on_token:
            for i in range(0, len(summary), 3):
                on_token(summary[i:i + 3])
        self._record_turn(user_message, summary)
        return summary

    def _build_tool_payload(self, messages: list[dict], functions: list[dict]) -> dict:
        """构建带 tools 参数的 API 请求体"""
        # 转换 function definitions 为 tools 格式
        tools = [{"type": "function", "function": f["function"]} for f in functions]
        return {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "stream": False,
            "tools": tools,
            "tool_choice": "auto",
        }

    def clear_history(self):
        with self._history_lock:
            self._history.clear()

    def get_history(self) -> list[dict]:
        with self._history_lock:
            return self._history.copy()

    def seed_history(self, turns: list[dict]) -> None:
        """用给定轮次替换本客户端历史（会话租借：继承共享历史快照）"""
        with self._history_lock:
            self._history = list(turns)

    def extend_history(self, turns: list[dict]) -> None:
        """追加轮次（会话租借：把本次会话的新增轮次合并回共享历史）"""
        with self._history_lock:
            self._history.extend(turns)

    # ── 内部：请求准备 ──

    def _prepare_request(
        self,
        user_message: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        use_history: bool = False,
    ) -> ChatRequest:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if use_history:
            with self._history_lock:
                messages.extend(self._history[-self.HISTORY_MAX_TURNS * 2:])
        messages.append({"role": "user", "content": user_message})

        return ChatRequest(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=stream,
        )

    # ── 内部：执行 ──

    def _execute(self, request: ChatRequest) -> str:
        """执行非流式请求"""
        payload = request.build_payload(self.model)
        response = self._post(payload)
        return _extract_reply_text(response)

    def _execute_stream(
        self,
        request: ChatRequest,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> str:
        """执行流式请求"""
        tokens: list[str] = []
        for line in self._post_stream_lines(request):
            token = _parse_stream_line(line)
            if token.is_done:
                break
            if token.content:
                tokens.append(token.content)
                if on_token:
                    on_token(token.content)
        return "".join(tokens)

    # ── 内部：HTTP ──

    def _finalize_payload(self, payload: dict) -> dict:
        """发送前最后一道加工：注入思考强度限制（只限强度，不限 token）。

        所有请求（chat / stream / Agent Loop / function_call / 多模态）
        都经过 _post / _post_stream_lines，在这里统一注入即可全覆盖。
        未验证支持的厂商原样返回，避免无谓 400。
        """
        if self.provider_name.lower() in _REASONING_EFFORT_PROVIDERS:
            payload = dict(payload)
            payload.setdefault("reasoning_effort", _REASONING_EFFORT)
        return payload

    def _post(self, payload: dict) -> dict:
        """发送 POST 请求，返回解析后的 JSON"""
        data = self._open(self._finalize_payload(payload)).json()
        _record_usage(data.get("usage"))
        return data

    def _open(self, payload: dict, stream: bool = False):
        """发请求并返回 response 对象。

        两条重试路径（2026-10-10 前端批补齐 429/5xx 退避）：
        - 429/5xx：限流与网关抖动是最常见的瞬态失败，此前一次失败整轮对话
          就断 —— 退避 1.5s/4s 重试至多 2 次；
        - 「该模型不支持 temperature/top_p」的 400：去掉采样参数重试一次
          （见文件头 _SAMPLING_KEYS 的说明）。仍失败就照常抛出。
        """
        url = f"{self.base_url}{self.API_ENDPOINT}"
        headers = self._build_headers()
        for attempt in range(len(_RETRY_DELAYS) + 1):
            try:
                resp = requests.post(url, headers=headers, json=payload,
                                     timeout=120, stream=stream)
                resp.raise_for_status()
                return resp
            except requests.HTTPError as error:
                status = error.response.status_code if error.response is not None else None
                if status in _RETRYABLE_STATUS and attempt < len(_RETRY_DELAYS):
                    logger.warning("LLM API %s（第 %d 次失败），%.1fs 后重试: %s",
                                   self.base_url, attempt + 1, _RETRY_DELAYS[attempt], status)
                    time.sleep(_RETRY_DELAYS[attempt])
                    continue
                detail = _safe_response_text(error)
                retry_payload = _downgrade_unsupported_params(payload, detail)
                if retry_payload is not None:
                    logger.warning(
                        "模型 %s 拒绝参数（%s…），去掉后重试一次",
                        self.model, detail[:80],
                    )
                    retry = requests.post(
                        url, headers=headers, json=retry_payload,
                        timeout=120, stream=stream,
                    )
                    retry.raise_for_status()
                    return retry
                logger.error("LLM API 请求失败 (%s): %s — %s", self.base_url, error, detail)
                raise
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as error:
                # J15 教训：间歇 DNS/连接抖动（NameResolutionError 属 ConnectionError）
                # 曾把整轮 105 条降级为 parse_error 废轮 —— 与 429/5xx 同等退避重试
                if attempt < len(_RETRY_DELAYS):
                    logger.warning("LLM API 连接异常（第 %d 次失败），%.1fs 后重试: %s",
                                   self.base_url, attempt + 1, _RETRY_DELAYS[attempt], error)
                    time.sleep(_RETRY_DELAYS[attempt])
                    continue
                raise
            except requests.RequestException as error:
                logger.error("LLM API 请求失败 (%s): %s", self.base_url, error)
                raise

    def _post_stream_lines(self, request: ChatRequest) -> Generator[str, None, None]:
        """发送流式 POST 请求，逐行 yield"""
        payload = self._finalize_payload(request.build_payload(self.model))
        resp = self._open(payload, stream=True)
        for raw_line in resp.iter_lines():
            if raw_line:
                yield raw_line.decode("utf-8")

    def list_models(self) -> dict:
        """实时拉取当前厂商可用模型（只读、免费）。"""
        from .model_catalog import list_models as _list_models
        return _list_models(self.provider_name, self.api_key, self.base_url)

    def _build_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _record_turn(self, user_message: str, assistant_reply: str):
        """记录一轮对话到历史。

        2026-10-08（P1-11）：加锁 + 封顶 —— 原来只 append 不裁剪，存储端
        无界增长（读取端本就只取最后 HISTORY_MAX_TURNS*2 条，封顶不改变
        任何会被发送的内容）。
        """
        with self._history_lock:
            self._history.append({"role": "user", "content": user_message})
            self._history.append({"role": "assistant", "content": assistant_reply})
            cap = self.HISTORY_MAX_TURNS * 2
            if len(self._history) > cap:
                del self._history[:-cap]
