# -*- coding: utf-8 -*-
"""Measure native TextCNN (torch) and BERT (rbt3 ONNX) inference cost on the
same 112-sentence eval set, plus parameter/disk footprint. READ-ONLY: loads
existing artifacts from data/, writes nothing outside baselines/results/.

Run from project root with the project venv (needs torch / onnxruntime / tokenizers).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(r"C:/Users/ASUS/Desktop/eda_ai_assistant")
sys.path.insert(0, str(PROJECT_ROOT))
BASE_DIR = (PROJECT_ROOT / "experiment_results" / "a11_intent_2026_11_13"
            / "baselines")

with open(PROJECT_ROOT / "data" / "nlu_eval.json", encoding="utf-8") as f:
    texts = [d["text"] for d in json.load(f)]
print(f"[data] eval sentences={len(texts)}")


def time_loop(fn, texts, warmup=20):
    for t in texts[:warmup]:
        fn(t)
    for t in texts[:warmup]:
        fn(t)
    t0 = time.perf_counter()
    for t in texts:
        fn(t)
    return (time.perf_counter() - t0) / len(texts)


result = {}

# ---- TextCNN (torch, fp32) ----
try:
    from src.ml.intent_classifier import IntentClassifier, IntentPredictor
    from src.ml.vocab import PCBVocab
    import torch

    t0 = time.perf_counter()
    vocab = PCBVocab.load(str(PROJECT_ROOT / "data" / "vocab.json"))
    model = IntentClassifier.load(str(PROJECT_ROOT / "data" / "intent_model.pt"))
    predictor = IntentPredictor(model, vocab, device="cpu")
    load_s = time.perf_counter() - t0

    n_params = sum(p.numel() for p in model.parameters())
    ckpt_bytes = (PROJECT_ROOT / "data" / "intent_model.pt").stat().st_size

    pred = predictor.classify(texts[0])
    print(f"[textcnn] sanity: {texts[0]} -> {pred[0]} conf={pred[1]:.3f}")
    ms = time_loop(lambda t: predictor.classify(t), texts)
    print(f"[textcnn] params={n_params} ckpt={ckpt_bytes/1024:.1f}KB "
          f"load={load_s:.2f}s latency={ms*1000:.3f}ms/sentence")
    result["textcnn"] = {
        "params": n_params,
        "artifact_bytes": ckpt_bytes,
        "load_seconds": round(load_s, 3),
        "latency_ms_per_sentence": round(ms * 1000, 4),
        "precision": "fp32",
        "runtime": "torch CPU",
    }
except Exception as exc:
    result["textcnn"] = {"error": repr(exc)}
    print(f"[textcnn] FAILED: {exc!r}")

# ---- BERT (rbt3 ONNX fp16) ----
try:
    from src.ml.intent_bert import BertIntentPredictor

    t0 = time.perf_counter()
    bp = BertIntentPredictor.from_path(str(PROJECT_ROOT / "data" / "models" / "intent_bert"))
    load_s = time.perf_counter() - t0
    assert bp is not None, "BertIntentPredictor.from_path returned None"

    onnx_bytes = (PROJECT_ROOT / "data" / "models" / "intent_bert" / "model.onnx").stat().st_size
    n_params_est = onnx_bytes // 2  # fp16: 2 bytes/param

    pred = bp.classify(texts[0])
    print(f"[bert] sanity: {texts[0]} -> {pred[0]} conf={pred[1]:.3f}")
    ms = time_loop(lambda t: bp.classify(t), texts)
    print(f"[bert] params~={n_params_est} onnx={onnx_bytes/1024/1024:.1f}MB "
          f"load={load_s:.2f}s latency={ms*1000:.3f}ms/sentence")
    result["bert_onnx"] = {
        "params_est": n_params_est,
        "artifact_bytes": onnx_bytes,
        "load_seconds": round(load_s, 3),
        "latency_ms_per_sentence": round(ms * 1000, 4),
        "precision": "fp16",
        "runtime": "onnxruntime CPU",
    }
except Exception as exc:
    result["bert_onnx"] = {"error": repr(exc)}
    print(f"[bert] FAILED: {exc!r}")

# correctness digest on eval (to confirm the loaded artifacts reproduce the
# official 0.8661 / 0.9375 numbers)
try:
    with open(PROJECT_ROOT / "data" / "nlu_eval.json", encoding="utf-8") as f:
        gold = json.load(f)
    for key, fn in (("textcnn", predictor.classify), ("bert_onnx", bp.classify)):
        if "error" in result.get(key, {}):
            continue
        ok = sum(1 for d in gold if fn(d["text"])[0] == d["intent"])
        result[key]["eval_digest_acc"] = round(ok / len(gold), 4)
        print(f"[{key}] eval digest acc = {ok}/{len(gold)} = {ok/len(gold):.4f}")
except Exception as exc:
    print(f"[digest] FAILED: {exc!r}")

out = BASE_DIR / "results" / "native_latency.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print(f"[done] wrote {out}")
