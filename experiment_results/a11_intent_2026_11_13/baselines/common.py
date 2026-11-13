# -*- coding: utf-8 -*-
"""a11 phase-2 baselines: shared helpers (read-only w.r.t. src/ and data/)."""
from __future__ import annotations

import json
import time
from pathlib import Path

PROJECT_ROOT = Path(r"C:/Users/ASUS/Desktop/eda_ai_assistant")
BASE_DIR = PROJECT_ROOT / "experiment_results" / "a11_intent_2026_11_13" / "baselines"
DATA_DIR = PROJECT_ROOT / "data"

INTENT_ORDER = [
    "PCB_ANALYSIS", "RULE_CHECK", "BOM_ANALYSIS", "BOM_HEALTH", "REPORT_GEN",
    "TEXT_CHAT", "COMPONENT_LOOKUP", "CODE_RULE_GEN", "VISUAL", "LOCAL_ONLY",
]


def load_split(name: str) -> list[dict]:
    path = DATA_DIR / name
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    assert isinstance(data, list) and all("text" in d and "intent" in d for d in data)
    return data


def per_class_f1(y_true: list[str], y_pred: list[str]) -> dict:
    """Per-class P/R/F1/support, zero_division=0."""
    from sklearn.metrics import precision_recall_fscore_support
    labels = sorted(set(y_true) | set(y_pred))
    p, r, f, s = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    return {
        lab: {"precision": round(float(pp), 4), "recall": round(float(rr), 4),
              "f1": round(float(ff), 4), "support": int(ss)}
        for lab, pp, rr, ff, ss in zip(labels, p, r, f, s)
    }


def macro_f1(y_true: list[str], y_pred: list[str]) -> float:
    from sklearn.metrics import f1_score
    return round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4)


def error_list(texts: list[str], y_true: list[str], y_pred: list[str],
               scores: list[float] | None = None) -> list[dict]:
    out = []
    for i, (t, yt, yp) in enumerate(zip(texts, y_true, y_pred)):
        if yt != yp:
            item = {"text": t, "expected": yt, "predicted": yp}
            if scores is not None:
                item["score"] = round(float(scores[i]), 4)
            out.append(item)
    return out


def eval_all(texts: list[str], y_true: list[str], y_pred: list[str],
             scores: list[float] | None = None) -> dict:
    acc = sum(yt == yp for yt, yp in zip(y_true, y_pred)) / len(y_true)
    return {
        "n": len(y_true),
        "accuracy": round(acc, 4),
        "macro_f1": macro_f1(y_true, y_pred),
        "per_class": per_class_f1(y_true, y_pred),
        "errors": error_list(texts, y_true, y_pred, scores),
    }


class Timer:
    def __init__(self):
        self.t0 = time.perf_counter()

    def seconds(self) -> float:
        return round(time.perf_counter() - self.t0, 3)


def save_result(name: str, payload: dict) -> Path:
    out = BASE_DIR / "results" / f"{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return out
