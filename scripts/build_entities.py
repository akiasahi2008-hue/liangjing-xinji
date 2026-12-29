# -*- coding: utf-8 -*-
"""
T1-3: 坊・寺観・邸宅・人物・用語の抽出と一覧化、唐長安ミクロGIS対応表を作成する。

入力: 原文/行対応表.json、scripts/entities_data.py、../長安志/map/data/places.json・fang.json（読み取りのみ）
出力:
  解説/人物地名用語一覧.json / .md
  解説/GIS対応表.json / .md
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "原文" / "行対応表.json"
GIS_DIR = ROOT.parent / "長安志" / "map" / "data"
OUT_DIR = ROOT / "解説"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entities_data as ED  # noqa: E402


def lid_num(lid: str) -> int:
    return int(lid[1:])


def compact_refs(ids: list[str]) -> str:
    nums = sorted({lid_num(x) for x in ids})
    if not nums:
        return ""
    ranges = []
    start = prev = nums[0]
    for n in nums[1:]:
        if n == prev + 1:
            prev = n
            continue
        ranges.append((start, prev))
        start = prev = n
    ranges.append((start, prev))
    parts = [f"L{a:03d}" if a == b else f"L{a:03d}–L{b:03d}" for a, b in ranges]
    return "、".join(parts)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"\s+", "", s)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    table = json.loads(TABLE.read_text(encoding="utf-8"))
    rows = table["rows"]
    by_id = {r["line_id"]: r for r in rows}
    sec_rows: dict[str, list[dict]] = {}
    for r in rows:
        sec_rows.setdefault(r["section_id"], []).append(r)
    sec_order = list(sec_rows.keys())

    # ---------------- GIS 読み込み ----------------
    pl = json.loads((GIS_DIR / "places.json").read_text(encoding="utf-8"))
    fg = json.loads((GIS_DIR / "fang.json").read_text(encoding="utf-8"))
    gis_fangs = {f["name"]: f for f in fg["fangs"]}
    gis_fang_by_id = {f["id"]: f for f in fg["fangs"]}
    gis_places = pl["places"]
    gis_places_by_fang: dict[str, list[dict]] = {}
    for p in gis_places:
        if p.get("fang_id"):
            gis_places_by_fang.setdefault(p["fang_id"], []).append(p)

    def match_gis(hint: str | None, name: str, our_fang_gis: str | None) -> dict:
        def cand_fang(p):
            f = gis_fang_by_id.get(p.get("fang_id"))
            return f["name"] if f else None

        candidates = []
        used_hint = False
        for k in [hint, name]:
            if not k:
                continue
            nk = norm(k)
            hits = [p for p in gis_places if norm(p["name"]) == nk]
            if hits:
                used_hint = (k == hint)
                if used_hint:
                    # 明示ヒント（表記揺れ・先行研究で同定したもの）は坊が異なっても許容
                    candidates = hits
                else:
                    # 名称一致のみの場合は、本伝の坊と一致するものだけを採る
                    if our_fang_gis:
                        candidates = [p for p in hits if cand_fang(p) in (our_fang_gis, None)]
                    else:
                        candidates = hits
                if candidates:
                    break
        if not candidates:
            # 坊内の類似名も探す（部分一致）
            fid = gis_fangs.get(our_fang_gis, {}).get("id") if our_fang_gis else None
            if fid:
                nk = norm(hint or name)
                for p in gis_places_by_fang.get(fid, []):
                    if nk and (nk in norm(p["name"]) or norm(p["name"]) in nk) and len(norm(p["name"])) >= 2:
                        candidates.append(p)
        if not candidates:
            return {"status": "gis_unlisted"}
        chosen = None
        if our_fang_gis:
            for p in candidates:
                if cand_fang(p) == our_fang_gis:
                    chosen = p
                    break
        if chosen is None:
            chosen = candidates[0]
        f = gis_fang_by_id.get(chosen.get("fang_id"))
        return {
            "status": "matched",
            "place_id": chosen["id"],
            "place_name": chosen["name"],
            "kind": chosen["kind"],
            "fang_id": chosen.get("fang_id"),
            "fang_name": f["name"] if f else None,
            "gis_confidence": chosen.get("confidence"),
            "candidate_count": len(candidates),
            "fang_mismatch": bool(our_fang_gis and f and f["name"] != our_fang_gis),
        }

    items = []

    # ---------------- 坊（T01〜T50） ----------------
    for sid in [s for s in sec_order if s.startswith("T")]:
        rws = sec_rows[sid]
        head = rws[0]
        name = head["section"]
        gis_name, conf, note = ED.FANG_GIS.get(sid, (None, "", ""))
        f = gis_fangs.get(gis_name) if gis_name else None
        gis = {
            "status": "matched" if f else "gis_unlisted",
            "fang_id": f["id"] if f else None,
            "fang_name": f["name"] if f else None,
            "side": f.get("side") if f else None,
            "street": f.get("street") if f else None,
            "gis_confidence": f.get("confidence") if f else None,
        }
        items.append({
            "category": "坊",
            "name": name,
            "reading": "",
            "description": ED.FANG_SUMMARY.get(sid, ""),
            "section_ids": [sid],
            "sections": [name],
            "refs": [r["line_id"] for r in rws],
            "refs_compact": compact_refs([r["line_id"] for r in rws]),
            "confidence": conf or "高",
            "gis": gis,
            "note": note,
        })

    # ---------------- 寺観・邸宅・人物・用語 ----------------
    scoped_only = {"漢宣帝", "漢武帝", "戾太子", "史良娣"}  # 同字の別人・他時代の語を拾わないため条内のみ
    for e in ED.ENTITIES:
        refs = []
        kws = e["keywords"]
        if e["name"] in scoped_only:
            scan_rows = [r for sid in e["section_ids"] for r in sec_rows.get(sid, [])]
        else:
            scan_rows = rows  # 全行からキーワード一致を収集（言及箇所を漏らさない）
        exs = e.get("exclude", [])
        for r in scan_rows:
            if any(k and k in r["text"] for k in kws) and not any(x in r["text"] for x in exs):
                refs.append(r["line_id"])
        refs = sorted(set(refs), key=lid_num)
        sections = []
        for sid in e["section_ids"]:
            rws = sec_rows.get(sid, [])
            if rws and rws[0]["section"] not in sections:
                sections.append(rws[0]["section"])
        for lid in refs:
            sec = by_id[lid]["section"]
            if sec not in sections:
                sections.append(sec)
        if not refs:
            # キーワードに一致しない場合は条の全行を参照（要確認）
            for sid in e["section_ids"]:
                refs.extend(r["line_id"] for r in sec_rows.get(sid, []))
            refs = sorted(set(refs), key=lid_num)
        gis = {"status": "not_applicable"}
        if e["category"] in ("寺観", "邸宅・官署"):
            fang_gis_name = None
            if len(e["section_ids"]) == 1:
                fang_gis_name = ED.FANG_GIS.get(e["section_ids"][0], (None,))[0]
            gis = match_gis(e.get("gis_hint"), e["name"], fang_gis_name)
            if gis["status"] == "gis_unlisted" and e.get("gis_hint"):
                gis = match_gis(e["gis_hint"], e["name"], None)
        items.append({
            "category": e["category"],
            "name": e["name"],
            "reading": e["reading"],
            "description": e["description"],
            "section_ids": e["section_ids"],
            "sections": sections,
            "refs": refs,
            "refs_compact": compact_refs(refs),
            "confidence": e["confidence"],
            "gis": gis,
            "note": e.get("note", ""),
        })

    # ---------------- 並び順・統計 ----------------
    cat_order = ["坊", "寺観", "邸宅・官署", "人物", "用語"]
    items.sort(key=lambda it: (cat_order.index(it["category"]), lid_num(it["refs"][0]) if it["refs"] else 9999, it["name"]))
    counts = Counter(it["category"] for it in items)
    out = {
        "title": "『兩京新記』巻第三残巻 坊・寺観・邸宅・人物・用語一覧",
        "source": "底本: 識典古籍「兩京新記」（正覺樓叢書本1881年重刊の翻刻）／行IDは原文/行対応表.json（T1-1・全377行）に対応。",
        "total": len(items),
        "counts": {k: counts.get(k, 0) for k in cat_order},
        "note": "推定には「と見られる」「可能性がある」と明記した。原文の誤刻・欠字は書き換えず、noteに記録した。",
        "items": items,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "人物地名用語一覧.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    md = [
        "# 『兩京新記』巻第三残巻 坊・寺観・邸宅・人物・用語一覧",
        "",
        "- 底本: 識典古籍「兩京新記」（正覺樓叢書本1881年重刊の翻刻）",
        f"- 総数: **{len(items)}件**（カテゴリ別: " + "／".join(f"{k} {counts.get(k, 0)}" for k in cat_order) + "）",
        "- 行ID は原文/行対応表.json（T1-1・全377行）に対応。推定には「と見られる」と明記。",
        "- GIS は 唐長安ミクロGIS（../長安志/map/data/places.json・fang.json）との照合結果。詳細は `解説/GIS対応表.md`。",
        "",
    ]
    for cat in cat_order:
        cat_items = [it for it in items if it["category"] == cat]
        md += [f"## {cat}（{len(cat_items)}件）", "", "| 名称 | 読み | 説明 | 出典条 | 行ID | 確度 |", "|---|---|---|---|---|---|"]
        for it in cat_items:
            desc = it["description"].replace("|", "｜")
            if it.get("note"):
                desc += f"（注: {it['note']}）"
            g = it.get("gis", {})
            if g.get("status") == "matched":
                desc += f"〔GIS: {g.get('place_id')} {g.get('place_name')}〕"
            secs = "・".join(it["sections"]) if it["sections"] else ""
            md.append(f"| {it['name']} | {it['reading']} | {desc} | {secs} | {it['refs_compact']} | {it['confidence']} |")
        md.append("")
    (OUT_DIR / "人物地名用語一覧.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")

    # ---------------- GIS対応表 ----------------
    gis_rows = []
    for it in items:
        if it["category"] not in ("坊", "寺観", "邸宅・官署"):
            continue
        g = it.get("gis", {})
        rec = {
            "name": it["name"],
            "category": it["category"],
            "sections": it["sections"],
            "refs_compact": it["refs_compact"],
            "status": g.get("status"),
            "place_id": g.get("place_id"),
            "place_name": g.get("place_name"),
            "gis_kind": g.get("kind"),
            "fang_id": g.get("fang_id"),
            "fang_name": g.get("fang_name"),
            "gis_confidence": g.get("gis_confidence"),
            "our_confidence": it["confidence"],
            "note": it.get("note", ""),
        }
        if it["category"] == "坊":
            rec["note"] = it.get("note", "")
        gis_rows.append(rec)

    def st_counts(cat=None):
        xs = [r for r in gis_rows if cat is None or r["category"] == cat]
        return {
            "total": len(xs),
            "matched": sum(1 for r in xs if r["status"] == "matched"),
            "gis_unlisted": sum(1 for r in xs if r["status"] != "matched"),
        }

    gis_out = {
        "title": "唐長安ミクロGIS 既存施設・坊との対応表",
        "source": "唐長安ミクロGIS: ../長安志/map/data/places.json（施設700件）・fang.json（坊109件）を読み取り参照",
        "summary": {
            "坊": st_counts("坊"),
            "寺観": st_counts("寺観"),
            "邸宅・官署": st_counts("邸宅・官署"),
            "all": st_counts(None),
        },
        "rows": gis_rows,
    }
    (OUT_DIR / "GIS対応表.json").write_text(json.dumps(gis_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    gmd = [
        "# 唐長安ミクロGIS 既存施設・坊との対応表",
        "",
        "- GIS: ../長安志/map/data/places.json（施設700件）・fang.json（坊109件）を読み取り参照。",
        f"- 坊: 本伝50件（坊49・西市1）のうち GIS坊と対応 **{st_counts('坊')['matched']}件**、未対応 **{st_counts('坊')['gis_unlisted']}件**",
        f"- 寺観: 本伝{st_counts('寺観')['total']}件のうち GIS施設と対応 **{st_counts('寺観')['matched']}件**、GIS未収録 **{st_counts('寺観')['gis_unlisted']}件**",
        f"- 邸宅・官署: 本伝{st_counts('邸宅・官署')['total']}件のうち GIS施設と対応 **{st_counts('邸宅・官署')['matched']}件**、GIS未収録 **{st_counts('邸宅・官署')['gis_unlisted']}件**",
        "",
        "## 坊の対応（50件）",
        "",
        "| # | 本伝の坊名 | 出典条 | 行ID | GIS対応 | fang_id | GIS坊名 | 確度 | 備考 |",
        "|---:|---|---|---|---|---|---|---|---|",
    ]
    k = 0
    for r in gis_rows:
        if r["category"] != "坊":
            continue
        k += 1
        gmd.append(f"| {k} | {r['name']} | {'・'.join(r['sections'])} | {r['refs_compact']} | {'対応' if r['status']=='matched' else '未対応'} | {r['fang_id'] or ''} | {r['fang_name'] or ''} | {r['our_confidence']} | {r['note']} |")
    gmd += [
        "",
        "## 寺観の対応",
        "",
        "| # | 寺観名 | 出典条 | 行ID | GIS対応 | place_id | GIS名 | GIS坊 | GIS確度 | 備考 |",
        "|---:|---|---|---|---|---|---|---|---|---|",
    ]
    k = 0
    for r in gis_rows:
        if r["category"] != "寺観":
            continue
        k += 1
        note = r["note"] or ""
        gmd.append(f"| {k} | {r['name']} | {'・'.join(r['sections'])} | {r['refs_compact']} | {'対応' if r['status']=='matched' else 'GIS未収録'} | {r['place_id'] or ''} | {r['place_name'] or ''} | {r['fang_name'] or ''} | {r['gis_confidence'] or ''} | {note} |")
    gmd += [
        "",
        "## 邸宅・官署の対応",
        "",
        "| # | 名称 | 出典条 | 行ID | GIS対応 | place_id | GIS名 | GIS坊 | GIS確度 | 備考 |",
        "|---:|---|---|---|---|---|---|---|---|---|",
    ]
    k = 0
    for r in gis_rows:
        if r["category"] != "邸宅・官署":
            continue
        k += 1
        note = r["note"] or ""
        gmd.append(f"| {k} | {r['name']} | {'・'.join(r['sections'])} | {r['refs_compact']} | {'対応' if r['status']=='matched' else 'GIS未収録'} | {r['place_id'] or ''} | {r['place_name'] or ''} | {r['fang_name'] or ''} | {r['gis_confidence'] or ''} | {note} |")
    gmd.append("")
    (OUT_DIR / "GIS対応表.md").write_text("\n".join(gmd) + "\n", encoding="utf-8", newline="\n")

    print("items", len(items), dict(counts))
    print("gis summary", json.dumps(gis_out["summary"], ensure_ascii=False))
    # 参照なしチェック
    empty = [it["name"] for it in items if not it["refs"]]
    print("no-ref items", empty)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
