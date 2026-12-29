# -*- coding: utf-8 -*-
"""
T2-1 / T2-2 / T2-3: 和訳/index.html（兩京新記 和訳・解説ページ）を生成する。

北里志・寺塔記ページと同形式（左ウィンドウ和訳・行クリックで原文と訳注、右ウィンドウ解説カード、
目次、文字サイズ調整、表示モード切替、ポータルへのパンくず）。単一HTML（CSS・JS内蔵）。

入力:
  原文/行対応表.json, 和訳/兩京新記_和訳.json, 和訳/詩注記.json,
  解説/人物地名用語一覧.json, 解説/解説カード.json, 解説/GIS対応表.json,
  assets/page.css, assets/custom.css
出力:
  和訳/index.html
使い方: python scripts/build_page.py
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "和訳" / "index.html"

SITE_BASE = "https://aki-asahi.com/hobby/史書/両京新記/"
CANONICAL = SITE_BASE + "index.html"
OGP_IMAGE = SITE_BASE + "assets/ogp.png"
PORTAL = "../史書.html"
GIS = "../長安志/map/index.html"

LINE_COUNT = 377
ARTICLE_COUNT = 50


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def paren_groups(text: str) -> list[dict]:
    stack: list[int] = []
    groups: list[dict] = []
    top = 0
    opener_to_top: dict[int, int] = {}
    for i, ch in enumerate(text):
        if ch == "（":
            if not stack:
                opener_to_top[i] = top
                top += 1
            stack.append(i)
        elif ch == "）":
            if stack:
                s = stack.pop()
                depth = len(stack) + 1
                groups.append({"start": s, "end": i, "depth": depth,
                               "top_idx": opener_to_top[s] if depth == 1 else None})
    groups.sort(key=lambda g: (g["start"], g["end"]))
    return groups


def wrap_original_notes(text: str) -> str:
    """原文表示用：トップレベルの割り注（括弧）を span.orig-note で囲む。底本Aは割り注なし（0件）。"""
    groups = paren_groups(text)
    opens: dict[int, int] = {}
    closes: dict[int, int] = {}
    for g in groups:
        opens[g["start"]] = opens.get(g["start"], 0) + 1
        closes[g["end"]] = closes.get(g["end"], 0) + 1
    out: list[str] = []
    for i, ch in enumerate(text):
        for _ in range(opens.get(i, 0)):
            out.append('<span class="orig-note" title="原文の割り注">')
        out.append(html.escape(ch, quote=False))
        for _ in range(closes.get(i, 0)):
            out.append("</span>")
    return "".join(out)


COL_HINTS = ("校注候補", "原文", "欠字", "D（", "B（", "要確認", "未確認", "と見られる", "可能性")


def wrap_translation_parens(row: dict) -> str:
    """訳文表示用：校注・原文言及・欠字・推定の括弧は span.col-note、それ以外（読み・年号・説明）は span.tr-gloss。"""
    text = row["translation"]
    groups = paren_groups(text)
    if not groups:
        return html.escape(text, quote=False)
    opens: dict[int, list[tuple[int, str, str]]] = {}
    closes: dict[int, list[tuple[int, str]]] = {}
    for g in groups:
        inner = text[g["start"]:g["end"] + 1]
        if any(k in inner for k in COL_HINTS):
            cls, title = "col-note", "校注・訳注（原文・校注候補・推定）"
        else:
            cls, title = "tr-gloss", "訳者による補足（読み・年号・説明）"
        opens.setdefault(g["start"], []).append((g["depth"], cls, title))
        closes.setdefault(g["end"], []).append((g["depth"], cls))
    out: list[str] = []
    for i, ch in enumerate(text):
        for _depth, cls, title in sorted(opens.get(i, []), key=lambda x: x[0]):
            out.append(f'<span class="{cls}" title="{title}">')
        out.append(html.escape(ch, quote=False))
        for _depth, _cls in sorted(closes.get(i, []), key=lambda x: -x[0]):
            out.append("</span>")
    return "".join(out)


def paren_stats(rows: list[dict]) -> dict:
    orig_note = gloss = col = 0
    for row in rows:
        orig_note += len(paren_groups(row["original"]))
        for g in paren_groups(row["translation"]):
            inner = row["translation"][g["start"]:g["end"] + 1]
            if any(k in inner for k in COL_HINTS):
                col += 1
            else:
                gloss += 1
    return {"orig_note_spans": orig_note, "trans_gloss_spans": gloss, "col_note_spans": col}


def line_to_idx(line_id: str) -> int:
    return int(line_id[1:]) - 1


def compress_refs(refs: list[str]) -> list[tuple[str, str]]:
    nums = sorted({int(x[1:]) for x in refs})
    runs: list[tuple[int, int]] = []
    for n in nums:
        if runs and n == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], n)
        else:
            runs.append((n, n))
    out = []
    for a, b in runs:
        first = f"L{a:03d}"
        out.append((first, first if a == b else f"L{a:03d}–L{b:03d}"))
    return out


def count_span_attrs(text: str, cls: str) -> int:
    return len(re.findall(rf'<span class="{cls}"', text))


def load_data() -> dict:
    d = {}
    d["split"] = json.loads((ROOT / "原文" / "行対応表.json").read_text(encoding="utf-8"))
    d["tr"] = json.loads((ROOT / "和訳" / "兩京新記_和訳.json").read_text(encoding="utf-8"))
    d["poems"] = json.loads((ROOT / "和訳" / "詩注記.json").read_text(encoding="utf-8"))
    d["entities"] = json.loads((ROOT / "解説" / "人物地名用語一覧.json").read_text(encoding="utf-8"))
    d["cards"] = json.loads((ROOT / "解説" / "解説カード.json").read_text(encoding="utf-8"))
    d["gis"] = json.loads((ROOT / "解説" / "GIS対応表.json").read_text(encoding="utf-8"))
    d["page_css"] = (ROOT / "assets" / "page.css").read_text(encoding="utf-8")
    d["custom_css"] = (ROOT / "assets" / "custom.css").read_text(encoding="utf-8")
    return d


# ---------------------------------------------------------------------------
# 本文（左ペイン）
# ---------------------------------------------------------------------------
def build_toc(rows: list[dict]) -> str:
    sections: list[dict] = []
    seen = set()
    for i, row in enumerate(rows):
        sid = row["section_id"]
        if sid not in seen:
            seen.add(sid)
            sections.append({"idx": i, "line_id": row["line_id"], "sid": sid,
                             "label": row["section"], "heading": row["original"], "start": i})
    for k, s in enumerate(sections):
        nxt = sections[k + 1]["start"] if k + 1 < len(sections) else len(rows)
        s["end"] = nxt
        s["lines"] = nxt - s["start"]
    parts = [
        '<details class="toc-details" id="toc" open>',
        f"<summary>目次（巻頭・条{ARTICLE_COUNT}件・跋・全{len(rows)}行）</summary>",
        '<div class="toc-inner">',
        '<ol class="toc-chapters">',
    ]
    for s in sections:
        parts.append("<li>")
        parts.append('<div class="toc-chapter-row">')
        parts.append(f'<a class="toc-chapter-link" href="#row-{s["idx"]}" data-jump-line="{s["line_id"]}">{esc(s["label"])}</a>')
        parts.append(f'<span class="toc-count">{s["lines"]}行（{s["line_id"]}–{rows[s["end"] - 1]["line_id"]}）</span>')
        if s["sid"].startswith("T"):
            parts.append(f'<span class="toc-count">｜{esc(s["heading"])}</span>')
        parts.append("</div>")
        parts.append("</li>")
    parts.append("</ol>")
    parts.append("</div>")
    parts.append("</details>")
    return "\n".join(parts)


def section_to_gis(gis_doc: dict) -> tuple[dict[str, dict], dict[str, list[dict]]]:
    """節名 -> 坊GIS行、節名 -> 对应寺観/邸宅のGIS行リスト。"""
    fang_by_section: dict[str, dict] = {}
    inst_by_section: dict[str, list[dict]] = {}
    for g in gis_doc["rows"]:
        if g["category"] == "坊" and g["sections"]:
            fang_by_section[g["sections"][0]] = g
        elif g["category"] in ("寺観", "邸宅・官署") and g.get("status") == "matched":
            for sec in g["sections"]:
                inst_by_section.setdefault(sec, []).append(g)
    return fang_by_section, inst_by_section


def build_rows_html(rows: list[dict], poems: list[dict], gis_doc: dict) -> str:
    poem_by_line: dict[str, dict] = {}
    poem_first, poem_last = {}, {}
    for p in poems:
        for lid in p["line_ids"]:
            poem_by_line[lid] = p
        poem_first[p["line_ids"][0]] = p
        poem_last[p["line_ids"][-1]] = p
    lead_by_line = {p["lead_line_id"]: p for p in poems}
    fang_by_section, inst_by_section = section_to_gis(gis_doc)

    out: list[str] = []
    for i, row in enumerate(rows):
        kind = row["kind"]
        sid = row["section_id"]
        lid = row["line_id"]
        classes = ["t-row"]
        if kind == "heading":
            classes.append("is-heading")
            if sid == "S00":
                classes.append("is-front")
                if row["original"] == "兩京新記卷第一":
                    classes.append("is-volume-title")
            elif sid == "S02":
                classes.append("is-postface-title")
            else:
                classes.append("is-subheading")
        elif kind == "poem":
            classes += ["is-poem"]
        else:
            classes.append("is-prose")
            if lid == "L363":
                classes.append("is-closing")
        attrs = [
            f'id="row-{i}"',
            f'class="{" ".join(classes)}"',
            f'data-row-idx="{i}"',
            f'data-line-id="{lid}"',
            f'data-kind="{kind}"',
            f'data-section="{esc(row["section"])}"',
            f'data-section-id="{sid}"',
        ]
        if lid in poem_by_line:
            attrs.append(f'data-poem-no="{poem_by_line[lid]["poem_no"]}"')
            if lid == poem_last[poem_by_line[lid]["line_ids"][-1]]["line_ids"][-1] and lid in poem_last:
                attrs.append('data-poem-last="1"')

        trans_html = wrap_translation_parens(row)
        orig_html = wrap_original_notes(row["original"])

        # 訳注・校注（note）は原文表示欄に併記し、訳文・原文と区別する
        note_html = ""
        if row.get("note"):
            note_html = (
                '<div class="collation-line"><span class="note-badge collation-badge">訳注・校注</span>'
                + esc(row["note"]) + "</div>"
            )

        # 詩の導入行に詩注記への導線
        poem_html = ""
        if lid in lead_by_line:
            p = lead_by_line[lid]
            poem_html = (
                f'<div class="orig-meta"><span class="poem-lead-badge">詩（{esc(p["form"])}・第{p["poem_no"]}首）'
                f'— <a href="#poem-notes" data-jump-poem="{p["poem_no"]}">詩注記を見る</a></span></div>'
            )
        # 詩行の先頭に小さな詩ラベル
        if kind == "poem" and lid in poem_first:
            p = poem_first[lid]
            poem_html = (
                f'<div class="orig-meta"><span class="poem-lead-badge">詩・第{p["poem_no"]}首（{esc(p["form"])}）'
                f'／<a href="#poem-notes">詩注記</a></span></div>'
            )

        # 条見出しにGIS導線（対応坊＋対応施設）
        gis_html = ""
        if kind == "heading" and sid.startswith("T"):
            fg = fang_by_section.get(row["section"])
            matched = inst_by_section.get(row["section"], [])
            if fg and fg.get("fang_id"):
                inst_txt = ""
                if matched:
                    inst_txt = "／対応施設: " + "・".join(f'{m["place_name"]}（{m["place_id"]}）' for m in matched[:4])
                    if len(matched) > 4:
                        inst_txt += f" ほか{len(matched) - 4}件"
                gis_html = (
                    f'<div class="orig-meta"><a class="gis-link-btn" href="{GIS}" target="_blank" rel="noopener" '
                    f'title="{esc(row["section"])} → GIS {esc(fg["fang_id"])} {esc(fg["fang_name"] or "")}{esc(inst_txt)}">'
                    f'唐長安ミクロGISで {esc(fg["fang_name"] or row["section"])} を見る ↗</a>'
                    f'<span class="gis-note">GIS {esc(fg["fang_id"])}{esc(inst_txt)}</span></div>'
                )
            elif fg:
                gis_html = (
                    f'<div class="orig-meta"><a class="gis-link-btn" href="{GIS}" target="_blank" rel="noopener" '
                    f'title="{esc(row["section"])} → GIS（{esc(fg.get("note", ""))}）">'
                    f'唐長安ミクロGISへ ↗</a><span class="gis-note">{esc(fg.get("note", ""))}</span></div>'
                )

        out.append(
            f'<div {" ".join(attrs)}>'
            + gis_html + poem_html
            + f'<p class="translation-line" tabindex="0">{trans_html}</p>'
            + '<div class="original-inline"><span class="orig-label">原文</span>'
            + f'<span class="orig-text">{orig_html}</span>'
            + note_html
            + "</div>"
            + "</div>"
        )
    return "\n".join(out)


def build_select_options(rows: list[dict]) -> str:
    opts = ['<option value="">巻頭・条・跋へ移動…</option>']
    seen = set()
    for i, r in enumerate(rows):
        sid = r["section_id"]
        if sid in seen:
            continue
        seen.add(sid)
        opts.append(f'<option value="{i}">{r["line_id"]}　{esc(r["section"])}</option>')
    return "\n".join(opts)


# ---------------------------------------------------------------------------
# 解説（右ペイン）
# ---------------------------------------------------------------------------
def render_entity_grid(items: list[dict]) -> str:
    parts = ['<div class="entity-grid">']
    for it in items:
        name = esc(it["name"])
        reading = f'<span class="entity-reading">{esc(it["reading"])}</span>' if it.get("reading") else ""
        secs = "／".join(it.get("sections", []))
        desc = esc(it["description"])
        if it.get("note"):
            desc += f'<br><span class="ev-note-inline">〔注〕{esc(it["note"])}</span>'
        g = it.get("gis", {})
        if g.get("status") == "matched":
            desc += f'<br><span class="gis-inline">〔GIS: {esc(g.get("place_id") or g.get("fang_id") or "")} {esc(g.get("place_name") or g.get("fang_name") or "")}（確度 {esc(str(g.get("gis_confidence") or ""))}）〕</span>'
        refs = compress_refs(it["refs"])
        ref_btns = "".join(
            f'<button type="button" class="line-ref" data-jump-line="{first}" title="{esc(label)} の行へ">{esc(label)}</button>'
            for first, label in refs
        )
        parts.append(
            f'<article class="entity-card" data-entity-cat="{esc(it["category"])}" data-entity-name="{esc(it["name"])}">'
            f'<div class="entity-head"><span class="entity-name">{name}{reading}</span></div>'
            f'<div class="entity-meta">{esc(secs)}</div>'
            f'<p class="entity-desc">{desc}</p>'
            f'<div class="entity-refs"><span>参照</span>{ref_btns}</div>'
            f"</article>"
        )
    parts.append("</div>")
    return "\n".join(parts)


def refs_range(entities: list[dict]) -> tuple[int, int] | None:
    nums = [int(x[1:]) for e in entities for x in e["refs"]]
    if not nums:
        return None
    return min(nums) - 1, max(nums) - 1


def render_cards(data: dict) -> tuple[str, list[dict]]:
    cards_data = data["cards"]["cards"]
    cat_meta = {c["key"]: c for c in data["cards"]["categories"]}
    entities = data["entities"]["items"]
    by_cat: dict[str, list[dict]] = {}
    for e in entities:
        by_cat.setdefault(e["category"], []).append(e)

    parts: list[str] = []
    for c in cards_data:
        cat = c["category"]
        css = cat_meta[cat]["css"]
        body_parts: list[str] = []
        range_str = ""
        range_lids = c.get("row_range")
        if range_lids:
            a, b = line_to_idx(range_lids[0]), line_to_idx(range_lids[1])
            range_str = f"{a}-{b}"
        extra_attrs = ""
        if c.get("anchor"):
            extra_attrs += f' id="{esc(c["anchor"])}"'
        if range_str:
            extra_attrs += f' data-row-range="{range_str}"'

        if c.get("entity_category"):
            ecat = c["entity_category"]
            items = by_cat.get(ecat, [])
            if c.get("intro_html"):
                body_parts.append(c["intro_html"])
            body_parts.append(f'<p class="entity-count-line">収録：<strong>{len(items)}項目</strong>（区分「{esc(ecat)}」）</p>')
            body_parts.append(
                '<p class="entity-evidence"><span class="ev-badge ev-source">原文根拠</span> '
                "各項目の説明は「参照」の行（本文）に基づく。同定・読み方に推定を含む場合は説明文中または注に「と見られる」などと明記している。</p>"
            )
            body_parts.append(render_entity_grid(items))
            rng = refs_range(items)
            if rng and not range_str:
                extra_attrs += f' data-row-range="{rng[0]}-{rng[1]}"'
        else:
            if c.get("intro_html"):
                body_parts.append(c["intro_html"])
            if c.get("body_html"):
                body_parts.append(c["body_html"])

        foot_html = ""
        if c.get("foot"):
            btns = "".join(
                f'<button type="button" class="jump-text-btn" data-jump-line="{esc(f["line"])}">{esc(f["label"])} ↗</button>'
                for f in c["foot"]
            )
            foot_html = f'<div class="comm-card-foot">{btns}</div>'

        parts.append(
            f'<section class="comm-card" data-cat="{cat}" data-card-id="{esc(c["id"])}"{extra_attrs}>'
            f'<div class="comm-card-head"><span class="comm-cat-badge {css}">{esc(c["badge"])}</span>'
            f'<h3 class="comm-card-title">{esc(c["title"])}</h3></div>'
            f'<div class="comm-card-body">{"".join(body_parts)}</div>'
            f"{foot_html}</section>"
        )
    return "\n".join(parts)


MAIN_JS = r"""
(function() {
  function init() {
    var body = document.body;

    function setHref(id, href) {
      var el = document.getElementById(id);
      if (el) el.setAttribute('href', href);
    }
    try {
      if (decodeURIComponent(window.location.pathname).indexOf('/和訳/') !== -1) {
        setHref('portal-back-link', '../../史書.html');
        setHref('gis-link', '../../長安志/map/index.html');
        setHref('gis-link-bottom', '../../長安志/map/index.html');
      }
    } catch (e) {}

    // ---- 行クリックで原文・訳注表示 ----
    var rows = Array.prototype.slice.call(document.querySelectorAll('.t-row'));
    rows.forEach(function(row) {
      var p = row.querySelector('.translation-line');
      var box = row.querySelector('.original-inline');
      if (!p || !box) return;
      p.addEventListener('click', function(e) {
        if (e.target && e.target.closest && e.target.closest('a, button')) return;
        var open = box.classList.contains('is-open');
        document.querySelectorAll('.original-inline.is-open').forEach(function(x) { x.classList.remove('is-open'); });
        document.querySelectorAll('.translation-line.is-active').forEach(function(x) { x.classList.remove('is-active'); });
        if (!open) {
          box.classList.add('is-open');
          p.classList.add('is-active');
        }
      });
      p.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          p.click();
        }
      });
    });

    // ---- 文字サイズ ----
    var range = document.getElementById('novel-font-range');
    var minus = document.getElementById('novel-font-minus');
    var plus = document.getElementById('novel-font-plus');
    if (range && minus && plus) {
      var FONT_KEY = 'ryokyoHtmlFontPct';
      var MIN = 80, MAX = 140, STEP = 5;
      var applyFont = function(pct) {
        pct = Math.round(pct / STEP) * STEP;
        if (pct < MIN) pct = MIN;
        if (pct > MAX) pct = MAX;
        range.value = String(pct);
        document.documentElement.style.fontSize = pct + '%';
        try { localStorage.setItem(FONT_KEY, String(pct)); } catch (e) {}
      };
      var savedFont = parseInt(localStorage.getItem(FONT_KEY), 10);
      applyFont((!isNaN(savedFont) && savedFont >= MIN && savedFont <= MAX) ? savedFont : 100);
      range.addEventListener('input', function() { applyFont(parseInt(range.value, 10)); });
      minus.addEventListener('click', function() { applyFont(parseInt(range.value, 10) - STEP); });
      plus.addEventListener('click', function() { applyFont(parseInt(range.value, 10) + STEP); });
    }

    // ---- 表示モード（左右分割・本文のみ・解説のみ） ----
    var modeBtns = document.querySelectorAll('[data-mode]');
    var paneLeft = document.getElementById('pane-left');
    var paneRight = document.getElementById('pane-right');
    var paneLeftBody = paneLeft ? paneLeft.querySelector('.pane-body') : null;
    var paneRightBody = paneRight ? paneRight.querySelector('.pane-body') : null;
    var resizer = document.getElementById('split-resizer');
    var workspace = document.querySelector('.split-workspace');
    var syncBtn = document.getElementById('btn-sync-toggle');
    var jumpSelect = document.getElementById('year-jump-select');
    var MODE_KEY = 'ryokyoViewMode';
    var currentMode = 'split';
    var syncEnabled = true;

    function setViewMode(mode) {
      if (mode !== 'left' && mode !== 'split' && mode !== 'right') mode = 'split';
      currentMode = mode;
      body.classList.remove('mode-left', 'mode-split', 'mode-right');
      body.classList.add('mode-' + mode);
      modeBtns.forEach(function(btn) {
        var m = btn.getAttribute('data-mode');
        var active = (m === mode);
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      try { localStorage.setItem(MODE_KEY, mode); } catch (e) {}
    }
    modeBtns.forEach(function(btn) {
      btn.addEventListener('click', function() { setViewMode(btn.getAttribute('data-mode')); });
    });
    document.querySelectorAll('[data-set-mode]').forEach(function(btn) {
      btn.addEventListener('click', function() { setViewMode(btn.getAttribute('data-set-mode')); });
    });
    try {
      var savedMode = localStorage.getItem(MODE_KEY);
      setViewMode((savedMode === 'left' || savedMode === 'split' || savedMode === 'right') ? savedMode : 'split');
    } catch (e) { setViewMode('split'); }

    if (resizer && paneLeft && workspace) {
      var dragging = false;
      resizer.addEventListener('mousedown', function(e) {
        if (currentMode !== 'split') return;
        dragging = true;
        resizer.classList.add('is-dragging');
        e.preventDefault();
      });
      document.addEventListener('mousemove', function(e) {
        if (!dragging) return;
        var rect = workspace.getBoundingClientRect();
        if (rect.width <= 0) return;
        var pct = ((e.clientX - rect.left) / rect.width) * 100;
        if (pct < 25) pct = 25;
        if (pct > 75) pct = 75;
        paneLeft.style.flex = '0 0 ' + pct.toFixed(2) + '%';
      });
      document.addEventListener('mouseup', function() {
        if (!dragging) return;
        dragging = false;
        resizer.classList.remove('is-dragging');
      });
      resizer.addEventListener('dblclick', function() {
        paneLeft.style.flex = '0 0 50%';
      });
    }

    if (syncBtn) {
      syncBtn.addEventListener('click', function() {
        syncEnabled = !syncEnabled;
        syncBtn.classList.toggle('is-on', syncEnabled);
        syncBtn.setAttribute('aria-pressed', syncEnabled ? 'true' : 'false');
        syncBtn.textContent = syncEnabled ? '追従ON' : '追従OFF';
      });
    }

    // ---- 解説カテゴリの絞り込み ----
    var filterBtns = Array.prototype.slice.call(document.querySelectorAll('.comm-filter-btn'));
    var cards = Array.prototype.slice.call(document.querySelectorAll('.comm-card'));
    var countEl = document.getElementById('comm-filter-count');
    var totalCards = cards.length;
    var activeFilter = 'all';
    var catCounts = {};
    cards.forEach(function(c) {
      var cat = c.getAttribute('data-cat') || 'other';
      catCounts[cat] = (catCounts[cat] || 0) + 1;
    });
    filterBtns.forEach(function(btn) {
      var f = btn.getAttribute('data-filter');
      var baseLabel = btn.getAttribute('data-label') || btn.textContent;
      btn.setAttribute('data-label', baseLabel);
      var n = (f === 'all') ? totalCards : (catCounts[f] || 0);
      btn.textContent = baseLabel + ' (' + n + ')';
    });
    function applyFilter(cat) {
      activeFilter = cat;
      var visible = 0;
      cards.forEach(function(card) {
        var match = (cat === 'all') || (card.getAttribute('data-cat') === cat);
        card.classList.toggle('is-hidden', !match);
        if (match) visible += 1;
      });
      filterBtns.forEach(function(btn) {
        btn.classList.toggle('is-active', btn.getAttribute('data-filter') === cat);
      });
      if (countEl) {
        var suffix = (activeFilter === 'all') ? '' : '（' + (catCounts[cat] || 0) + '件を表示）';
        countEl.textContent = '表示: ' + visible + ' / 全 ' + totalCards + ' 枚' + suffix;
      }
    }
    filterBtns.forEach(function(btn) {
      btn.addEventListener('click', function() {
        applyFilter(btn.getAttribute('data-filter') || 'all');
      });
    });
    applyFilter('all');

    // ---- 行・解説へのジャンプ ----
    function lineToIdx(lid) {
      if (!lid || lid.charAt(0) !== 'L') return NaN;
      return parseInt(lid.slice(1), 10) - 1;
    }
    function jumpToRow(idxStr) {
      if (idxStr === null || idxStr === undefined || idxStr === '') return;
      var idx = parseInt(idxStr, 10);
      if (isNaN(idx) || idx < 0) return;
      if (currentMode === 'right') setViewMode('split');
      var target = document.getElementById('row-' + idx) ||
                   document.querySelector('.t-row[data-row-idx="' + idx + '"]');
      if (!target) return;
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      document.querySelectorAll('.t-row.is-jump-highlight').forEach(function(el) {
        el.classList.remove('is-jump-highlight');
      });
      void target.offsetWidth;
      target.classList.add('is-jump-highlight');
      setTimeout(function() { target.classList.remove('is-jump-highlight'); }, 2200);
      try { history.replaceState(null, '', '#row-' + idx); } catch (e) {}
    }
    document.addEventListener('click', function(e) {
      var lineBtn = e.target && e.target.closest ? e.target.closest('[data-jump-line]') : null;
      if (lineBtn) {
        e.preventDefault();
        jumpToRow(String(lineToIdx(lineBtn.getAttribute('data-jump-line'))));
        return;
      }
      var jumpBtn = e.target && e.target.closest ? e.target.closest('[data-jump-row]') : null;
      if (jumpBtn) {
        e.preventDefault();
        jumpToRow(jumpBtn.getAttribute('data-jump-row'));
        return;
      }
      var poemLink = e.target && e.target.closest ? e.target.closest('[data-jump-poem]') : null;
      if (poemLink) {
        e.preventDefault();
        var no = poemLink.getAttribute('data-jump-poem');
        if (currentMode === 'left') setViewMode('split');
        var card = document.getElementById('poem-notes');
        if (card) {
          if (card.classList.contains('is-hidden')) applyFilter('all');
          var targetPoem = card.querySelectorAll('.poem-note-item')[parseInt(no, 10) - 1] || card;
          targetPoem.scrollIntoView({ behavior: 'smooth', block: 'center' });
          card.classList.add('is-synced');
          setTimeout(function() { card.classList.remove('is-synced'); }, 2200);
        }
      }
    });
    if (jumpSelect) {
      jumpSelect.addEventListener('change', function() {
        var v = jumpSelect.value;
        if (v !== '') {
          jumpToRow(v);
          jumpSelect.selectedIndex = 0;
        }
      });
    }

    // 本文行クリック → 右の解説カードへ追従
    if (paneLeftBody) {
      paneLeftBody.addEventListener('click', function(e) {
        if (!syncEnabled || currentMode !== 'split') return;
        var rowEl = e.target && e.target.closest ? e.target.closest('.t-row') : null;
        if (!rowEl) return;
        var idx = parseInt(rowEl.getAttribute('data-row-idx'), 10);
        if (isNaN(idx)) return;
        var matched = null;
        for (var i = 0; i < cards.length; i++) {
          var rng = cards[i].getAttribute('data-row-range');
          if (!rng) continue;
          var parts = rng.split('-');
          if (parts.length !== 2) continue;
          var s = parseInt(parts[0], 10), en = parseInt(parts[1], 10);
          if (!isNaN(s) && !isNaN(en) && idx >= s && idx <= en) { matched = cards[i]; break; }
        }
        if (matched) {
          if (matched.classList.contains('is-hidden') && activeFilter !== 'all') applyFilter('all');
          cards.forEach(function(c) { c.classList.remove('is-synced'); });
          matched.classList.add('is-synced');
          if (paneRightBody) matched.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
      });
    }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
"""


def build_html(data: dict) -> str:
    rows = data["tr"]["rows"]
    assert len(rows) == LINE_COUNT, len(rows)
    entities = data["entities"]["items"]
    cards_doc = data["cards"]
    gis_doc = data["gis"]
    total_cards = len(cards_doc["cards"])
    total_entities = len(entities)
    line_count = len(rows)
    pstats = paren_stats(rows)

    toc_html = build_toc(rows)
    rows_html = build_rows_html(rows, data["poems"], gis_doc)
    select_opts = build_select_options(rows)
    cards_html = render_cards(data)

    filter_btns = ['<button type="button" class="comm-filter-btn is-active" data-filter="all">すべて</button>']
    for c in cards_doc["categories"]:
        if c["key"] == "all":
            continue
        filter_btns.append(
            f'<button type="button" class="comm-filter-btn" data-filter="{c["key"]}">{esc(c["label"])}</button>'
        )
    filter_html = "\n".join(filter_btns)

    banner = cards_doc["banner"]
    banner_html = (
        '<div class="comm-intro-banner">'
        f'<div class="comm-intro-banner-badge">{esc(banner["badge"])}</div>'
        f'<h2 class="comm-intro-banner-title">{esc(banner["title"])}</h2>'
        f'<p class="comm-intro-banner-desc">{esc(banner["desc"])}</p>'
        '<div class="banner-legend">'
        '<span class="legend-item"><span class="ev-badge ev-source">原文根拠</span>本文に明記</span>'
        '<span class="legend-item"><span class="ev-badge ev-other">対校・他史料</span>B・C・D対校、GIS・長安志</span>'
        '<span class="legend-item"><span class="ev-badge ev-infer">推定</span>本文から確定しない推定・未確認</span>'
        '<span class="legend-item"><span class="ev-badge ev-note">未詳・校注</span>異同・欠字・同定未確定</span>'
        '</div>'
        '</div>'
    )

    title = "兩京新記 和訳・解説（唐・韋述／開元期・現存 巻第三残巻）"
    desc = (
        "唐・韋述『兩京新記』（開元期）の現存巻第三残巻の現代日本語訳と解説。"
        "正覺樓叢書本（1881年重刊）の識典古籍翻刻を底本に、長安・朱雀街西の坊々と西市を原文1行＝和訳1行で示し、"
        f"全{line_count}行・条{ARTICLE_COUNT}件（坊49・西市1）・詩3首・人物地名用語{total_entities}項目・唐長安ミクロGIS対応120/155件を収録。"
    )

    css = data["page_css"] + "\n/* === 兩京新記 追加スタイル === */\n" + data["custom_css"]
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)  # 他作品名を含むCSSコメントは埋め込まない
    assert "</style" not in css.lower()

    head = f"""<!DOCTYPE html>
<html lang="ja">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(desc)}">
    <meta name="license" content="底本: 正覺樓叢書本（1881年重刊・パブリックドメイン）／テキスト: 識典古籍「兩京新記」翻刻（明示的ライセンス表示なし・利用条件はサイト規約・出典明記）">
    <link rel="canonical" href="{CANONICAL}">
    <meta property="og:type" content="article">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(desc)}">
    <meta property="og:url" content="{CANONICAL}">
    <meta property="og:image" content="{OGP_IMAGE}">
    <meta property="og:image:width" content="1200">
    <meta property="og:image:height" content="630">
    <meta property="og:site_name" content="史書 和訳・解説">
    <meta property="og:locale" content="ja_JP">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{esc(title)}">
    <meta name="twitter:description" content="{esc(desc)}">
    <meta name="twitter:image" content="{OGP_IMAGE}">
    <style>
{css}
    </style>
</head>
<body class="has-commentary mode-split">
<noscript>
    <style>
        .original-inline {{ display: block !important; }}
        .comm-filter-bar {{ display: none; }}
        .toc-details {{ display: none; }}
    </style>
    <div class="noscript-banner">JavaScriptを無効にしています。和訳本文・原文・訳注・解説はすべてHTMLに含まれており読めます。原文と訳注は各行の下に常時表示しています。行クリックでの開閉・文字サイズ調整・表示モード切替はご利用いただけません。</div>
</noscript>
    <header class="app-header">
        <div class="header-main">
            <div class="header-title-block">
                <div class="header-kicker">唐・韋述『兩京新記』 和訳・解説</div>
                <div class="header-title-row">
                    <h1 class="header-book-title">兩京新記 和訳・解説</h1>
                    <span class="header-period-badge">唐（開元期）長安の坊々と西市／現存 巻第三残巻</span>
                </div>
            </div>
            <div class="view-mode-group" role="group" aria-label="表示レイアウト切替">
                <button type="button" id="btn-mode-left" class="view-mode-btn" data-mode="left" aria-pressed="false" title="左ページ（本文）だけを表示">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="2" y="2.5" width="12" height="11" rx="1.5"/><line x1="4.5" y1="6" x2="11.5" y2="6"/><line x1="4.5" y1="8.5" x2="11.5" y2="8.5"/><line x1="4.5" y1="11" x2="9" y2="11"/></svg>
                    <span>本文のみ</span>
                </button>
                <button type="button" id="btn-mode-split" class="view-mode-btn is-active" data-mode="split" aria-pressed="true" title="左右分割（本文と解説を並べて表示）">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="1.5" y="2.5" width="13" height="11" rx="1.5"/><line x1="8" y1="2.5" x2="8" y2="13.5"/><line x1="3.5" y1="6" x2="6" y2="6"/><line x1="3.5" y1="8.5" x2="6" y2="8.5"/><line x1="10" y1="6" x2="12.5" y2="6"/><line x1="10" y1="8.5" x2="12.5" y2="8.5"/></svg>
                    <span>左右分割</span>
                </button>
                <button type="button" id="btn-mode-right" class="view-mode-btn" data-mode="right" aria-pressed="false" title="右ページ（解説ページ）だけを表示">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="2" y="2.5" width="12" height="11" rx="1.5"/><circle cx="5.2" cy="6" r="1" fill="currentColor" stroke="none"/><line x1="7.5" y1="6" x2="12" y2="6"/><circle cx="5.2" cy="9" r="1" fill="currentColor" stroke="none"/><line x1="7.5" y1="9" x2="12" y2="9"/><line x1="4.5" y1="11.5" x2="11" y2="11.5"/></svg>
                    <span>解説のみ</span>
                </button>
            </div>
        </div>
        <div class="header-sub">
            <div class="breadcrumb"><a id="portal-back-link" href="{PORTAL}">← 史書ポータルへ戻る</a> ｜ <a href="#toc">目次</a> ｜ <a id="gis-link" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGIS ↗</a> ｜ <a href="#license">出典・ライセンス</a></div>
            <div aria-label="文字サイズ" class="header-font-tools" role="toolbar">
                <span class="font-toolbar-label">文字サイズ</span>
                <button aria-label="文字を小さく" id="novel-font-minus" type="button">A−</button>
                <input aria-label="文字サイズのスライダー" id="novel-font-range" max="140" min="80" step="5" type="range" value="100"/>
                <button aria-label="文字を大きく" id="novel-font-plus" type="button">A＋</button>
            </div>
        </div>
    </header>
    <main class="split-workspace">
        <section id="pane-left" class="split-pane pane-left" aria-label="本文（和訳）">
            <div class="pane-header">
                <span class="pane-title">本文（和訳・行クリックで原文と訳注表示）</span>
                <div class="pane-controls">
                    <select id="year-jump-select" class="pane-select" aria-label="巻頭・条・跋へ移動">
{select_opts}
                    </select>
                    <button type="button" class="pane-mini-btn only-in-split" data-set-mode="left" title="本文だけを大きく表示">本文のみ</button>
                    <button type="button" class="pane-mini-btn only-in-single" data-set-mode="split" title="左右分割に戻す">左右分割に戻す</button>
                </div>
            </div>
            <div class="pane-body">
                <div class="container-inner">
                    <div class="work-header">
                        <p class="work-kicker">唐・韋述 撰／開元期（8世紀前半）／現存 巻第三残巻・天瀑跋／底本: 識典古籍・正覺樓叢書本1881年重刊</p>
                        <h1>兩京新記</h1>
                        <h2 class="chapter-title">長安・朱雀街西の坊々と西市の記録——原文1行＝和訳1行（全{line_count}行・条{ARTICLE_COUNT}件）</h2>
                        {toc_html}
                        <div class="display-legend">
                            <div class="legend-row">
                                <span class="legend-item"><span class="tr-gloss">青色の括弧</span>＝訳者による補足（読み・年号・説明）</span>
                                <span class="legend-item"><span class="col-note">橙色の括弧・枠</span>＝校注・訳注（原文の異同・欠字・推定）</span>
                                <span class="legend-item"><span class="orig-note">茶色の括弧</span>＝原文の割り注（底本Aの表示テキストには該当なし）</span>
                            </div>
                            <div>行をクリックすると原文と訳注・校注が開きます。欠字「□」は補わずそのまま表示します。詩3首は1句1行の詩行で表示し、詩注記へのリンクがあります。条の見出し行には唐長安ミクロGISの対応坊・施設へのボタンがあります。</div>
                        </div>
                    </div>
{rows_html}
                    <div class="nav-bottom"><a href="#toc">↑ 目次へ</a><a id="gis-link-bottom" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGISへ ↗</a><a href="#license">出典・ライセンス</a></div>
                    <div class="footer">※ 本資料はAIによる翻訳を含みます。正確な内容については原文をご参照ください。<br>
出典：底本 識典古籍「兩京新記」（正覺樓叢書本1881年重刊の翻刻）。底本はパブリックドメイン、識典古籍の翻刻テキストは明示的ライセンス表示なし（利用条件はサイト規約・出典明記）。対校：ctext正覺樓叢書本OCR・粵雅堂叢書本OCR、国立公文書館デジタルアーカイブ『佚存叢書』本画像。詳細は右の解説「<a href="#license">出典・ライセンス・底本</a>」をご覧ください。</div>
                </div>
            </div>
        </section>
        <div id="split-resizer" class="split-resizer" role="separator" aria-orientation="vertical" aria-label="左右パネルの幅を調整" title="ドラッグで幅を調整（ダブルクリックで50:50に戻す）"></div>
        <section id="pane-right" class="split-pane pane-right" aria-label="解説">
            <div class="pane-header">
                <span class="pane-title">解説（概要・伝存・地理・制度・人物・用語・詩・出典）</span>
                <div class="pane-controls">
                    <button type="button" id="btn-sync-toggle" class="pane-mini-btn is-on" aria-pressed="true" title="本文の行をクリックしたときに該当する解説へ自動スクロール">追従ON</button>
                    <button type="button" class="pane-mini-btn only-in-split" data-set-mode="right" title="解説だけを大きく表示">解説のみ</button>
                    <button type="button" class="pane-mini-btn only-in-single" data-set-mode="split" title="左右分割に戻す">左右分割に戻す</button>
                    <button type="button" class="pane-mini-btn" data-set-mode="left" title="本文のみ表示に戻す">× 本文のみに戻す</button>
                </div>
            </div>
            <div class="comm-filter-bar" role="region" aria-label="解説カテゴリ絞り込み">
                <div class="comm-filter-pills">
{filter_html}
                </div>
                <div id="comm-filter-count" class="comm-filter-count">表示: {total_cards} / 全 {total_cards} 枚</div>
            </div>
            <div class="pane-body">
                <div class="commentary-inner">
{banner_html}
{cards_html}
                </div>
            </div>
        </section>
    </main>
    <script>
{MAIN_JS}
    </script>
</body>
</html>
"""
    return head


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    data = load_data()
    html_text = build_html(data)
    OUT.write_text(html_text, encoding="utf-8", newline="\n")
    rows = data["tr"]["rows"]
    ps = paren_stats(rows)
    print(f"生成: {OUT}（{len(html_text):,} 文字）")
    print(f"行: {len(rows)} / 条: {ARTICLE_COUNT} / 解説カード: {len(data['cards']['cards'])} / 人物地名用語: {len(data['entities']['items'])} / 詩: {len(data['poems'])}首")
    print(f"括弧: 原文の割り注 {ps['orig_note_spans']}（原文表示）、訳者補足 {ps['trans_gloss_spans']}、校注 {ps['col_note_spans']}")
    print("HTML内 span 件数:", "orig-note", count_span_attrs(html_text, "orig-note"), "/ tr-gloss", count_span_attrs(html_text, "tr-gloss"), "/ col-note", count_span_attrs(html_text, "col-note"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
