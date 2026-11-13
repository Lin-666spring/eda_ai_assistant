"""LLM 客户端单元测试"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import pytest
from src.agent.llm_client import (
    ChatRequest,
    StreamToken,
    LLMClient,
    resolve_provider,
    _extract_reply_text,
    _parse_tool_call_from_response,
    _parse_stream_line,
    _downgrade_unsupported_params,
)


# ——— resolve_provider ———

class TestResolveProvider:
    def test_deepseek_preset(self):
        url, model = resolve_provider("deepseek")
        assert "deepseek.com" in url
        assert "deepseek" in model.lower()

    def test_openai_preset(self):
        url, model = resolve_provider("openai")
        assert "openai.com" in url
        assert "gpt" in model.lower()

    def test_qwen_preset(self):
        url, model = resolve_provider("qwen")
        assert "aliyuncs.com" in url

    def test_manual_override(self):
        url, model = resolve_provider(provider="openai", base_url="https://custom.com/v1", model="custom-model")
        assert url == "https://custom.com/v1"
        assert model == "custom-model"

    def test_unknown_provider_falls_back_to_default(self):
        url, model = resolve_provider("nonexistent")
        assert "deepseek.com" in url

    def test_case_insensitive(self):
        url1, model1 = resolve_provider("DEEPSEEK")
        url2, model2 = resolve_provider("DeepSeek")
        assert url1 == url2
        assert model1 == model2

    def test_default_when_none(self):
        url, model = resolve_provider(None)
        assert "deepseek.com" in url


# ——— ChatRequest.build_payload ———

class TestChatRequestBuildPayload:
    def test_basic_payload(self):
        """默认不限制输出 token（思考型模型的预算不在本地设限）。"""
        req = ChatRequest(messages=[{"role": "user", "content": "hello"}])
        payload = req.build_payload("test-model")
        assert payload["model"] == "test-model"
        assert payload["messages"] == [{"role": "user", "content": "hello"}]
        assert payload["temperature"] == 0.7
        assert "max_tokens" not in payload
        assert payload["stream"] is False

    def test_explicit_max_tokens_still_sent(self):
        """显式传值（如连接测试的 5）仍要带上。"""
        req = ChatRequest(messages=[], max_tokens=512)
        assert req.build_payload("m")["max_tokens"] == 512

    def test_stream_payload(self):
        req = ChatRequest(messages=[], stream=True)
        payload = req.build_payload("m")
        assert payload["stream"] is True

    def test_extra_fields(self):
        req = ChatRequest(messages=[])
        payload = req.build_payload("m", tools=[{"type": "function", "function": {}}], tool_choice="auto")
        assert "tools" in payload
        assert payload["tool_choice"] == "auto"


# ——— 思考强度注入（只限强度，不限 token）———

class TestReasoningEffort:
    def test_glm_gets_reasoning_effort(self):
        client = LLMClient("sk-test", provider="glm", model="glm-5.3-flash")
        payload = client._finalize_payload({"model": "m", "messages": []})
        assert payload["reasoning_effort"] == "medium"

    def test_other_providers_untouched(self):
        client = LLMClient("sk-test", provider="deepseek", model="deepseek-flash")
        payload = client._finalize_payload({"model": "m", "messages": []})
        assert "reasoning_effort" not in payload

    def test_finalize_does_not_mutate_caller_payload(self):
        client = LLMClient("sk-test", provider="glm", model="glm-5.3-flash")
        original = {"model": "m", "messages": []}
        client._finalize_payload(original)
        assert "reasoning_effort" not in original


class TestReasoningEffortRejected:
    """glm 非思考模型若拒绝 reasoning_effort，应自动去掉重试一次。"""

    def _patch(self, monkeypatch, fail_first_with: str):
        import requests
        import src.agent.llm_client as lc

        seen: list[dict] = []

        class _Resp:
            status_code = 200

            def __init__(self, data):
                self._data = data
                self.text = ""

            def json(self):
                return self._data

            def raise_for_status(self):
                return None

        class _Err(_Resp):
            status_code = 400

            def __init__(self, data, text):
                super().__init__(data)
                self.text = text

            def raise_for_status(self):
                err = requests.HTTPError("400 Client Error")
                err.response = self
                raise err

        def fake_post(url, headers=None, json=None, timeout=None, stream=False):
            seen.append(dict(json or {}))
            if len(seen) == 1:
                err = _Err({}, fail_first_with)
                return err
            return _Resp({"choices": [{"message": {"content": "ok"}}]})

        monkeypatch.setattr(lc.requests, "post", fake_post)
        return lc, seen

    def test_retries_without_reasoning_effort(self, monkeypatch):
        lc, seen = self._patch(
            monkeypatch,
            "Invalid request: unrecognized parameter reasoning_effort")
        client = lc.LLMClient("sk-test", provider="glm", model="glm-old-chat")
        assert client.chat("hi") == "ok"
        assert len(seen) == 2
        assert seen[0]["reasoning_effort"] == "medium"
        assert "reasoning_effort" not in seen[1]
        # 无关参数不被顺带删除
        assert seen[1]["temperature"] == 0.7


class TestDowngradeUnsupportedParams:
    def test_strips_only_named_param(self):
        payload = {"model": "m", "temperature": 0.7, "reasoning_effort": "medium"}
        out = _downgrade_unsupported_params(
            payload, "unknown parameter: reasoning_effort")
        assert out is not None
        assert "reasoning_effort" not in out
        assert out["temperature"] == 0.7

    def test_returns_none_when_nothing_to_drop(self):
        payload = {"model": "m", "messages": []}
        assert _downgrade_unsupported_params(payload, "unknown parameter: foo") is None

    def test_returns_none_for_unrelated_error(self):
        payload = {"model": "m", "temperature": 0.7}
        assert _downgrade_unsupported_params(payload, "Incorrect API key") is None


# ——— _extract_reply_text ———

class TestExtractReplyText:
    def test_normal_response(self):
        resp = {"choices": [{"message": {"content": "你好"}}]}
        assert _extract_reply_text(resp) == "你好"

    def test_empty_content(self):
        resp = {"choices": [{"message": {"content": ""}}]}
        assert _extract_reply_text(resp) == ""


# ——— _parse_tool_call_from_response ———

class TestParseToolCall:
    def test_with_tool_call(self):
        resp = {
            "choices": [{"message": {"tool_calls": [
                {"function": {"name": "merge_bom", "arguments": '{"keyword": "test"}'}}
            ]}}]
        }
        result = _parse_tool_call_from_response(resp)
        assert result["name"] == "merge_bom"
        assert result["arguments"] == {"keyword": "test"}

    def test_no_tool_calls(self):
        resp = {"choices": [{"message": {}}]}
        result = _parse_tool_call_from_response(resp)
        assert result == {"name": "", "arguments": {}}


# ——— _parse_stream_line ———

class TestParseStreamLine:
    def test_content_line(self):
        token = _parse_stream_line('data: {"choices":[{"delta":{"content":"你好"}}]}')
        assert token.content == "你好"
        assert not token.is_done

    def test_done_signal(self):
        token = _parse_stream_line("data: [DONE]")
        assert token.is_done
        assert token.content == ""

    def test_empty_line(self):
        token = _parse_stream_line("")
        assert token.content == ""
        assert not token.is_done

    def test_non_data_line(self):
        token = _parse_stream_line(": ping")
        assert token.content == ""
        assert not token.is_done

    def test_malformed_json(self):
        token = _parse_stream_line("data: {broken")
        assert token.content == ""
        assert not token.is_done


# ——— LLMClient ———

@pytest.fixture
def client():
    """共享 LLMClient fixture"""
    return LLMClient(api_key="sk-test-key")


class TestLLMClient:

    def test_provider_label(self, client):
        assert isinstance(client.provider_label, str)
        assert len(client.provider_label) > 0

    def test_headers_contain_auth(self, client):
        headers = client._build_headers()
        assert headers["Authorization"] == "Bearer sk-test-key"
        assert headers["Content-Type"] == "application/json"

    def test_prepare_request_no_history(self, client):
        req = client._prepare_request("你好", system_prompt="你是一个助手")
        assert len(req.messages) == 2
        assert req.messages[0]["role"] == "system"
        assert req.messages[0]["content"] == "你是一个助手"
        assert req.messages[1]["role"] == "user"
        assert req.messages[1]["content"] == "你好"

    def test_prepare_request_stream(self, client):
        req = client._prepare_request("hi", stream=True)
        assert req.stream is True

    def test_prepare_request_no_system_prompt(self, client):
        req = client._prepare_request("hi")
        assert len(req.messages) == 1
        assert req.messages[0]["role"] == "user"

    def test_record_and_get_history(self, client):
        assert client.get_history() == []
        client._record_turn("user msg", "assistant reply")
        history = client.get_history()
        assert len(history) == 2
        assert history[0] == {"role": "user", "content": "user msg"}
        assert history[1] == {"role": "assistant", "content": "assistant reply"}

    def test_clear_history(self, client):
        client._record_turn("q", "a")
        client.clear_history()
        assert client.get_history() == []

    def test_prepare_request_with_history(self, client):
        client._record_turn("q1", "a1")
        client._record_turn("q2", "a2")
        req = client._prepare_request("q3", use_history=True)
        assert len(req.messages) == 5  # q1,a1,q2,a2 + q3
        assert req.messages[0]["role"] == "user"
        assert req.messages[0]["content"] == "q1"

    def test_model_defaults(self, client):
        assert client.model is not None
        assert client.base_url is not None


# ——— Multimodal ———


class TestMultimodalRequest:
    """多模态请求结构测试"""

    def test_prepare_multimodal_content_array(self, client):
        req = client._prepare_multimodal_request(
            "分析这张PCB", "fakebase64data", system_prompt="你是一个视觉专家",
        )
        # 验证消息结构
        assert len(req.messages) == 2  # system + user
        assert req.messages[0]["role"] == "system"
        assert req.messages[0]["content"] == "你是一个视觉专家"

        user_msg = req.messages[1]
        assert user_msg["role"] == "user"
        assert isinstance(user_msg["content"], list)  # content array
        assert len(user_msg["content"]) == 2  # text + image

        # 第一部分：文本
        assert user_msg["content"][0]["type"] == "text"
        assert user_msg["content"][0]["text"] == "分析这张PCB"

        # 第二部分：图片
        assert user_msg["content"][1]["type"] == "image_url"
        assert "url" in user_msg["content"][1]["image_url"]

    def test_image_b64_prefixed_with_data_uri(self, client):
        """纯 base64 应自动补 data: 前缀"""
        req = client._prepare_multimodal_request("test", "plainbase64string")
        # 无 system prompt → 只有 1 条消息
        user_msg = req.messages[0]
        assert user_msg["role"] == "user"
        url = user_msg["content"][1]["image_url"]["url"]
        assert url.startswith("data:image/png;base64,")

    def test_image_data_uri_unchanged(self, client):
        """已含 data: 前缀的不重复添加"""
        data_uri = "data:image/jpeg;base64,/9j/4AAQ"
        req = client._prepare_multimodal_request("test", data_uri)
        user_msg = req.messages[0]
        url = user_msg["content"][1]["image_url"]["url"]
        assert url == data_uri

    def test_manual_model_and_url(self):
        c = LLMClient(api_key="sk-xxx", base_url="https://my.api/v1", model="my-model")
        assert c.base_url == "https://my.api/v1"
        assert c.model == "my-model"


# ── P1-11 线程安全（2026-10-08）：_history 加锁 + 用量原子计数 ──
# 场景：多智能体审查 5 线程共享同一租借客户端并发 chat（33f8daa 会话级
# 租借挡住了向用户历史的回流，但租借客户端自身的 _history 仍被并发写）。

def _threaded_client():
    import src.agent.llm_client as llm_mod
    client = LLMClient(api_key="sk-test")
    usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}

    def fake_execute(request):
        llm_mod._record_usage(usage)   # 走真实计数路径（含锁后应为零丢失）
        return "ok"

    client._execute = fake_execute
    return client


def test_history_capped_and_intact_under_concurrent_chats():
    """8 线程 × 50 次 use_history=True：_history 恒为上限 40 条、无异常。

    修复前 _record_turn 只 append 不裁剪（400 轮 = 800 条无界增长），
    读取端其实只取 [-40:]，存储端同样封顶不改变任何被发送的内容。
    """
    import threading
    client = _threaded_client()
    errors = []

    def worker():
        try:
            for _ in range(50):
                client.chat("hi", use_history=True)
        except Exception as e:  # pragma: no cover
            errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert len(client.get_history()) == LLMClient.HISTORY_MAX_TURNS * 2
    # 每轮恰好 user+assistant 成对出现
    hist = client.get_history()
    assert all(h["role"] == ("user" if i % 2 == 0 else "assistant")
               for i, h in enumerate(hist))


def test_usage_calls_survive_concurrency():
    """400 次并发 chat 后 calls 精确等于 400（+= 竞态会丢计数）。"""
    import threading
    from src.agent.llm_client import get_total_usage, reset_total_usage
    reset_total_usage()
    client = _threaded_client()

    def worker():
        for _ in range(50):
            client.chat("hi")

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert get_total_usage()["calls"] == 400
    assert get_total_usage()["total_tokens"] == 800
