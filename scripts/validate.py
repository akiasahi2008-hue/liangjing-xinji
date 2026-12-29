# -*- coding: utf-8 -*-
"""
T2-4: 兩京新記 和訳・解説ページの総合検証スクリプト。

検証項目:
  1. Phase 1 の確定値と原文照合（45行・7,017字／行分割377行／和訳377行・訳文12,433字・訳注70行／
     条50（坊49・市1）／欠字□75・口8／詩3首12行／抽出328件／GIS対応120/155）。
  2. 生成物の整合: 和訳/index.html が scripts/build_page.py の build_html(load_data()) と完全一致。
  3. 表示行: .t-row 377行が行対応表と1対1、原文・和訳の文字列が一致、□の個数が一致、
     訳注・校注ボックス70件、詩行12行、見出し55行、目次53節、GISボタン50条。
  4. 確定値・表示件数: 解説カード15枚、カテゴリ9、人物地名用語328件（坊50・寺観76・邸宅官署29・人物132・用語41）、
     entity-card 328枚、カードID一意、行参照の実在。
  5. T2-3 メタ情報: title/description/canonical/OGP/Twitter/license、OGP画像1200x630、noscript、
     出典（識典古籍の翻刻・正覺樓叢書本1881年重刊・来歴・利用条件・対校B/C/D）、GIS・ポータルリンク、単一HTML。
  6. 旧数値なし: 公開ページ・解説カードに旧数値（309行・寺塔記・寺条11件・175項目・大正藏T2093 等）がないこと。
  7. 公開範囲: 公開HTMLの href/src が公開許可先のみ（外部データ・原文JSON等を参照しない）。
  8. FTP: ホワイトリストが index.html と assets/ogp.png のみ、宛先 /public_html/hobby/史書/両京新記、
     認証情報の直書きなし。TASKS.md の T2 は完了、T3-1 は完了（FTP公開済み）、T3-2・T3-3 は未チェック。

使い方: python scripts/validate.py
"""
from __future__ import annotations

import importlib.util
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
errors: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        errors.append(msg)


def load_json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")

    # 確定値
    PARA_COUNT = 45
    SRC_CHARS = 7017
    LINE_COUNT = 377
    HEADING_LINES = 55
    PROSE_LINES = 310
    POEM_LINES = 12
    POEM_COUNT = 3
    SECTION_COUNT = 53
    ARTICLE_COUNT = 50
    ORIG_CHARS = 7017
    TRANS_CHARS = 12433
    NOTE_LINES = 70
    LACUNA_LINES = 39
    LACUNA_TOTAL = 75
    KOU_TOTAL = 8
    ENTITY_COUNT = 328
    CAT_COUNTS = {"坊": 50, "寺観": 76, "邸宅・官署": 29, "人物": 132, "用語": 41}
    GIS_TOTAL, GIS_MATCHED = 155, 120
    CARD_COUNT = 15
    CARD_CATS = 9
    TOC_ENTRIES = 53

    # ------------------------------------------------------------------
    # 1. Phase 1 の確定値・原文照合
    # ------------------------------------------------------------------
    src = (ROOT / "原文" / "兩京新記.txt").read_text(encoding="utf-8").splitlines()
    split_txt = (ROOT / "原文" / "兩京新記_行分割.txt").read_text(encoding="utf-8").splitlines()
    split = load_json("原文/行対応表.json")
    rows = split["rows"]
    tr = load_json("和訳/兩京新記_和訳.json")
    trows = tr["rows"]
    poems = load_json("和訳/詩注記.json")
    ent = load_json("解説/人物地名用語一覧.json")
    gis = load_json("解説/GIS対応表.json")
    cards = load_json("解説/解説カード.json")

    check(len(src) == PARA_COUNT, f"整形原文が{PARA_COUNT}行でない: {len(src)}")
    check(sum(len(x) for x in src) == SRC_CHARS, f"整形原文の字数が{SRC_CHARS}でない")
    check(len(split_txt) == LINE_COUNT, f"行分割が{LINE_COUNT}行でない: {len(split_txt)}")
    check(len(rows) == LINE_COUNT, f"行対応表が{LINE_COUNT}行でない")
    check("".join(split_txt) == "".join(src), "行分割の連結が整形原文（45行）と一致しない")
    check(split["stats"]["restored_equal"] is True, "行対応表のrestored_equalがTrueでない")
    check(sum(len(r["text"]) for r in rows) == SRC_CHARS, "行分割の字数が7,017でない")
    kinds = Counter(r["kind"] for r in rows)
    check(kinds["heading"] == HEADING_LINES, f"見出し行が{HEADING_LINES}でない: {kinds['heading']}")
    check(kinds["prose"] == PROSE_LINES, f"散文行が{PROSE_LINES}でない: {kinds['prose']}")
    check(kinds["poem"] == POEM_LINES, f"詩行が{POEM_LINES}でない: {kinds['poem']}")
    check(len({r["section_id"] for r in rows}) == SECTION_COUNT, f"節数が{SECTION_COUNT}でない")
    check(sum(1 for r in rows if r["kind"] == "heading" and r["section_id"].startswith("T")) == ARTICLE_COUNT, "条見出しが50でない")
    check(len(poems) == POEM_COUNT, f"詩注記が{POEM_COUNT}首でない")
    check(sum(len(p["line_ids"]) for p in poems) == POEM_LINES, "詩注記の行数が12でない")

    check(len(trows) == LINE_COUNT, f"和訳が{LINE_COUNT}行でない")
    check("".join(r["original"] for r in trows) == "".join(r["text"] for r in rows), "和訳JSONの原文が行対応表と一致しない")
    check(all(r["translation"].strip() for r in trows), "空の訳文がある")
    check(all(r["original"].count("□") == r["translation"].count("□") for r in trows), "訳文の□の個数が原文と一致しない")
    check(sum(len(r["translation"]) for r in trows) == TRANS_CHARS, f"訳文字数が{TRANS_CHARS}でない: {sum(len(r['translation']) for r in trows)}")
    check(sum(1 for r in trows if r["note"]) == NOTE_LINES, f"訳注行が{NOTE_LINES}でない")
    check(sum(1 for r in trows if "□" in r["original"]) == LACUNA_LINES, f"□を含む行が{LACUNA_LINES}でない")
    check(sum(r["original"].count("□") for r in trows) == LACUNA_TOTAL, f"原文の□の総数が{LACUNA_TOTAL}でない")
    check(sum(r["original"].count("口") for r in trows) == KOU_TOTAL, f"原文の口の総数が{KOU_TOTAL}でない")
    check(sum(r["translation"].count("□") for r in trows) == LACUNA_TOTAL, "訳文の□の総数が原文と一致しない")
    check(tr["stats"]["translation_chars"] == TRANS_CHARS and tr["stats"]["note_lines"] == NOTE_LINES, "和訳JSONのstatsが確定値と違う")

    check(ent["total"] == ENTITY_COUNT, f"抽出総数が{ENTITY_COUNT}でない: {ent['total']}")
    check(ent["counts"] == CAT_COUNTS, f"カテゴリ件数が一致しない: {ent['counts']}")
    line_ids = {r["line_id"] for r in rows}
    check(all(x in line_ids for it in ent["items"] for x in it["refs"]), "抽出項目に実在しない行IDがある")
    check(all(it["refs"] for it in ent["items"]), "参照なしの抽出項目がある")
    check(all(it.get("description") for it in ent["items"]), "説明なしの抽出項目がある")
    gs = gis["summary"]
    check(gs["all"]["total"] == GIS_TOTAL and gs["all"]["matched"] == GIS_MATCHED, f"GIS対応が{GIS_MATCHED}/{GIS_TOTAL}でない: {gs['all']}")
    check(gs["坊"]["matched"] == 49 and gs["寺観"]["matched"] == 62 and gs["邸宅・官署"]["matched"] == 9, "GIS内訳が確定値と違う")
    check(len(cards["cards"]) == CARD_COUNT, f"解説カードが{CARD_COUNT}枚でない: {len(cards['cards'])}")
    check(len(cards["categories"]) == CARD_CATS, f"解説カテゴリが{CARD_CATS}でない")
    ids = [c["id"] for c in cards["cards"]]
    check(len(ids) == len(set(ids)), "解説カードIDに重複がある")
    for c in cards["cards"]:
        for lid in c.get("row_range", []):
            check(lid in line_ids, f"カード{c['id']}の行参照が実在しない: {lid}")
        for f in c.get("foot", []):
            check(f["line"] in line_ids, f"カード{c['id']}のfoot行が実在しない: {f['line']}")
    check({c["category"] for c in cards["cards"]} <= {c["key"] for c in cards["categories"]}, "カードのカテゴリがcategoriesにない")

    # ------------------------------------------------------------------
    # 2. HTML 再生成一致
    # ------------------------------------------------------------------
    html_path = ROOT / "和訳" / "index.html"
    html_text = html_path.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location("build_page_ryokyo", SCRIPTS / "build_page.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    regenerated = mod.build_html(mod.load_data())
    check(html_text == regenerated, "和訳/index.html が build_page.py の再生成結果と一致しない")

    # ------------------------------------------------------------------
    # 3. 表示行の照合
    # ------------------------------------------------------------------
    row_divs = re.findall(r'<div id="row-(\d+)" class="([^"]*)" data-row-idx="(\d+)" data-line-id="(L\d{3})" data-kind="(\w+)" data-section="([^"]*)" data-section-id="(S\d+|T\d+)"[^>]*>', html_text)
    check(len(row_divs) == LINE_COUNT, f"HTMLの.t-rowが{LINE_COUNT}行でない: {len(row_divs)}")
    check([r[3] for r in row_divs] == [r["line_id"] for r in rows], "HTML行のline-id順が行対応表と一致しない")
    check(sum(1 for r in row_divs if "is-heading" in r[1]) == HEADING_LINES, "HTML見出し行が55でない")
    check(sum(1 for r in row_divs if "is-poem" in r[1]) == POEM_LINES, "HTML詩行が12でない")
    check(html_text.count("class=\"collation-line\"") == NOTE_LINES, f"HTMLの訳注・校注ボックスが{NOTE_LINES}でない: {html_text.count('class=\"collation-line\"')}")
    check(html_text.count('class="gis-link-btn"') >= ARTICLE_COUNT, "GISボタンが50条分ない")
    check(html_text.count("<article class=\"entity-card\"") == ENTITY_COUNT, "entity-cardが328枚でない")
    check(html_text.count('<section class="comm-card"') == CARD_COUNT, "comm-cardが15枚でない")
    check(html_text.count('class="toc-chapter-link"') == TOC_ENTRIES, f"目次が{TOC_ENTRIES}節でない")
    check('id="poem-notes"' in html_text and 'data-jump-poem="1"' in html_text, "詩注記への導線がない")
    check(html_text.count('class="poem-note-item"') == POEM_COUNT, "詩注記カードの詩が3首でない")
    check(html_text.count("□") >= LACUNA_TOTAL, "HTMLに欠字□が保持されていない")
    check(html_text.count("口") >= KOU_TOTAL, "HTMLに原文の口が保持されていない")
    check(html_text.count('<span class="orig-note" title="原文の割り注">') == 0, "底本Aにない原文の割り注spanが付与されている")
    check("83箇所" not in html_text, "公開HTMLに誤った欠字数（83箇所）が残る")
    check('class="tr-gloss"' in html_text and 'class="col-note"' in html_text, "訳者補足・校注のクラスがない")
    # 行の中身: translation-line と orig-text を抽出して照合
    row_blocks = re.findall(r'<div id="row-\d+" class="[^"]*"[^>]*>.*?(?=<div id="row-\d+" |<div class="nav-bottom">)', html_text, re.S)
    check(len(row_blocks) == LINE_COUNT, f"行ブロックが{LINE_COUNT}でない: {len(row_blocks)}")
    if len(row_blocks) == LINE_COUNT:
        for i, (blk, r) in enumerate(zip(row_blocks, trows)):
            m = re.search(r'<p class="translation-line"[^>]*>(.*?)</p>', blk, re.S)
            o = re.search(r'<span class="orig-text">(.*?)</span>', blk, re.S)
            if not m or not o:
                errors.append(f"row-{i} に translation-line / orig-text がない")
                continue
            t_txt = re.sub(r"<[^>]+>", "", m.group(1))
            o_txt = re.sub(r"<[^>]+>", "", o.group(1))
            if t_txt != r["translation"]:
                errors.append(f"{r['line_id']} のHTML訳文が和訳JSONと一致しない")
                break
            if o_txt != r["original"]:
                errors.append(f"{r['line_id']} のHTML原文が行対応表と一致しない")
                break

    # ------------------------------------------------------------------
    # 4. メタ情報・OGP・noscript・出典
    # ------------------------------------------------------------------
    for pat, label in [
        (r'<title>兩京新記 和訳・解説（唐・韋述／開元期・現存 巻第三残巻）</title>', "title"),
        (r'<meta name="description" content="[^"]*全377行・条50件[^"]*人物地名用語328項目[^"]*"', "description"),
        (r'<link rel="canonical" href="https://aki-asahi.com/hobby/史書/両京新記/index.html">', "canonical"),
        (r'<meta property="og:image" content="https://aki-asahi.com/hobby/史書/両京新記/assets/ogp.png">', "og:image"),
        (r'<meta name="twitter:card" content="summary_large_image">', "twitter:card"),
        (r'<meta name="license" content="[^"]*正覺樓叢書本[^"]*パブリックドメイン[^"]*識典古籍[^"]*"', "license meta"),
        (r'<noscript>', "noscript"),
        (r'識典古籍「兩京新記」', "出典: 識典古籍"),
        (r'正覺樓叢書本（1881年重刊', "底本: 正覺樓叢書本1881年"),
        (r'金沢文庫本', "来歴: 金沢文庫本"),
        (r'佚存叢書', "来歴: 佚存叢書"),
        (r'利用條件', "利用条件"),
        (r'../長安志/map/index.html', "GISリンク"),
        (r'../史書.html', "ポータルリンク"),
        (r'https://www.shidianguji.com/zh/book/CADAL01026806/chapter/1l0azvqiue0i3', "底本URL"),
    ]:
        check(re.search(pat, html_text) is not None, f"メタ情報の欠落: {label}")

    ogp = (ROOT / "assets" / "ogp.png").read_bytes()
    check(ogp[:8] == b"\x89PNG\r\n\x1a\n", "ogp.png がPNGでない")
    w, h = struct.unpack(">II", ogp[16:24])
    check((w, h) == (1200, 630), f"ogp.png が1200x630でない: {w}x{h}")

    # 単一HTML（外部CSS/JSを参照しない。styleはhead用とnoscript用の2つ、scriptは1つ）
    check("<link rel=\"stylesheet\"" not in html_text and "<script src=" not in html_text, "外部CSS/JSを参照している")
    check(html_text.count("<style>") == 2 and html_text.count("<script>") == 1, "style/scriptの構成が想定と違う")

    # ------------------------------------------------------------------
    # 5. 旧数値なし
    # ------------------------------------------------------------------
    for bad in ["寺塔記", "戦艦", "309行", "全309", "寺条11", "175項目", "大正藏", "T2093", "CC BY-SA 4.0（出典: Wikisource", "底本（版本）は未確定"]:
        check(bad not in html_text, f"公開HTMLに旧数値・他作品の語が残る: {bad}")
    for c in cards["cards"]:
        s = json.dumps(c, ensure_ascii=False)
        for bad in ["309行", "寺条11", "175項目", "大正藏", "T2093"]:
            check(bad not in s, f"解説カード{c['id']}に旧数値が残る: {bad}")

    # ------------------------------------------------------------------
    # 6. 公開範囲（href/src）
    # ------------------------------------------------------------------
    allowed_prefixes = (
        "#", "https://aki-asahi.com/hobby/史書/両京新記/", "../史書.html", "../長安志/map/index.html",
        "https://www.shidianguji.com/zh/book/CADAL01026806/chapter/1l0azvqiue0i3",
    )
    for attr, val in re.findall(r'(href|src)="([^"]+)"', html_text):
        if attr == "src" and val.startswith("data:"):
            continue
        check(any(val.startswith(p) for p in allowed_prefixes), f"公開範囲外のリンク: {attr}={val}")
    hrefs = re.findall(r'href="([^"]+)"', html_text) + re.findall(r'src="([^"]+)"', html_text)
    check(not any(("原文/" in h or "解説/" in h or ".json" in h or ".csv" in h) for h in hrefs), "HTMLのリンクが公開対象外のデータファイルを参照している")

    # ------------------------------------------------------------------
    # 7. FTPスクリプト・TASKS
    # ------------------------------------------------------------------
    ftp_src = (SCRIPTS / "ftp_upload_ryokyo.py").read_text(encoding="utf-8")
    check('REMOTE_ROOT = "/public_html/hobby/史書/両京新記"' in ftp_src, "FTP宛先が /public_html/hobby/史書/両京新記 でない")
    check('("index.html", "和訳/index.html", "index.html")' in ftp_src and '("ogp.png", "assets/ogp.png", "assets/ogp.png")' in ftp_src, "FTPホワイトリストが想定と違う")
    check(ftp_src.count('("') >= 2 and "WHITELIST" in ftp_src, "FTPホワイトリスト定義がない")
    check("--dry-run" in ftp_src, "FTPスクリプトに --dry-run がない")
    # 認証情報の直書きがないこと（環境変数名とレジストリ読み込みのみ）
    check(not re.search(r'(?:FTP_PASS|password)\s*=\s*["\'][^"\']+["\']', ftp_src), "FTPパスワードらしき直書きがある")
    check("os.environ.get" in ftp_src, "FTP認証情報が環境変数方式でない")
    # HTML内に認証情報らしき文字列がない
    check(not re.search(r'FTP_(PASS|USER|HOST)', html_text), "公開HTMLにFTP関連の語がある")

    tasks = (ROOT / "TASKS.md").read_text(encoding="utf-8")
    for t in ["T0-1", "T0-2", "T1-1", "T1-2", "T1-3", "T2-1", "T2-2", "T2-3", "T2-4"]:
        m = re.search(rf"- \[( |x)\] {t}\.", tasks)
        check(m is not None and m.group(1) == "x", f"TASKS.md の {t} が完了チェックでない")
    # T3-1（FTP公開・commit/push）は所有者指示により完了、T3-2（ポータル掲載）・T3-3（GIS出典追加）は別タスクで未チェック
    for t in ["T3-2", "T3-3"]:
        m = re.search(rf"- \[( |x)\] {t}\.", tasks)
        check(m is not None and m.group(1) == " ", f"TASKS.md の {t} が未チェックでない（ポータル・GISは別タスクのはず）")

    # 出力
    if errors:
        print(f"検証エラー: {len(errors)}件")
        for e in errors:
            print("  -", e)
        return 1
    print("検証OK: エラー0件")
    print(f"  行: {len(rows)}（見出し{kinds['heading']}・散文{kinds['prose']}・詩{kinds['poem']}）/ 節{SECTION_COUNT} / 条{ARTICLE_COUNT}")
    print(f"  原文{SRC_CHARS}字 / 訳文{TRANS_CHARS}字 / 訳注{NOTE_LINES}行 / 欠字□{LACUNA_TOTAL}（{LACUNA_LINES}行）")
    print(f"  抽出{ENTITY_COUNT}件 {CAT_COUNTS} / GIS対応{GIS_MATCHED}/{GIS_TOTAL} / 解説カード{CARD_COUNT}枚 / カテゴリ{CARD_CATS}")
    print(f"  HTML {len(html_text):,}文字 / 再生成一致 / メタ情報・公開範囲・FTPホワイトリスト・TASKSチェック OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
