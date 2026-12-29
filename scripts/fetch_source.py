# -*- coding: utf-8 -*-
"""
『兩京新記』底本・対校資料を取得し、整形原文・メタデータ・校注候補を生成する。

【底本（所有者判断 2026-12-29 / Issue #1 comment）】
  識典古籍「兩京新記」（CADAL01026806、正覺樓叢書本の翻刻）
    https://www.shidianguji.com/zh/book/CADAL01026806/chapter/1l0azvqiue0i3
  底本は光緒七年（1881）仲冬重刊の正覺樓叢書本。巻首表示は「兩京新記卷第一」だが
  内容は現存の巻第三残巻（天瀑跋「題兩京新記後」を含む）。
  對象範圍は現存の巻第三残巻のみ。他書引用の佚文は含めない（將來の擴張）。

【對校資料】
  B: ctext「兩京新記」正覺樓叢書本 OCR  https://ctext.org/wiki.pl?if=gb&res=260210&chapter=111192
  C: ctext「兩京新記」粵雅堂叢書本 OCR  https://ctext.org/wiki.pl?if=gb&res=470823&chapter=63936
  D: 國立公文書館デジタルアーカイブ 內閣文庫『佚存叢書』兩京新記（IImage 24コマ、寛政11年活字刊本）
     https://www.digital.archives.go.jp/item/592528  (IIIF manifest: 590647)
  ※ Wikisource には「兩京新記」の獨立ページが存在しない（2026-12-29 確認、logs 0件）。

【整形方針】
  - 底本の SSR HTML <article class="chapter-reader"> 内の p / h2 を 1行＝1見出し/1段落 とする。
  - 原文の文字は一切書き換えない（異體字・欠字□・誤刻と見られる字もそのまま）。
  - 最終段落だけ「右皇城西第三街之十三坊。」「題兩京新記後」「唐韋述撰。…」の3行に分割する
    （文字の增減なし。連結すると元の段落と完全一致）。
  - 割り注は底本の表示どおり本文中に置く（現行底本は「卷首殘闕」の注記を表示しない）。

使い方:
  python scripts/fetch_source.py
  python scripts/fetch_source.py --offline   # 取得済みの原文/內のHTMLから再生成
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import html as html_mod
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "原文"

# --- 底本 A: 識典古籍 -------------------------------------------------------
A_URL = "https://www.shidianguji.com/zh/book/CADAL01026806/chapter/1l0azvqiue0i3"
A_BOOK_ID = "CADAL01026806"
A_CHAPTER_ID = "1l0azvqiue0i3"
A_RAW_HTML = "識典古籍_底本.html"
A_GOOGLEBOT_UA = "Googlebot/2.1 (+http://www.google.com/bot.html)"  # SSR HTML を返す
A_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"

# --- 對校 B/C: ctext --------------------------------------------------------
B_RES, B_CHAPTER = "260210", "111192"  # 正覺樓叢書本
C_RES, C_CHAPTER = "470823", "63936"   # 粵雅堂叢書本
CTEXT_URL = "https://ctext.org/wiki.pl?if=gb&res={res}&chapter={chapter}"

# --- 對校 D: 國立公文書館デジタルアーカイブ（佚存叢書本の畫像） -----------
D_ITEM = "https://www.digital.archives.go.jp/item/592528"
D_VIEWER = "https://www.digital.archives.go.jp/img/590647"
D_MANIFEST = "https://www.digital.archives.go.jp/api/iiif/590647/manifest.json"

# --- Wikisource（不存在確認用） --------------------------------------------
WIKISOURCE_TITLES = ["兩京新記", "两京新记", "両京新記"]
WIKISOURCE_API = "https://zh.wikisource.org/w/api.php"

REQUEST_INTERVAL = 1.0

HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]")


def count_han(text: str) -> int:
    return len(HAN_RE.findall(text))


def http_get(url: str, headers: dict | None = None, retries: int = 4, timeout: int = 90) -> str:
    hdrs = {"User-Agent": A_UA, "Accept-Language": "zh-CN,zh;q=0.9,ja;q=0.8"}
    if headers:
        hdrs.update(headers)
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as exc:  # 429 など
            last = exc
            time.sleep(6 * (attempt + 1))
    raise RuntimeError(f"取得失敗: {url} ({last})")


# ---------------------------------------------------------------------------
# 底本 A の取得・整形
# ---------------------------------------------------------------------------
def fetch_base_html(offline: bool) -> str:
    path = OUT_DIR / A_RAW_HTML
    if offline:
        return path.read_text(encoding="utf-8")
    text = http_get(A_URL, headers={"User-Agent": A_GOOGLEBOT_UA})
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8", newline="\n")
    time.sleep(REQUEST_INTERVAL)
    return text


def parse_base_article(html_text: str) -> list[tuple[str, str]]:
    """<article class="chapter-reader ..."> 内の p / h2 を (tag, text) の順で返す。"""
    m = re.search(r'<article[^>]*class="[^"]*chapter-reader[^"]*"[^>]*>(.*?)</article>', html_text, re.S)
    if not m:
        raise RuntimeError("底本 HTML に chapter-reader の article が見つかりません")
    body = m.group(1)
    items: list[tuple[str, str]] = []
    for mm in re.finditer(r"<(h2|p)[^>]*>(.*?)</\1>", body, re.S):
        tag = mm.group(1)
        text = html_mod.unescape(re.sub(r"<[^>]+>", "", mm.group(2))).replace("\xa0", " ").strip()
        if text:
            items.append((tag, text))
    return items


def build_formatted(items: list[tuple[str, str]]) -> list[dict]:
    """底本の段落を整形行（1行＝見出し/段落）に変換する。文字は変更しない。"""
    lines: list[dict] = []
    n = len(items)
    for i, (tag, text) in enumerate(items):
        if i == n - 1:
            # 最終段落: 本文末尾 + 跋見出し + 跋本文 の3行に分割（文字は保存）
            m = re.match(r"^(右皇城西第三街之十三坊。)(題兩京新記後)(.*)$", text, re.S)
            if not m:
                raise RuntimeError("最終段落の想定した分割位置が見つかりません")
            if "".join(m.groups()) != text:
                raise RuntimeError("最終段落の分割で文字が変化しました")
            lines.append({"kind": "body_close", "text": m.group(1)})
            lines.append({"kind": "postface_heading", "text": m.group(2)})
            lines.append({"kind": "postface", "text": m.group(3)})
        elif i == 0:
            lines.append({"kind": "title", "text": text})
        elif i == 1:
            lines.append({"kind": "edition", "text": text})
        elif i == 2:
            lines.append({"kind": "volume_heading", "text": text})
        elif i == 3:
            lines.append({"kind": "author", "text": text})
        else:
            lines.append({"kind": "body", "text": text})
    for k, ln in enumerate(lines, 1):
        ln["line"] = k
    return lines


# ---------------------------------------------------------------------------
# 條の解析（坊・市を1條とみなす）
# ---------------------------------------------------------------------------
SECTION_START_RE = re.compile(
    r"(?:次南|次東|次北|次西|□南|第[一二三四五六七八九十]+)曰([\u4e00-\u9fff]{1,3}(?:坊|市|功))"
)


def analyse_sections(lines: list[dict]) -> dict:
    body_lines = [ln for ln in lines if ln["kind"] in ("body", "body_close")]
    # 文字位置 -> 整形行番號 の對應表
    btext = ""
    line_of_pos: list[int] = []
    for ln in body_lines:
        btext += ln["text"]
        line_of_pos.extend([ln["line"]] * len(ln["text"]))
    matches = list(SECTION_START_RE.finditer(btext))
    sections = []
    for k, mm in enumerate(matches):
        start = mm.start()
        end = matches[k + 1].start() if k + 1 < len(matches) else len(btext)
        seg = btext[start:end]
        sections.append({
            "order": k + 1,
            "name_as_written": mm.group(1),
            "start_line": line_of_pos[start],
            "chars": len(seg),
            "han_chars": count_han(seg),
            "first_text": seg[:24],
            "last_text": seg[-16:],
        })
    prefix = btext[: matches[0].start()] if matches else btext
    body_chars = len(btext)
    return {
        "body_lines": len(body_lines),
        "body_chars": body_chars,
        "body_han_chars": count_han(btext),
        "prefix_before_first_section_chars": len(prefix),
        "prefix_before_first_section_han_chars": count_han(prefix),
        "prefix_before_first_section_text": prefix,
        "section_count": len(sections),
        # 「光德功」は「光德坊」の誤刻（D で確認）なので坊として數える
        "fang_count": sum(1 for s in sections if not s["name_as_written"].endswith("市")),
        "market_count": sum(1 for s in sections if s["name_as_written"].endswith("市")),
        "anomalous_names": [
            {"order": s["order"], "name_as_written": s["name_as_written"], "note": note}
            for s in sections if s["name_as_written"] in ("光德功", "陽坊坊")
            for note in ({"光德功": "D（佚存叢書本）は「光德坊」", "陽坊坊": "D（佚存叢書本）は「陽坊」"}[s["name_as_written"]],)
        ],
        "sections": sections,
    }


# ---------------------------------------------------------------------------
# 對校 B/C: ctext
# ---------------------------------------------------------------------------
def fetch_ctext(res: str, chapter: str, raw_name: str, offline: bool) -> str:
    path = OUT_DIR / raw_name
    if offline:
        return path.read_text(encoding="utf-8")
    text = http_get(CTEXT_URL.format(res=res, chapter=chapter))
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8", newline="\n")
    time.sleep(REQUEST_INTERVAL)
    return text


def parse_ctext_rows(html_text: str) -> tuple[list[tuple[str, str]], list[str]]:
    soup = BeautifulSoup(html_text, "html.parser")
    rows_out: list[tuple[str, str]] = []
    headings: list[str] = []
    for r in soup.select("tr.result"):
        h2 = r.find("h2")
        if h2:
            headings.append(h2.get_text(strip=True))
            continue
        tds = r.find_all("td")
        if len(tds) >= 2:
            for sp in tds[1].select("span.inlinecomment"):
                sp.decompose()
            page_txt = tds[0].get_text(" ", strip=True)
            page = page_txt.split()[0] if page_txt.split() else ""
            rows_out.append((page, tds[1].get_text("", strip=True)))
    return rows_out, headings


# ---------------------------------------------------------------------------
# 正規化・校注候補
# ---------------------------------------------------------------------------
KEEP_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff□]")

# 異體字・OCR で入れ替わりやすい字を共通形へ（意味を變えるものは入れない）
VARIANTS = str.maketrans({
    "爲": "為", "敎": "教", "眞": "真", "尙": "尚", "卽": "即", "內": "内", "戶": "户",
    "竝": "并", "並": "并", "說": "説", "脫": "脱", "銳": "鋭", "悅": "悦", "稅": "税",
    "黃": "黄", "錄": "録", "歲": "歳", "衆": "眾", "强": "強", "収": "收", "歴": "歷",
    "靑": "青", "淸": "清", "德": "徳", "惠": "恵", "每": "毎", "黑": "黒", "槪": "概",
    "旣": "既", "絕": "絶", "虛": "虚", "溫": "温", "別": "别", "沒": "没", "飲": "飮",
    "羣": "群", "毀": "毁", "蘊": "藴",
})


def norm_char(ch: str) -> str | None:
    t = ch.translate(VARIANTS)
    if not t:
        return None
    ch2 = t[0]
    if ch2 == "口":
        ch2 = "□"
    if KEEP_RE.match(ch2):
        return ch2
    return None


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    out_chars = []
    idx_map = []
    for i, ch in enumerate(text):
        c = norm_char(ch)
        if c is not None:
            out_chars.append(c)
            idx_map.append(i)
    return "".join(out_chars), idx_map


def build_collation(lines: list[dict], b_rows: list[tuple[str, str]]) -> dict:
    a_text = "".join(ln["text"] for ln in lines)
    b_text = "".join(t for _, t in b_rows)
    a_norm, a_idx = normalize_with_map(a_text)
    b_norm, _ = normalize_with_map(b_text)

    sm = difflib.SequenceMatcher(None, a_norm, b_norm, autojunk=False)
    opcodes = sm.get_opcodes()

    diffs = []
    dno = 0
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            continue
        dno += 1
        diffs.append({
            "no": dno,
            "type": tag,
            "a_pos": i1,
            "a_text": a_norm[i1:i2],
            "b_text": b_norm[j1:j2],
            "a_context": a_norm[max(0, i1 - 10): i1] + "【" + a_norm[i1:i2] + "】" + a_norm[i2: i2 + 10],
            "b_context": b_norm[max(0, j1 - 10): j1] + "【" + b_norm[j1:j2] + "】" + b_norm[j2: j2 + 10],
        })

    # A の □（缺字）ごとの情報
    lacunae = []
    for pos, ch in enumerate(a_norm):
        if ch != "□":
            continue
        raw_pos = a_idx[pos]
        line_no = None
        acc = 0
        for ln in lines:
            if acc <= raw_pos < acc + len(ln["text"]):
                line_no = ln["line"]
                break
            acc += len(ln["text"])
        entry = {
            "a_pos": pos,
            "line": line_no,
            "context": a_norm[max(0, pos - 10): pos] + "□" + a_norm[pos + 1: pos + 11],
            "b_align": None,
            "status": "unknown",
        }
        for tag, i1, i2, j1, j2 in opcodes:
            if i1 <= pos < i2:
                if tag == "equal":
                    bch = b_norm[j1 + (pos - i1)]
                    entry["b_align"] = bch
                    entry["status"] = "both_lacuna" if bch == "□" else "b_has_text"
                else:
                    entry["b_align"] = b_norm[j1:j2]
                    entry["status"] = "b_diff_block"
                break
        lacunae.append(entry)

    by_type = Counter(d["type"] for d in diffs)
    lac_stat = Counter(l["status"] for l in lacunae)
    return {
        "a_norm_chars": len(a_norm),
        "b_norm_chars": len(b_norm),
        # 正規化後（口→□）の缺字數。原文の實際の□は a_raw_box_count、口は a_raw_kou_count。
        "a_lacuna_count": a_norm.count("□"),
        "a_raw_box_count": a_text.count("□"),
        "a_raw_kou_count": a_text.count("口"),
        "b_lacuna_count": b_norm.count("□"),
        "diff_count": len(diffs),
        "diff_by_type": dict(by_type),
        "lacuna_status": dict(lac_stat),
        "diffs": diffs,
        "lacunae": lacunae,
    }


# ---------------------------------------------------------------------------
# 國立公文書館 佚存叢書本（D）の manifest
# ---------------------------------------------------------------------------
def fetch_d_manifest(offline: bool) -> dict:
    path = OUT_DIR / "對校_國立公文書館_佚存叢書_manifest.json"
    if offline and path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    text = http_get(D_MANIFEST)
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8", newline="\n")
    time.sleep(REQUEST_INTERVAL)
    return json.loads(text)


def summarize_d_manifest(m: dict) -> dict:
    canvases = m.get("sequences", [{}])[0].get("canvases", [])
    meta = {}
    for entry in m.get("metadata", []):
        meta[entry.get("label", "")] = entry.get("value")
    first_img = None
    if canvases:
        first_img = canvases[0].get("images", [{}])[0].get("resource", {}).get("@id")
    return {
        "label": m.get("label"),
        "metadata": meta,
        "canvas_count": len(canvases),
        "canvas_labels": [c.get("label") for c in canvases],
        "first_image_url": first_img,
    }


# ---------------------------------------------------------------------------
# Wikisource（不存在の確認・記録）
# ---------------------------------------------------------------------------
def probe_wikisource(retries: int = 3) -> dict:
    def api(params: dict) -> dict:
        params = {**params, "format": "json", "formatversion": "2"}
        url = WIKISOURCE_API + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": "liangjing-xinji-translation/0.1 (local research; contact via github akiasahi2008-hue/liangjing-xinji)"})
        last = None
        for attempt in range(retries):
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except Exception as exc:
                last = exc
                time.sleep(8 * (attempt + 1))
        raise RuntimeError(f"Wikisource API 失敗: {last}")

    d = api({
        "action": "query", "titles": "|".join(WIKISOURCE_TITLES), "prop": "info|revisions",
        "rvslots": "main", "rvprop": "ids|timestamp", "redirects": "1",
    })
    pages = {p["title"]: p for p in d["query"]["pages"]}
    queries = []
    for t in WIKISOURCE_TITLES:
        p = pages.get(t, {})
        queries.append({"title": t, "missing": bool(p.get("missing", True)), "pageid": p.get("pageid")})
    s = api({"action": "query", "list": "search", "srsearch": 'insource:"兩京新記"', "srlimit": "1", "srnamespace": "0"})
    total = s.get("query", {}).get("searchinfo", {}).get("totalhits")
    return {
        "status": "missing" if all(q["missing"] for q in queries) else "present",
        "queries": queries,
        "insource_phrase_total_hits": total,
        "note": "zh.wikisource.org に「兩京新記」の獨立ページなし。insource のヒットはすべて他書からの引用（2026-12-29 確認、logevents 0件）。",
    }


# ---------------------------------------------------------------------------
# 校注候補（D 畫像の目視確認にもとづく主要異同。原文は書き換えない）
# ---------------------------------------------------------------------------
CURATED_NOTES = [
    {
        "id": "kanji-volume-number",
        "topic": "巻次表示",
        "a": "兩京新記卷第一（底本A。ctext B も同）",
        "d": "兩京新記卷第三（佚存叢書原本、D コマ2 巻首。コマ22 巻末題も「兩京新記卷第三」）",
        "note": "底本A（正覺樓叢書本）の巻首表示は「卷第一」だが、内容は現存の巻第三残巻。巻次は D（佚存叢書本）の「卷第三」が本来の表示。原文は書き換えず校注候補とする。",
    },
    {
        "id": "menbun-karan",
        "topic": "京城之壯觀…面文賀蘭敏之",
        "a": "寺内有碑，面丈，集蘭敏之寫金剛經陰文（底本A）",
        "b_d": "寺内(內)有碑面文賀蘭敏之寫金剛經陰文（B／D コマ2）",
        "note": "D コマ2 の畫像で「面文賀蘭敏之」を確認。A の「面丈」「集蘭」は「面文」「賀蘭」の誤刻または翻刻時の字形誤りと見られる（B も「面文賀蘭」）。原文は書き換えず校注候補とする。",
    },
    {
        "id": "koutoku-bo",
        "topic": "光德坊",
        "a": "次南曰光德功。（底本A。ctext B も「光德功」）",
        "d": "次南曰光德坊（D コマ6 左頁）",
        "note": "D 畫像で「光德坊」を確認。A の「功」は「坊」の誤刻と見られる。原文は書き換えず校注候補とする。",
    },
    {
        "id": "yobo-bo",
        "topic": "陽坊",
        "a": "次南曰陽坊坊西南卽京城之西南隅也。（底本A）",
        "d": "次南曰陽坊　坊西南即京城之西南隅也（D コマ20 左頁、改行あり）",
        "note": "D では「陽坊」の次に「坊西南…」と続き、「坊」の重複はない。A の「陽坊坊」は重文と見られる。なお坊名は底本系では「陽坊」とあり、「永陽坊」の「永」を欠く可能性があるが、推定補読は行わない。",
    },
    {
        "id": "hangai-higashi",
        "topic": "半己東",
        "a": "半己東大莊嚴寺（底本A。D コマ20 も「半己東」）",
        "b": "半已東大莊嚴寺（ctext B OCR）",
        "note": "A と D は「己」で一致。B の「已」は OCR 誤認と見られる。",
    },
    {
        "id": "end-postface-split",
        "topic": "巻末の結語と跋の行分け",
        "a": "（底本Aの最終段落は）右皇城西第三街之十三坊。題兩京新記後唐韋述撰。兩京新記五卷…（1段落）",
        "d": "「右皇城西第三街之十三坊」と「題兩京新記後」は別行・別紙（D コマ22 左頁末尾〜コマ23 右頁冒頭）",
        "note": "整形原文では最終段落を3行（結語／跋見出し／跋本文）に分割した。文字の增減はなく、連結すると底本の段落と一致する。",
    },
    {
        "id": "kanju-note",
        "topic": "卷首殘闕の割り注",
        "a": "底本Aの表示テキストには「卷首殘闕」の注記なし（識典古籍APIの paragraph には lineType=2「卷首殘闕。」あり）",
        "d": "D コマ2 に「卷首殘闕」の小字注記あり",
        "note": "D の割り注は「卷首殘闕」として確認できる。A の表示テキストには含まれないため、整形原文には注記を補わない（校注候補として記録）。",
    },
    {
        "id": "lacuna-count-suicho",
        "topic": "隋初□□□三年の缺字數",
        "a": "隋初□□□三年為獻后立為禪定寺（底本A、□3字）",
        "b": "隋初□氾□一年為獻后立為禪定寺（ctext B OCR、□2字＋氾＋一）",
        "d": "D コマ20 左頁は「隋初□□三年」程度に見える（□2字、要精査）",
        "note": "缺字數が底本間で一致しない。A の□3字を保持し、D 畫像の再確認を要する。",
    },
    {
        "id": "order-disorder",
        "topic": "底本の錯簡（並べ替えは行わない）",
        "a": "卷首（輔興坊〜大安坊）→「右皇城西之十三坊，朱雀街西之第四街，卽皇城第三街。」→「街西從北第一曰安定坊」以下、第四街が再出",
        "d": "佚存叢書本系も同順（D コマ2 以下）",
        "note": "尊經閣藏金澤文庫本の錯簡を佚存叢書本がそのまま刻したものとされる。所有者判斷により並べ替え・補完は行わず、現存の順序のまま收録する。",
    },
]


# ---------------------------------------------------------------------------
# 出力
# ---------------------------------------------------------------------------
def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def build_markdown_reports(meta: dict, coll: dict | None, sections: dict, lines: list[dict]) -> None:
    # 條一覧
    rows = []
    for s in sections["sections"]:
        name = s["name_as_written"]
        note = ""
        if name == "光德功":
            note = "原文ママ（D は「光德坊」）"
        elif name == "陽坊坊":
            note = "原文ママ（D は「陽坊」）"
        elif name == "西市":
            note = "市（坊にあらず）"
        rows.append(f"| {s['order']} | {name} | {s['start_line']} | {s['chars']} | {s['han_chars']} | {note} |")
    sec_md = [
        "# 兩京新記 巻第三残巻 條一覧（T0-2）",
        "",
        "- 底本: 識典古籍「兩京新記」（正覺樓叢書本の翻刻、光緒七年=1881年重刊）",
        "- 條の單位: 「次南曰X坊」「次東曰X坊」「第一曰X坊」「次南曰西市」等の項目。坊・市を1條と數える。",
        "- 底本の錯簡（輔興坊〜大安坊が第四街の頭に置かれ、その後「第一曰安定坊」から第四街が再出）をそのまま反映した順序。並べ替えは行っていない。",
        f"- 條數: **{sections['section_count']}條**（坊 {sections['fang_count']}・市 {sections['market_count']}）",
        f"- 本文（卷頭4行・跋2行を除く、結語「右皇城西第三街之十三坊。」を含む）: {sections['body_lines']}行 / {sections['body_chars']}字（漢字 {sections['body_han_chars']}字）",
        f"- 先頭の標識より前（前坊の末尾52字「京城之壯觀…爲時所重。」）はどちらの條にも含めない: {sections['prefix_before_first_section_chars']}字（漢字 {sections['prefix_before_first_section_han_chars']}字）",
        f"- 各條字數の合計: {sum(s['chars'] for s in sections['sections'])}字（= 本文 {sections['body_chars']}字 − 先頭 {sections['prefix_before_first_section_chars']}字）",
        "",
        "| # | 條名（原文表記） | 開始行 | 字數 | 漢字數 | 備考 |",
        "|---:|---|---:|---:|---:|---|",
        *rows,
        "",
        "## 卷頭・跋（條に含めない）",
        "",
        "| 行 | 種別 | 文字列（先頭） | 字數 |",
        "|---:|---|---|---:|",
    ]
    kind_ja = {
        "title": "書名", "edition": "刊記", "volume_heading": "巻見出し", "author": "撰者",
        "body": "本文", "body_close": "結語", "postface_heading": "跋見出し", "postface": "跋",
    }
    for ln in lines:
        if ln["kind"] in ("title", "edition", "volume_heading", "author", "body_close", "postface_heading", "postface"):
            sec_md.append(f"| {ln['line']} | {kind_ja[ln['kind']]} | {ln['text'][:30]} | {len(ln['text'])} |")
    write_text(OUT_DIR / "條一覧.md", "\n".join(sec_md) + "\n")

    if coll is None:
        return
    # 校注候補 Markdown
    md = [
        "# 校注候補（底本A 識典古籍＝正覺樓叢書本 と 對校B ctext正覺樓叢書本OCR・D 佚存叢書本畫像）",
        "",
        "- 底本Aの原文は一切書き換えない。以下は異同・缺字の記録（校注候補）である。",
        f"- 正規化後の字數: A {coll['a_norm_chars']}字 / B {coll['b_norm_chars']}字",
        f"- 缺字（□、正規化で口→□）: A {coll['a_lacuna_count']}箇所 / B {coll['b_lacuna_count']}箇所",
        f"- Aの原文の□は {coll['a_raw_box_count']}字、これとは別に「口」が {coll['a_raw_kou_count']}字（うち數箇所は缺字の意と見られる。原文の字のまま）",
        f"- 正規化後のA□{coll['a_lacuna_count']}字のうち B も□: {coll['lacuna_status'].get('both_lacuna', 0)}件 / B に文字あり: {coll['lacuna_status'].get('b_has_text', 0)}件 / 差分ブロック: {coll['lacuna_status'].get('b_diff_block', 0)}件",
        f"- 自動異同（正規化後、BのOCR誤読を多く含む雜音）: {coll['diff_count']}件（置換 {coll['diff_by_type'].get('replace', 0)} / 削除 {coll['diff_by_type'].get('delete', 0)} / 挿入 {coll['diff_by_type'].get('insert', 0)}）",
        "- 全異同一覧（機械可讀）: `原文/校注候補_ctext正覺樓叢書本.json`",
        "",
        "## 1. 主要な異同（D 佚存叢書本の畫像確認および B との照合にもとづく）",
        "",
        "| # | 項目 | 底本A（そのまま） | 對校（B/D） | 備考 |",
        "|---:|---|---|---|---|",
    ]
    for i, n in enumerate(CURATED_NOTES, 1):
        other = n.get("b_d") or n.get("d") or n.get("b") or ""
        md.append(f"| {i} | {n['topic']} | {n['a']} | {other} | {n['note']} |")
    md += [
        "",
        "## 2. A の缺字（□）一覧",
        "",
        "A の□は B の□とほぼ1対1で対応する（82/83）。B が文字を補える箇所はない。",
        "",
        "| # | 整形行 | 文脈 | B對應 |",
        "|---:|---:|---|---|",
    ]
    for i, l in enumerate(coll["lacunae"], 1):
        md.append(f"| {i} | {l['line']} | {l['context']} | {l['b_align']} ({l['status']}) |")
    md += [
        "",
        "## 3. 對校資料の狀態",
        "",
        "- **B: ctext「兩京新記」正覺樓叢書本 OCR** — テキスト取得可（151行、見出し11件）。ただしOCR未校正で、A との自動異同は上記のとおり多数の誤読を含む。缺字□の位置はAとほぼ一致。",
        "- **C: ctext「兩京新記」粵雅堂叢書本 OCR** — tr.result 124行（本文行119・見出し5）取得可だが、OCRが崩壊しており（例:「尸勺教一一蝟護享弓一且一歡髯」）、本文對校には使用できない。影印（https://ctext.org/library.pl?if=gb&res=80480）のみ参照可能。",
        "- **D: 國立公文書館デジタルアーカイブ 內閣文庫『佚存叢書』兩京新記** — IIIF manifest 24コマ（寛政11年活字刊本）。畫像のみでテキストなし。主要異同の確認のため、コマ2（卷首）、5、6（光德坊）、20（淳和坊・陽坊）、21、22（卷末）、23–24（跋）を目視確認した。全コマの文字起こしは行っていない。",
        "",
    ]
    write_text(OUT_DIR / "校注候補.md", "\n".join(md) + "\n")


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="取得済みHTMLから再生成（ネットワークを使わない）")
    args = parser.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generated_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    # --- A: 底本 ---------------------------------------------------------
    a_html = fetch_base_html(args.offline)
    a_items = parse_base_article(a_html)
    lines = build_formatted(a_items)
    formatted_text = "\n".join(ln["text"] for ln in lines) + "\n"
    raw_paragraphs_text = "\n".join(t for _, t in a_items) + "\n"
    write_text(OUT_DIR / "兩京新記.txt", formatted_text)
    write_text(OUT_DIR / "兩京新記_底本段落.txt", raw_paragraphs_text)

    # 再結合の檢證: 整形行を連結すると底本生段落の連結と一致
    if "".join(ln["text"] for ln in lines) != "".join(t for _, t in a_items):
        raise RuntimeError("整形原文の再結合が底本の段落と一致しません")
    if len(a_items) != 43:
        print(f"注意: 底本の段落數が想定43と異なります: {len(a_items)}")

    sections = analyse_sections(lines)

    # --- B / C: 對校 ----------------------------------------------------
    b_html = fetch_ctext(B_RES, B_CHAPTER, "對校_ctext正覺樓叢書本.html", args.offline)
    b_rows, b_headings = parse_ctext_rows(b_html)
    b_lines_txt = "\n".join(f"[p{p}] {t}" for p, t in b_rows) + "\n"
    write_text(OUT_DIR / "對校_ctext正覺樓叢書本.txt", b_lines_txt)

    c_html = fetch_ctext(C_RES, C_CHAPTER, "對校_ctext粵雅堂叢書本.html", args.offline)
    c_rows, c_headings = parse_ctext_rows(c_html)
    c_sample = "".join(t for _, t in c_rows)[:60]

    coll = build_collation(lines, b_rows)
    write_text(
        OUT_DIR / "校注候補_ctext正覺樓叢書本.json",
        json.dumps({
            "base": "識典古籍「兩京新記」（正覺樓叢書本）",
            "collation": "ctext「兩京新記」正覺樓叢書本 OCR (res=260210, chapter=111192)",
            "normalization": "異體字を共通形へ、口→□、句読点・空白を除去（漢字と□のみ殘す）",
            "summary": {k: coll[k] for k in [
                "a_norm_chars", "b_norm_chars", "a_lacuna_count", "a_raw_box_count", "a_raw_kou_count",
                "b_lacuna_count", "diff_count", "diff_by_type", "lacuna_status",
            ]},
            "diffs": coll["diffs"],
            "lacunae": coll["lacunae"],
        }, ensure_ascii=False, indent=2) + "\n",
    )

    # --- D: manifest -----------------------------------------------------
    d_manifest = fetch_d_manifest(args.offline)
    d_info = summarize_d_manifest(d_manifest)

    # --- Wikisource（missing の記録） ------------------------------------
    if args.offline:
        ws = {
            "status": "missing",
            "queries": [{"title": t, "missing": True, "pageid": None} for t in WIKISOURCE_TITLES],
            "insource_phrase_total_hits": 76,
            "note": "zh.wikisource.org に「兩京新記」の獨立ページなし（2026-12-29 確認、--offline のため再問合せなし）。",
        }
    else:
        try:
            ws = probe_wikisource()
        except Exception as exc:
            ws = {"status": "probe_failed", "error": str(exc)}

    # --- stats -----------------------------------------------------------
    kinds = Counter(ln["kind"] for ln in lines)
    front = [ln for ln in lines if ln["kind"] in ("title", "edition", "volume_heading", "author")]
    postface_lines = [ln for ln in lines if ln["kind"] in ("postface_heading", "postface")]
    total_chars = sum(len(ln["text"]) for ln in lines)
    total_han = sum(count_han(ln["text"]) for ln in lines)
    body_han = sections["body_han_chars"]

    stats = {
        "line_count_total": len(lines),
        "heading_count": kinds["volume_heading"] + kinds["postface_heading"],
        "paragraph_count_body": sections["body_lines"],
        "front_matter_lines": len(front),
        "front_matter_chars": sum(len(ln["text"]) for ln in front),
        "postface_lines": len(postface_lines),
        "postface_chars": sum(len(ln["text"]) for ln in postface_lines),
        "body_chars": sections["body_chars"],
        "body_han_chars": body_han,
        "body_other_chars": sections["body_chars"] - body_han,
        "file_chars_without_newlines": total_chars,
        "file_han_chars": total_han,
        "section_count": sections["section_count"],
        "fang_count": sections["fang_count"],
        "market_count": sections["market_count"],
        "prefix_before_first_section_chars": sections["prefix_before_first_section_chars"],
        "prefix_before_first_section_han_chars": sections["prefix_before_first_section_han_chars"],
        "lacuna_count_a": coll["a_lacuna_count"],
        "lacuna_count_a_box_raw": coll["a_raw_box_count"],
        "lacuna_count_a_kou_raw": coll["a_raw_kou_count"],
        "lacuna_note": "lacuna_count_a は正規化（口→□）後の缺字數。原文の實際の□は lacuna_count_a_box_raw、口は lacuna_count_a_kou_raw。",
        "lines": [{"line": ln["line"], "kind": ln["kind"], "chars": len(ln["text"]), "han_chars": count_han(ln["text"])} for ln in lines],
    }

    meta = {
        "status": "ok",
        "generated_at_utc": generated_at,
        "base_source": {
            "id": "shidianguji-CADAL01026806",
            "name": "識典古籍「兩京新記」（正覺樓叢書本の翻刻）",
            "url": A_URL,
            "book_id": A_BOOK_ID,
            "chapter_id": A_CHAPTER_ID,
            "fetch_method": "Googlebot UA で SSR HTML を取得し、<article class=\"chapter-reader\"> 内の p / h2 を抽出",
            "raw_html": f"原文/{A_RAW_HTML}",
            "license_note": "識典古籍に明示的なCC等のライセンス表示は確認できず、利用條件はサイト規約に従う（出典明記）。底本（正覺樓叢書本、1881年重刊）自体はパブリックドメイン。",
        },
        "edition": "正覺樓叢書本（光緒七年仲冬重刊、1881年）。巻首表示「兩京新記卷第一」、卷末「題兩京新記後」は天瀑（林述齋）跋（己未秋八月＝寛政11年）。",
        "provenance": "唐・韋述『兩京新記』巻第三残巻。尊經閣藏金澤文庫本（鎌倉期写本、國寶、前田育徳會藏）を林述齋が寛政11年（1799）『佚存叢書』に活字翻刻し、その系統の正覺樓叢書本（1881年重刊）を識典古籍が翻刻したもの。",
        "scope": "現存の巻第三残巻のみ（本文・卷末結語・天瀑跋「題兩京新記後」を含む）。他書引用の佚文は含めない（將來の擴張）。",
        "base_edition": "底本: 識典古籍「兩京新記」（正覺樓叢書本1881年重刊の翻刻）。Wikisource版は不存在のため未使用。",
        "license": "底本（正覺樓叢書本）はパブリックドメイン。本文テキストは識典古籍の翻刻で、同サイトに明示的なライセンス表示なし（利用條件はサイト規約に従い出典明記）。",
        "format_note": (
            "原文/兩京新記.txt は底本SSR HTMLの p/h2 を 1行＝1見出し/1段落 に整形。"
            "卷頭の「兩亰新記」「光緒七年仲冬重栞」「兩京新記卷第一」「唐韋述撰」も原文どおり保持。"
            "最終段落（右皇城西第三街之十三坊。題兩京新記後唐韋述撰。…）のみ3行に分割（文字の增減なし、再結合で一致）。"
            "原文の文字・異體字・缺字□は一切書き換えていない。割り注「卷首殘闕」は底本Aの表示テキストになく、補っていない。"
        ),
        "wikisource": ws,
        "collation_sources": [
            {
                "id": "ctext-B", "role": "對校", "edition": "正覺樓叢書本（OCR）",
                "url": CTEXT_URL.format(res=B_RES, chapter=B_CHAPTER),
                "raw_html": "原文/對校_ctext正覺樓叢書本.html",
                "text": "原文/對校_ctext正覺樓叢書本.txt",
                "rows": len(b_rows), "ctext_headings": len(b_headings),
                "note": "OCR未校正。缺字□の位置はAとほぼ一致（82/83）。自動異同はノイズ居多。",
            },
            {
                "id": "ctext-C", "role": "參考（本文對校に使用せず）", "edition": "粵雅堂叢書本（OCR）",
                "url": CTEXT_URL.format(res=C_RES, chapter=C_CHAPTER),
                "raw_html": "原文/對校_ctext粵雅堂叢書本.html",
                "rows": len(c_rows),
                "note": "OCRが崩壊しており本文對校に使用できない（例: " + c_sample + "）。影印のみ參照可能。",
            },
            {
                "id": "NA-D", "role": "對校（畫像・主要箇所の目視確認）", "edition": "佚存叢書本（寛政11年活字刊本、內閣文庫藏）",
                "item_url": D_ITEM, "viewer_url": D_VIEWER, "manifest_url": D_MANIFEST,
                "manifest_file": "原文/對校_國立公文書館_佚存叢書_manifest.json",
                "canvas_count": d_info["canvas_count"],
                "note": "畫像のみ・テキストなし。メタデータはCC0。主要異同の確認のためコマ2,5,6,20,21,22,23,24を目視確認。全コマの文字起こしは行っていない。",
            },
        ],
        "curated_collation_notes": CURATED_NOTES,
        "stats": stats,
    }
    write_text(OUT_DIR / "source_meta.json", json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    build_markdown_reports(meta, coll, sections, lines)

    print("底本A 段落:", len(a_items), "/ 整形行:", len(lines))
    print("整形原文: 行", len(lines), "字", total_chars, "（本文", sections["body_chars"], "字 / 漢字", body_han, "）")
    print("條數:", sections["section_count"], "（坊", sections["fang_count"], "・市", sections["market_count"], "）")
    print("缺字□:", coll["a_lacuna_count"], "（Bも□:", coll["lacuna_status"].get("both_lacuna", 0), "）")
    print("自動異同:", coll["diff_count"], dict(coll["diff_by_type"]))
    print("D canvases:", d_info["canvas_count"], "/ B rows:", len(b_rows), "/ C rows:", len(c_rows))
    print("Wikisource:", ws.get("status"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
