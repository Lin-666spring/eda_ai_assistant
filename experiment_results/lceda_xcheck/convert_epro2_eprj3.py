# -*- coding: utf-8 -*-
"""epro2 → .eprj3 文件夹工程转换器（立创DRC交叉对检用）。

原理：.epro2 内的 .epru 是 JSON 记录流（每行一条 `header||payload|`），
按 DOCHEAD 切分为文档；.epcb2 容器允许内嵌 FOOTPRINT/SYMBOL/DEVICE
库文档 + 最后一个主 PCB 文档（easyeda-file-format / eprj3-skill 约定）。

与 src/pcb/epro2_parser.py 同口径：多 PCB 快照取**最后一个** PCB 文档。
"""
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

ILLEGAL = re.compile(r'[\\/:*?"<>|#%&{}$!\'@+`=\\s]')


def safe_name(s: str, fallback: str) -> str:
    s = ILLEGAL.sub("_", s).strip("_")
    return (s[:24] or fallback)


def split_docs(epru_text: str) -> list[dict]:
    """按 DOCHEAD 切文档；返回 [{doc_type, uuid, title, board, lines[], meta}]。"""
    docs, cur = [], None
    for line in epru_text.split("\n"):
        line = line.strip()
        if not line or not line.startswith('{"type":'):
            continue
        cur = _feed_line(docs, cur, line)
    return docs


def _feed_line(docs, cur, line):
    head, _, payload = line.partition("||")
    try:
        h = json.loads(head.rstrip("|"))
    except json.JSONDecodeError:
        if cur:
            cur["lines"].append(line)
        return cur
    t = h.get("type")
    if t == "DOCHEAD":
        try:
            p = json.loads(payload.rstrip("|"))
        except json.JSONDecodeError:
            p = {}
        cur = {"doc_type": p.get("docType", "?"), "uuid": p.get("uuid", ""),
               "updateTime": str(p.get("updateTime", "")), "version": str(p.get("version", "")),
               "title": "", "board": "", "lines": [line]}
        docs.append(cur)
        return cur
    if cur is None:
        return None
    cur["lines"].append(line)
    if t == "META":
        try:
            m = json.loads(payload.rstrip("|"))
            cur["title"] = str(m.get("title", ""))
            cur["board"] = str(m.get("board", ""))
            cur["meta_payload"] = m
        except json.JSONDecodeError:
            pass
    return cur


def convert(epro2_path: Path, out_root: Path, short: str) -> dict:
    z = zipfile.ZipFile(epro2_path)
    epru_name = next(n for n in z.namelist() if n.endswith(".epru"))
    raw = z.read(epru_name).decode("utf-8", errors="replace")
    docs = split_docs(raw)

    pcbs = [d for d in docs if d["doc_type"] == "PCB"]
    if not pcbs:
        return {"ok": False, "error": "no PCB doc"}
    # 与 src/pcb/epro2_parser.py _last_pcb_doc_uuid 同口径（2026-10-28 修订）：
    # 取最后一个**含铜**快照——尾部可能是新建空板/第二块未布线板（78板实测
    # 4 例：x20/x23/x33/x37 尾部快照零走线），取最后快照会让立创DRC查空板。
    copper_type = re.compile(r'^\{"type"\s*:\s*"(?:LINE|ARC|VIA|POUR)"')
    copper_net = re.compile(r'"netName"\s*:\s*"[^"]')

    def has_copper(d):
        return any(copper_type.match(l) and copper_net.search(l) for l in d["lines"])
    pcb = next((d for d in reversed(pcbs) if has_copper(d)), pcbs[-1])

    # 内嵌库文档（全量带入；游离库数据按规范会被忽略）
    libs = [d for d in docs if d["doc_type"] in ("FOOTPRINT", "SYMBOL", "DEVICE")]

    # 板子标题：找 PCB META 引用的 BOARD 文档
    board_title = "Board1"
    for d in docs:
        if d["doc_type"] == "BOARD" and d["uuid"] == pcb["board"]:
            board_title = d["title"] or board_title
            break

    proj_dir = out_root / short
    proj_dir.mkdir(parents=True, exist_ok=True)
    pcb_title = (pcb["title"] or "PCB1").replace("/", "_")
    pcb_file = proj_dir / "pcb" / f"{pcb_title}.epcb2"
    pcb_file.parent.mkdir(exist_ok=True)
    body = "\n".join(l for d in libs for l in d["lines"]) + "\n" + "\n".join(pcb["lines"]) + "\n"
    pcb_file.write_text(body, encoding="utf-8", newline="\n")

    index = {
        "name": short,
        "owner_uuid": "0" * 32, "creator_uuid": "0" * 32,
        "created_at": "2026-10-27 00:00:00", "updated_at": "2026-10-27 00:00:00",
        "modifier_uuid": "0" * 32, "content": "", "archive": False, "cbb_project": 0,
        "thumb": "", "ticket": 1, "g_ticket": 1,
        "boards": [], "block_symbol_attrs_groups": {}, "default_sheet": "",
        "branch_uuid": "", "pcb_count": 1, "format": "folder",
        "profile": {
            "boards": {pcb["board"]: {"uuid": pcb["board"], "title": board_title, "zIndex": 1}},
            "schematics": {}, "sheets": {},
            "pcbs": {pcb["uuid"]: {"uuid": pcb["uuid"], "title": pcb_title,
                                   "board": pcb["board"], "parent_uuid": "",
                                   "source": "", "version": pcb["version"],
                                   "updateTime": pcb["updateTime"]}},
            "panels": {}, "blockSymbols": {},
            "owner": {"uuid": "0" * 32}, "simSchematics": {}, "simulations": {},
        },
        "config": {"defaultSheet": "", "settings": {}},
    }
    (proj_dir / f"{short}.eprj3").write_text(
        json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    return {"ok": True, "dir": str(proj_dir), "pcb_uuid": pcb["uuid"],
            "pcb_title": pcb_title, "board_uuid": pcb["board"],
            "n_lib_docs": len(libs), "n_pcb_docs_total": len(pcbs),
            "pcb_records": len(pcb["lines"])}


def main():
    src_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Users\ASUS\Desktop\eda_ai_assistant\test_data\_incoming_epro2\78")
    out_root = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(
        r"C:\Users\ASUS\Documents\LCEDA-Pro\projects\xcheck_eprj3")
    only = sys.argv[3] if len(sys.argv) > 3 else None
    out_root.mkdir(parents=True, exist_ok=True)
    files = sorted(src_dir.glob("*.epro2"))
    manifest = {}
    for i, f in enumerate(files, 1):
        short = f"x{i:02d}"
        if only and only not in f.name:
            continue
        try:
            r = convert(f, out_root, short)
        except Exception as e:
            r = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        r["source"] = f.name
        manifest[short] = r
        print(short, f.name[:44], "OK" if r.get("ok") else f"FAIL {r.get('error')}")
    (Path(__file__).parent / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    n_ok = sum(1 for r in manifest.values() if r.get("ok"))
    print(f"[DONE] {n_ok}/{len(manifest)} converted")


if __name__ == "__main__":
    main()
