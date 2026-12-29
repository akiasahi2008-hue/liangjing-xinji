# -*- coding: utf-8 -*-
"""
原文/兩京新記.txt（T0-2 の整形原文・45行）を行分割し、
原文/兩京新記_行分割.txt・原文/行対応表.csv・原文/行対応表.json を生成する（T1-1）。

分割方針:
- 巻頭4行（書名・刊記・巻見出し・撰者）を heading 行とする。
- 条50件（坊49・市1）の見出し「次東曰輔興坊，」「次南曰西市，」等を原文から切り出して heading 行とする。
  見出しは「次南曰／次東曰／第一曰／□南曰 ＋ 坊名または市名」および直後の句読点1字まで
  （原文の文字は変えない）。
- 跋: 「題兩京新記後」を heading 行とする。
- 散文: 文末（。？！）で1文＝1行。括弧内の文末記号では区切らない。
  本巻には独立した詩・偈・聯句はない（詩行0行）。
- 原文の文字は一切変更しない（欠字□75箇所・口8字・異体字・誤刻と見られる字もそのまま）。
  行を連結すると原文/兩京新記.txt に完全に復元できる（改行を除いて一致）。
- 行ID: L001〜（連番）。節ID: S00 巻頭／S01 巻首欠損部（前坊の末尾52字）／T01〜T50 条／S02 跋。
- 錯簡は現存順のまま（並べ替え・補完はしない）。

使い方:
  python scripts/split_lines.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_TXT = ROOT / "原文" / "兩京新記.txt"
OUT_TXT = ROOT / "原文" / "兩京新記_行分割.txt"
OUT_CSV = ROOT / "原文" / "行対応表.csv"
OUT_JSON = ROOT / "原文" / "行対応表.json"

TERM = "。？！"
OPENERS = "（(「『【〔〈《"
CLOSERS = "」』）】〕〉》”’"

# 条の見出し: 次南／次東／次北／次西／□南／第一 曰 + 坊・市名（誤刻「光德功」を含む）+ 直後の句読点1字
SECTION_HEADING_RE = re.compile(
    r"(?:次南|次東|次北|次西|□南|第[一二三四五六七八九十]+)曰([\u4e00-\u9fff]{1,3}(?:坊|市|功))([，。、；：]?)"
)

BASIS_HEADING_FRONT = "巻頭の書名・刊記・巻見出し・撰者は原文の1行をそのまま見出し行とする"
BASIS_HEADING_SECTION = "条の見出し（次南曰X坊 等＋直後の句読点1字）を原文から切り出して見出し化（文字は変更なし）"
BASIS_HEADING_POSTFACE = "跋の見出し「題兩京新記後」を原文から切り出して見出し化（文字は変更なし）"
BASIS_PROSE = "文末（。？！）で分割。括弧内は区切らない"
BASIS_PROSE_PREFIX = "条の見出しより前の前坊末尾を文末（。？！）で分割（巻首欠損部）"
BASIS_PROSE_CLOSING = "巻末結語を文末（。？！）で分割（条50に所属）"
BASIS_POEM_LEAD = "詩の導入部を文末（。？！）で分割（散文）"
BASIS_POEM_LINE = "五言絶句の詩行として1句1行に分割（原文の読点・句点をそのまま保持）"

# 本文中に引用された五言絶句3首（原文の文字列をそのまま詩行に分割する）
POEM_SPLITS = {
    "及寄其妻，題詩云：鏡與人俱去，鏡歸人不歸。": (
        "及寄其妻，題詩云：",
        ["鏡與人俱去，", "鏡歸人不歸。"],
    ),
    "無復姮娥影，空餘明月輝。": (None, ["無復姮娥影，", "空餘明月輝。"]),
    "陳氏臨行，素邀令作詩敘别，固辭不免，乃爲絶句曰：今日何遷次，新官對舊官。": (
        "陳氏臨行，素邀令作詩敘别，固辭不免，乃爲絶句曰：",
        ["今日何遷次，", "新官對舊官。"],
    ),
    "笑啼俱不敢，方驗作人難。": (None, ["笑啼俱不敢，", "方驗作人難。"]),
    "其寢房内題詩云：將軍遣狼□，放置狗前頭。": (
        "其寢房内題詩云：",
        ["將軍遣狼□，", "放置狗前頭。"],
    ),
    "自非阿羅漢，誰能免作偷？": (None, ["自非阿羅漢，", "誰能免作偷？"]),
}


def split_prose(text: str) -> list[str]:
    """散文を文末記号（。？！）で分割する。括弧内は区切らない。"""
    out: list[str] = []
    cur = ""
    i = 0
    depth = 0
    while i < len(text):
        ch = text[i]
        cur += ch
        i += 1
        if ch in OPENERS:
            depth += 1
        elif ch in CLOSERS:
            depth = max(0, depth - 1)
        elif ch in TERM and depth == 0:
            while i < len(text) and text[i] in CLOSERS:
                cur += text[i]
                i += 1
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    src_lines = SRC_TXT.read_text(encoding="utf-8").splitlines()
    if len(src_lines) != 45:
        raise RuntimeError(f"整形原文の行数が45ではありません: {len(src_lines)}")
    p0 = json.loads((ROOT / "原文" / "source_meta.json").read_text(encoding="utf-8"))
    p0_lines = p0["stats"]["lines"]
    # 底本の段落番号 = 整形原文の行番号（1〜45）
    rows: list[dict] = []
    restored: dict[int, str] = {i: "" for i in range(1, len(src_lines) + 1)}

    section_id = "S00"
    section = "巻頭"
    subsection = ""

    def add(para_no: int, kind: str, text: str, basis: str, sid: str | None = None, sec: str | None = None, sub: str = "") -> None:
        nonlocal section_id, section, subsection
        if sid is not None:
            section_id, section, subsection = sid, sec, sub
        rows.append({
            "line_id": f"L{len(rows) + 1:03d}",
            "section_id": section_id,
            "section": section,
            "subsection": subsection,
            "paragraph_no": para_no,
            "kind": kind,
            "text": text,
            "split_basis": basis,
        })
        restored[para_no] += text

    section_order = 0
    for para_no, src in enumerate(src_lines, 1):
        kind_hint = p0_lines[para_no - 1]["kind"]
        if kind_hint in ("title", "edition", "volume_heading", "author"):
            add(para_no, "heading", src, BASIS_HEADING_FRONT, "S00", "巻頭")
            continue
        if kind_hint == "postface_heading":
            add(para_no, "heading", src, BASIS_HEADING_POSTFACE, "S02", "跋")
            continue
        if kind_hint == "postface":
            for s in split_prose(src):
                add(para_no, "prose", s, BASIS_PROSE)
            continue

        def add_prose(text: str, basis: str) -> None:
            """散文1行を追加。引用詩の行に一致する場合は詩行に分割する。"""
            if text in POEM_SPLITS:
                lead, poem_lines = POEM_SPLITS[text]
                if lead is not None:
                    add(para_no, "prose", lead, BASIS_POEM_LEAD)
                for pl in poem_lines:
                    add(para_no, "poem", pl, BASIS_POEM_LINE)
                return
            add(para_no, "prose", text, basis)

        # 本文（body / body_close）
        pos = 0
        for m in SECTION_HEADING_RE.finditer(src):
            pre = src[pos:m.start()]
            if pre:
                # 巻首欠損部（条1より前）か、条の続きの本文か、巻末結語か
                if section_id == "S00":
                    for s in split_prose(pre):
                        add(para_no, "prose", s, BASIS_PROSE_PREFIX, "S01", "巻首欠損部（前坊末尾）")
                elif kind_hint == "body_close":
                    for s in split_prose(pre):
                        add_prose(s, BASIS_PROSE_CLOSING)
                else:
                    for s in split_prose(pre):
                        add_prose(s, BASIS_PROSE)
            section_order += 1
            name = m.group(1)
            sid = f"T{section_order:02d}"
            add(para_no, "heading", m.group(0), BASIS_HEADING_SECTION, sid, name)
            pos = m.end()
        rest = src[pos:]
        if rest:
            if kind_hint == "body_close":
                for s in split_prose(rest):
                    add_prose(s, BASIS_PROSE_CLOSING)
            else:
                for s in split_prose(rest):
                    add_prose(s, BASIS_PROSE)

    # 条の見出し数チェック
    sec_heads = [r for r in rows if r["kind"] == "heading" and r["section_id"].startswith("T")]
    if len(sec_heads) != 50:
        raise RuntimeError(f"条見出しが50件ではありません: {len(sec_heads)}")

    # 復元照合: 段落ごと・全体
    for i, src in enumerate(src_lines, 1):
        if restored[i] != src:
            raise RuntimeError(f"整形原文の行{i}の復元が一致しません: {restored[i][:30]!r} vs {src[:30]!r}")
    if "".join(r["text"] for r in rows) != "".join(src_lines):
        raise RuntimeError("全体の復元が一致しません")

    OUT_TXT.write_text("\n".join(r["text"] for r in rows) + "\n", encoding="utf-8", newline="\n")

    fields = ["line_id", "section_id", "section", "subsection", "paragraph_no", "kind", "text", "split_basis"]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})

    stats = {
        "total_lines": len(rows),
        "heading_lines": sum(1 for r in rows if r["kind"] == "heading"),
        "prose_lines": sum(1 for r in rows if r["kind"] == "prose"),
        "poem_lines": sum(1 for r in rows if r["kind"] == "poem"),
        "poem_count": 3,
        "note_block_lines": 0,
        "source_paragraphs": len(src_lines),
        "sections": len({r["section_id"] for r in rows}),
        "sections_by_type": {
            "front": 1, "prefix": 1, "articles": 49 + 1, "postface": 1,
        },
        "article_count": 50,
        "source_chars": sum(len(l) for l in src_lines),
        "split_chars": sum(len(r["text"]) for r in rows),
        "restored_equal": True,
        "split_rule": "見出し: 巻頭4行＋条見出し50＋跋見出し1＝55行。散文: 文末（。？！）で分割、括弧内は区切らない。本文中に引用された五言絶句3首（12句）は詩行に分割。",
    }
    OUT_JSON.write_text(
        json.dumps({"stats": stats, "rows": rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
