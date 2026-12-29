# -*- coding: utf-8 -*-
"""
原文/行対応表.json と 和訳/兩京新記_翻訳データ.json を結合し、
和訳/兩京新記_和訳.json・和訳/兩京新記_和訳.txt を生成する（T1-2）。

- 原文1行＝和訳1行のミラー。行の欠落・統合・要約は行わない。
- 原文に欠字□がある行は、和訳にも同じ個数の□を保持する（検証あり）。
- 校注候補にもとづく訳注は note に記録し、訳文と区別する（訳者補足）。

使い方:
  python scripts/build_translation.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "原文" / "行対応表.json"
DATA = ROOT / "和訳" / "兩京新記_翻訳データ.json"
OUT_JSON = ROOT / "和訳" / "兩京新記_和訳.json"
OUT_TXT = ROOT / "和訳" / "兩京新記_和訳.txt"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    table = json.loads(TABLE.read_text(encoding="utf-8"))
    rows = table["rows"]
    tr = json.loads(DATA.read_text(encoding="utf-8"))

    out_rows = []
    missing = []
    for r in rows:
        lid = r["line_id"]
        if lid not in tr:
            missing.append(lid)
            continue
        translation, note = tr[lid]
        if not translation.strip():
            raise RuntimeError(f"{lid} の訳文が空です")
        if r["text"].count("□") != translation.count("□"):
            raise RuntimeError(f"{lid} の□の数が原文と一致しません")
        out_rows.append({
            "line_id": lid,
            "section_id": r["section_id"],
            "section": r["section"],
            "subsection": r["subsection"],
            "paragraph_no": r["paragraph_no"],
            "kind": r["kind"],
            "original": r["text"],
            "translation": translation,
            "note": note,
            "split_basis": r["split_basis"],
        })
    if missing:
        raise RuntimeError(f"未翻訳の行があります: {missing[:10]}")
    if len(out_rows) != len(rows):
        raise RuntimeError("行数が一致しません")

    by_kind = {}
    for r in out_rows:
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1

    stats = {
        "total_lines": len(out_rows),
        "translated_lines": len(out_rows),
        "original_chars": sum(len(r["original"]) for r in out_rows),
        "translation_chars": sum(len(r["translation"]) for r in out_rows),
        "note_lines": sum(1 for r in out_rows if r["note"]),
        "lines_by_kind": by_kind,
        "sections": len({r["section_id"] for r in out_rows}),
        "poems": 3,
        "poem_lines": by_kind.get("poem", 0),
        "lacuna_marked_lines": sum(1 for r in out_rows if "□" in r["original"]),
    }
    meta = {
        "title": "兩京新記 巻第三残巻 現代日本語訳（原文1行＝和訳1行）",
        "source": "底本: 識典古籍「兩京新記」（正覺樓叢書本1881年重刊の翻刻）／原文/兩京新記.txt（T0-2）を原文/行対応表.jsonで行分割したもの",
        "translation_policy": "現代日本語の常体。原文1行＝和訳1行のミラー。固有名詞・坊名・寺観名・制度語は原文表記のまま、初出に読み・説明を最小限補う。欠字□は補わず同じ個数の□を保持。校注候補にもとづく読み・推定は note に明記。",
        "stats": stats,
        "rows": out_rows,
    }
    OUT_JSON.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    lines = []
    cur = None
    for r in out_rows:
        if r["section_id"] != cur:
            cur = r["section_id"]
            if lines:
                lines.append("")
            lines.append(f'## {r["section"]}  [{r["section_id"]}]')
            lines.append("")
        suffix = f' 〔訳注: {r["note"]}〕' if r["note"] else ""
        lines.append(f'{r["line_id"]} {r["translation"]}{suffix}')
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
