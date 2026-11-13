# -*- coding: utf-8 -*-
"""Baseline 1: keyword/rule matching intent classifier.

Pipeline:
  stage AUTO   — extract per-class keywords from training-set high-freq tokens
                 (ASCII words + CJK char bigrams/unigrams), weight = log-lift.
  stage MANUAL — small human fine-tune table (add/remove keywords). Tuning
                 decisions are made on the *val* split (156) only; the 112-sentence
                 eval set is never used for tuning.

Matching: weighted keyword hit scoring, argmax over classes; zero-hit fallback =
majority-class prior. Confidence = softmax over class scores (display only;
softmax 0.1 == zero-hit fallback with no evidence).

Read-only w.r.t. src/ and data/. Usage:
    python baseline_keyword.py            # auto + manual patch -> official result
"""
from __future__ import annotations

import math
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (BASE_DIR, INTENT_ORDER, Timer, eval_all, load_split,
                    save_result)

RANDOM_STATE = 42

# ---- manual fine-tune tables (filled after inspecting *val* errors only) ----
MANUAL_ADD: dict[str, dict[str, float]] = {
    # tuned on val(156) misses ONLY: clear lexical families
    "TEXT_CHAT": {
        "b:什么是": 3.0, "b:技巧": 3.0, "b:讲讲": 2.5, "b:好处": 2.5,
        "b:常见问题": 2.5, "b:优缺点": 3.0, "b:怎么选": 1.5,
        "b:一般是多少": 3.0,
    },
    "COMPONENT_LOOKUP": {
        "b:选一颗": 3.0, "b:挑一款": 3.0, "b:规格参数": 3.0, "a:datasheet": 3.0,
    },
    "PCB_ANALYSIS": {
        "b:设计指南": 3.0, "b:怎么说": 2.0, "b:状态": 1.2,
        "b:评价一下": 2.0, "b:风险": 1.5,
    },
    "BOM_HEALTH": {"b:采购": 3.0, "b:紧迫": 2.5, "b:交期": 2.5},
    "BOM_ANALYSIS": {"b:重码": 3.0, "b:总数": 2.0, "b:有多少": 2.5, "b:数量": 1.5},
    "RULE_CHECK": {
        "b:够不够": 3.0, "b:分开": 2.0, "b:分开了吗": 3.0,
        "b:放对": 3.0, "a:drc": 1.0,
    },
    "LOCAL_ONLY": {"b:刷新": 3.0},
}
MANUAL_REMOVE: dict[str, list[str]] = {}
# ---------------------------------------------------------------------------

ASCII_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-_.][A-Za-z0-9]+)*")
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    """ASCII words (whole) + CJK char bigrams + CJK unigrams."""
    text_l = text.lower()
    toks: list[str] = []
    for m in ASCII_TOKEN_RE.finditer(text_l):
        toks.append("a:" + m.group(0))
    for m in CJK_RUN_RE.finditer(text_l):
        run = m.group(0)
        for ch in run:
            toks.append("c:" + ch)
        for i in range(len(run) - 1):
            toks.append("b:" + run[i:i + 2])
    return toks


def match_text(text: str, keywords) -> list[str]:
    """Return keywords present in text (ASCII = word-boundary, CJK = substring)."""
    text_l = text.lower()
    hits = []
    for kw in keywords:
        if kw.startswith("a:"):
            if re.search(r"(?<![a-z0-9])" + re.escape(kw[2:]) + r"(?![a-z0-9])",
                         text_l):
                hits.append(kw)
        elif kw[2:] in text_l:  # strip b:/c: prefix before substring match
            hits.append(kw)
    return hits


def extract_keywords(train: list[dict], top_k: int = 40,
                     min_total: int = 3, min_purity: float = 0.55,
                     uni_min_total: int = 5, uni_min_purity: float = 0.75):
    n_docs = len(train)
    class_docs = Counter(d["intent"] for d in train)
    cand_total = Counter()
    cand_class = defaultdict(Counter)
    doc_freq = Counter()
    for d in train:
        for tok in set(tokenize(d["text"])):
            cand_total[tok] += 1
            cand_class[tok][d["intent"]] += 1
            doc_freq[tok] += 1

    per_class: dict[str, list[tuple[str, float, float]]] = defaultdict(list)
    for tok, total in cand_total.items():
        is_unigram = tok.startswith("c:")
        if total < (uni_min_total if is_unigram else min_total):
            continue
        cls, cnt = cand_class[tok].most_common(1)[0]
        purity = cnt / total
        min_p = uni_min_purity if is_unigram else min_purity
        if purity < min_p:
            continue
        lift = (cnt / class_docs[cls]) / (total / n_docs)
        score = purity * math.log1p(doc_freq[tok])
        per_class[cls].append((tok, math.log(lift), score))

    selected: dict[str, dict[str, float]] = {}
    for cls in INTENT_ORDER:
        cands = sorted(per_class.get(cls, []), key=lambda x: -x[2])[:top_k]
        selected[cls] = {tok: w for tok, w, _ in cands}
    return selected, cand_total


def apply_manual(selected: dict[str, dict[str, float]]):
    for cls, kws in MANUAL_ADD.items():
        for kw, w in kws.items():
            key = kw if kw[:2] in ("a:", "b:", "c:") else (
                "a:" + kw if ASCII_TOKEN_RE.fullmatch(kw) else "b:" + kw)
            selected.setdefault(cls, {})[key] = w
    for cls, kws in MANUAL_REMOVE.items():
        for kw in kws:
            for prefix in ("a:", "b:", "c:"):
                selected.get(cls, {}).pop(prefix + kw, None)
    return selected


def classify(text: str, selected: dict[str, dict[str, float]],
             fallback: str) -> tuple[str, float, dict[str, float]]:
    scores = {}
    for cls, kws in selected.items():
        hits = match_text(text, kws)
        scores[cls] = sum(kws[kw] for kw in hits)
    best = max(INTENT_ORDER, key=lambda c: (scores[c], -INTENT_ORDER.index(c)))
    fallback_hit = scores[best] <= 0
    if fallback_hit:
        best = fallback
    mx = max(max(scores.values()), 0.0)
    exp = {c: math.exp(scores[c] - mx) for c in INTENT_ORDER}
    z = sum(exp.values())
    conf = exp[best] / z
    return best, min(conf, 1.0), scores


def main() -> int:
    timer = Timer()
    train = load_split("nlu_train_train.json")
    val = load_split("nlu_train_val.json")
    ev = load_split("nlu_eval.json")
    print(f"[data] train={len(train)} val={len(val)} eval={len(ev)}")

    selected, cand_total = extract_keywords(train)
    n_kw_auto = sum(len(v) for v in selected.values())
    print(f"[auto] candidate token universe={len(cand_total)}, keywords selected={n_kw_auto}")
    for cls in INTENT_ORDER:
        kws = selected[cls]
        top = sorted(kws.items(), key=lambda x: -x[1])[:12]
        pretty = ", ".join(f"{k[2:]}({v:.2f})" for k, v in top)
        print(f"  {cls:18s} n={len(kws):3d}: {pretty}")

    # stage-1 (auto only) on val — tuning signal
    fallback = Counter(d["intent"] for d in train).most_common(1)[0][0]
    vp = [classify(d["text"], selected, fallback)[0] for d in val]
    v_acc = sum(p == d["intent"] for p, d in zip(vp, val)) / len(val)
    print(f"[auto] val acc (tuning signal) = {v_acc:.4f}")
    for d, p in zip(val, vp):
        if p != d["intent"]:
            print(f"    [val-miss] {d['text']}  true={d['intent']} pred={p}")

    # apply manual fine-tune
    selected = apply_manual(selected)
    n_kw = sum(len(v) for v in selected.values())
    print(f"[manual] add={sum(len(v) for v in MANUAL_ADD.values())} "
          f"remove={sum(len(v) for v in MANUAL_REMOVE.values())} -> total keywords={n_kw}")

    vp2 = [classify(d["text"], selected, fallback)[0] for d in val]
    v_acc2 = sum(p == d["intent"] for p, d in zip(vp2, val)) / len(val)
    print(f"[final] val acc = {v_acc2:.4f}")

    texts = [d["text"] for d in ev]
    y_true = [d["intent"] for d in ev]
    preds, scores_col = [], []
    for t in texts:
        p, conf, _ = classify(t, selected, fallback)
        preds.append(p)
        scores_col.append(conf)
    metrics = eval_all(texts, y_true, preds, scores_col)
    print(f"[final] eval acc={metrics['accuracy']} macro_f1={metrics['macro_f1']} errors={len(metrics['errors'])}")
    for cls in INTENT_ORDER:
        pc = metrics["per_class"][cls]
        print(f"  {cls:18s} P={pc['precision']:.3f} R={pc['recall']:.3f} F1={pc['f1']:.3f} n={pc['support']}")
    for e in metrics["errors"]:
        print(f"    [eval-miss] {e['text']}  true={e['expected']} pred={e['predicted']} conf={e['score']}")

    n_fallback = sum(1 for t in texts if max(
        (sum(selected[c][kw] for kw in match_text(t, selected[c])) for c in INTENT_ORDER),
        default=0) <= 0)
    print(f"[final] zero-hit fallback sentences on eval: {n_fallback}/{len(texts)}")

    # inference latency (single sentence, after warmup)
    for t in texts[:20]:
        classify(t, selected, fallback)
    t0 = time.perf_counter()
    for t in texts:
        classify(t, selected, fallback)
    dt = time.perf_counter() - t0

    payload = {
        "baseline": "keyword_rule",
        "random_state": RANDOM_STATE,
        "config": {"top_k": 40, "min_total": 3, "min_purity": 0.55,
                   "uni_min_total": 5, "uni_min_purity": 0.75,
                   "weight": "log-lift", "fallback": fallback,
                   "manual_add": MANUAL_ADD, "manual_remove": MANUAL_REMOVE,
                   "tuning_split": "val (156); eval untouched during tuning"},
        "n_keywords": n_kw,
        "n_keywords_auto": n_kw_auto,
        "val_accuracy": round(v_acc2, 4),
        "eval": metrics,
        "n_zero_hit_fallback_eval": n_fallback,
        "latency_ms_per_sentence": round(dt / len(texts) * 1000, 3),
        "elapsed_s": timer.seconds(),
        "keywords_per_class": {c: {k[2:]: round(v, 3) for k, v in sorted(selected[c].items(), key=lambda x: -x[1])}
                               for c in INTENT_ORDER},
    }
    out = save_result("keyword", payload)
    print(f"[done] wrote {out} ({timer.seconds()}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
