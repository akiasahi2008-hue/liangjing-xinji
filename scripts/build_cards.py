# -*- coding: utf-8 -*-
"""
T2-2: 解説カード（解説/解説カード.json）を生成する。

入力: 和訳/兩京新記_和訳.json, 解説/人物地名用語一覧.json, 解説/GIS対応表.json, 和訳/詩注記.json
出力: 解説/解説カード.json（build_page.py が 和訳/index.html に組み込む）
使い方: python scripts/build_cards.py
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def stat_box(num: str, label: str) -> str:
    return f'<div class="stat-box"><span class="stat-num">{esc(num)}</span><span class="stat-label">{esc(label)}</span></div>'


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    tr = json.loads((ROOT / "和訳" / "兩京新記_和訳.json").read_text(encoding="utf-8"))
    ent = json.loads((ROOT / "解説" / "人物地名用語一覧.json").read_text(encoding="utf-8"))
    gis = json.loads((ROOT / "解説" / "GIS対応表.json").read_text(encoding="utf-8"))
    poems = json.loads((ROOT / "和訳" / "詩注記.json").read_text(encoding="utf-8"))
    st = tr["stats"]
    ec = ent["counts"]
    gs = gis["summary"]

    # ---- 詩注記カード ----
    poem_html = ['<div class="poem-note-card">']
    poem_html.append(
        '<p><span class="ev-badge ev-source">原文根拠</span> 本文中に引用された五言絶句3首（12句）を、1句1行の詩行として表示しています。'
        "行IDは原文/行対応表.jsonに対応。詩行をクリックすると原文と訳注が開きます。</p>"
    )
    for p in poems:
        lid_first = p["line_ids"][0]
        lid_last = p["line_ids"][-1]
        lines_txt = "・".join(p["line_ids"])
        poem_html.append(
            '<div class="poem-note-item">'
            f'<h4>第{p["poem_no"]}首　{esc(p["title"])}</h4>'
            f'<div class="poem-note-meta">作者: {esc(p["author"])}／形式: {esc(p["form"])}／'
            f'行ID: <button type="button" class="line-ref" data-jump-line="{lid_first}" title="{lid_first} へ">L{int(lid_first[1:]):03d}–L{int(lid_last[1:]):03d}</button>'
            f'（{esc(p["section"])}・導入 {esc(p["lead_line_id"])}）</div>'
            f'<p class="entity-desc">{esc(p["note"])}</p>'
            "</div>"
        )
    poem_html.append("</div>")
    poem_html = "".join(poem_html)

    # ---- 主要異同カード ----
    kōchū = [
        ("巻次", "底本A「兩京新記卷第一」／D（佚存叢書本）「兩京新記卷第三」。内容は現存の巻第三残巻。"),
        ("冒頭の碑文", "底本A「面丈，集蘭敏之」／B・D「面文賀蘭敏之」（Dコマ2で確認）。"),
        ("光德坊", "底本A「次南曰光德功。」／D「次南曰光德坊」（Dコマ6）。"),
        ("陽坊", "底本A「次南曰陽坊坊」／D「次南曰陽坊」（Dコマ20）。「永」を欠く可能性があり、GISは永陽坊。"),
        ("半己東", "底本A・D「半己東」／B OCR「半已東」。"),
        ("巻末の行分け", "底本Aの最終段落を「結語」「題兩京新記後」「跋本文」の3行に分割（Dコマ22–23で別行）。"),
        ("卷首殘闕", "Dコマ2に小字注記「卷首殘闕」あり。底本Aの表示テキストにはないため補わない。"),
        ("隋初□□□三年", "底本Aは□3字、Dコマ20は□2字程度に見える（要精査）。"),
        ("錯簡", "第四街の一部（輔興坊〜大安坊）が巻首に置かれ、その後「第一曰安定坊」から第四街が再出。現存順のまま収録。"),
    ]
    kochu_rows = "".join(
        f'<tr><td>{esc(a)}</td><td>{esc(b)}</td></tr>' for a, b in kōchū
    )
    kochu_html = (
        '<p><span class="ev-badge ev-other">対校</span> 底本A（識典古籍・正覺樓叢書本）を、'
        "B（ctext正覺樓叢書本OCR）・C（ctext粵雅堂叢書本OCR、崩壊のため参考）・D（国立公文書館デジタルアーカイブ『佚存叢書』本画像24コマ）と対校しました。"
        "原文は書き換えず、異同・欠字は校注候補として記録しています。</p>"
        '<table class="gis-table"><thead><tr><th>項目</th><th>内容（原文は書き換えない）</th></tr></thead><tbody>'
        + kochu_rows + "</tbody></table>"
        '<p><span class="ev-badge ev-note">欠字</span> 底本Aの欠字「□」は <strong>39行・75箇所</strong>（原文全体の□は75字）。'
        "これとは別に「口」が8字あり、うち「天下物口」「大業中口」「殿上□□口」「左口廊」「常備口」は欠字の意と見られる"
        "（原文の字のまま表示し、書き換えない）。訳文でも同じ個数の□を保持し、補読していません。"
        "校注候補の照合では口を□とみなして正規化し、欠字の対応83（Bも□82/83）を確認しています。</p>"
    )

    # ---- GISカード ----
    def row(cat):
        s = gs[cat]
        return f"{s['matched']}/{s['total']}"
    gis_html = (
        '<p><span class="ev-badge ev-source">原文根拠</span> 唐長安ミクロGIS（../長安志/map/data/places.json 700件・fang.json 109件）と照合しました。'
        "本伝の坊・寺観・邸宅の位置とGISの配置が食い違う場合は、推定で同定せず備考に「と見られる」「要確認」と記録しています。</p>"
        '<div class="stat-grid">'
        + stat_box(row("坊"), "坊の対応（50件）")
        + stat_box(row("寺観"), "寺観の対応（76件）")
        + stat_box(row("邸宅・官署"), "邸宅・官署の対応（29件）")
        + stat_box(row("all"), "合計対応（155件）")
        + "</div>"
        '<table class="gis-table"><thead><tr><th>論点</th><th>内容</th></tr></thead><tbody>'
        "<tr><td>坊名の異同</td><td>頒政坊→GIS頌政坊／光德功→光德坊／循德坊→修德坊（中）／永遠坊→永達坊（低）／淳和坊→永和坊（低）／陽坊坊→永陽坊（中）</td></tr>"
        "<tr><td>錯簡による歸屬の食い違い</td><td>永泰寺・大法寺・崇義寺・長安縣廨は本伝「群賢坊」の条にあるがGISは長壽坊。辨才寺・慧日寺は本伝「陽坊」の条にあるがGISは懷德坊。中宗昭容上官氏宅は本伝「永平坊」の条にあるがGISは羣賢坊。</td></tr>"
        "<tr><td>寺観の推定同定</td><td>澄空尼寺→證空尼寺／樂善寺→樂善尼寺／裒義寺→褒義寺／金仙女官觀→金仙女冠觀／玉真女官觀→玉貞女冠觀／三洞女官觀→三洞女冠觀／淨樂尼寺→靜樂尼寺。光天寺→先天寺（光天元年→先天元年の誤刻の可能性・未確認）、普□寺→普集寺（推定）。</td></tr>"
        "<tr><td>西市</td><td>坊ではなく市場（GISでは area-west-market として扱われ、坊一覧には含まれない）。</td></tr>"
        "</tbody></table>"
        f'<p><button type="button" class="jump-text-btn" data-jump-line="L006">輔興坊（条1の見出し）へ ↗</button> '
        f'<a class="gis-link-btn" href="#license">出典・ライセンス</a></p>'
    )

    # ---- 出典・ライセンスカード ----
    license_html = (
        '<p><span class="ev-badge ev-source">底本</span> <strong>識典古籍「兩京新記」</strong>'
        '（<a href="https://www.shidianguji.com/zh/book/CADAL01026806/chapter/1l0azvqiue0i3" target="_blank" rel="noopener">CADAL01026806・chapter 1l0azvqiue0i3</a>）の翻刻テキストを底本Aとしています。</p>'
        "<ul class=\"linked-list\">"
        "<li><strong>底本（版本）</strong>: 正覺樓叢書本（巻首「光緒七年仲冬重栞」＝1881年重刊）。巻首表示は「兩京新記卷第一」ですが、内容は現存の<strong>巻第三残巻</strong>（天瀑跋「題兩京新記後」を含む）。</li>"
        "<li><strong>来歴</strong>: 唐・韋述『兩京新記』（全5巻、原本散佚）。現存する巻第三残巻は、尊経閣蔵金沢文庫本（鎌倉期写本、国宝、前田育徳会尊経閣文庫蔵。巻首数紙を欠く）を、林述斎（天瀑）が寛政11年（己未・1799）に『佚存叢書』へ活字翻刻し、その系統の正覺樓叢書本（1881年重刊）を識典古籍が翻刻したものです。</li>"
        "<li><strong>對象範圍</strong>: 現存の巻第三残巻のみ（本文・巻末結語「右皇城西第三街之十三坊。」・天瀑跋）。他書引用の佚文は含めていません（将来の拡張）。</li>"
        "<li><strong>對校</strong>: B=ctext「兩京新記」正覺樓叢書本OCR（res=260210, chapter=111192）／C=ctext「兩京新記」粵雅堂叢書本OCR（res=470823, chapter=63936、OCR崩壊のため參考）／D=国立公文書館デジタルアーカイブ 內閣文庫『佚存叢書』兩京新記（item 592528、IIIF 24コマ、寛政11年活字刊本、画像のみ）。</li>"
        "<li><strong>利用條件</strong>: 底本（正覺樓叢書本、1881年）はパブリックドメイン。識典古籍の翻刻テキストには明示的なCC等のライセンス表示が確認できないため、利用條件はサイト規約に従い、出典（識典古籍「兩京新記」・正覺樓叢書本）を明記します。Wikisource版は獨立ページが存在しないため使用していません。</li>"
        "<li><strong>校注</strong>: 異同・欠字は原文を書き換えず校注候補（原文/校注候補.md・原文/校注候補_ctext正覺樓叢書本.json）に記録しています。</li>"
        "</ul>"
    )

    links_html = (
        "<ul class=\"linked-list\">"
        '<li><a href="../史書.html" target="_blank" rel="noopener">史書ポータル（相対: ../史書.html）</a></li>'
        '<li><a href="../長安志/map/index.html" target="_blank" rel="noopener">唐長安ミクロGIS（相対: ../長安志/map/index.html）</a> — 本伝の坊・寺観・邸宅のうち120/155件がGISと対応します。</li>'
        '<li><a href="../長安志/map/index.html" target="_blank" rel="noopener">『長安志』和訳・地図</a> — 『兩京新記』の引用を多く含む後世の長安志です。</li>'
        "</ul>"
        '<p class="entity-evidence"><span class="ev-badge ev-note">注</span> 親フォルダ・ポータル・GISは読み取り専用で、本ページからはリンクのみ行います。</p>'
    )

    # ---- 概要カード ----
    overview_html = (
        '<p><span class="ev-badge ev-source">原文根拠</span> 唐・韋述『兩京新記』（開元年間、全5巻、原本散佚）の現存巻第三残巻の和訳と解説です。'
        "長安城の朱雀街西に並ぶ坊々と西市について、坊内の寺観・官寺・邸宅・逸話を「次南曰X坊」の順に記録します。"
        "北宋の宋敏求『長安志』の源流となった最古級の長安坊制史料です。</p>"
        '<div class="stat-grid">'
        + stat_box(str(st["total_lines"]), "原文・和訳 行数")
        + stat_box(f'{st["original_chars"]:,}', "原文 字数")
        + stat_box(f'{st["translation_chars"]:,}', "訳文 字数")
        + stat_box("50", "条（坊49・市1）")
        + stat_box(str(ent["total"]), "抽出項目")
        + stat_box(row("all"), "GIS対応")
        + "</div>"
        '<p class="entity-evidence"><span class="ev-badge ev-other">底本</span> 識典古籍「兩京新記」（正覺樓叢書本1881年重刊の翻刻）。'
        'Wikisource版は不存在のため使用していません。詳細は右の「出典」カードを参照してください。</p>'
    )

    structure_html = (
        "<p><span class=\"ev-badge ev-source\">原文根拠</span> 巻頭4行・巻首欠損部（前坊末尾52字）・条50件・跋14行の構成です。"
        "原文1行＝和訳1行のミラーで、全377行（見出し55・散文310・詩12）に分割しています。</p>"
        '<table class="gis-table"><thead><tr><th>区分</th><th>件数・行数</th><th>行ID</th></tr></thead><tbody>'
        "<tr><td>巻頭（書名・刊記・巻見出し・撰者）</td><td>4行</td><td>L001–L004</td></tr>"
        "<tr><td>巻首欠損部（前坊の末尾52字）</td><td>1行</td><td>L005</td></tr>"
        "<tr><td>条（坊49・西市1）</td><td>50条・見出し50行＋散文310行＋詩12行</td><td>L006–L363</td></tr>"
        "<tr><td>跋（題兩京新記後）</td><td>14行（見出し1＋散文13）</td><td>L364–L377</td></tr>"
        "</tbody></table>"
        "<p>原文の欠字□75箇所（39行）と「口」8字は補わず原文のまま表示し、校注候補9件は訳注（橙色）で区別しています。詩3首（徐德言・樂昌公主・裴玄智）は1句1行の詩行として表示します。</p>"
    )

    provenance_html = (
        "<p><span class=\"ev-badge ev-other\">他史料</span> 底本の伝存経路です。</p>"
        "<ol class=\"linked-list\">"
        "<li><strong>金沢文庫本</strong>（鎌倉期写本、国宝、前田育徳会尊経閣文庫蔵）: 巻首数紙を欠く巻第三残巻。現存最古の写本。</li>"
        "<li><strong>佚存叢書本</strong>（寛政11年・1799年、林述斎＝天瀑による活字翻刻）: 金沢文庫本をそのまま刻し、巻末に「題兩京新記後」跋を付す。巻首は「兩京新記卷第三」。</li>"
        "<li><strong>正覺樓叢書本</strong>（光緒7年・1881年重刊）: 佚存叢書本系の重刊本。巻首表示は「兩京新記卷第一」だが内容は巻第三残巻。</li>"
        "<li><strong>識典古籍の翻刻</strong>（底本A）: 正覺樓叢書本の翻刻テキスト。本ページはこれを底本とし、原文の文字を書き換えずに収録しています。</li>"
        "</ol>"
        '<p><span class="ev-badge ev-note">要確認</span> 底本Aは錯簡（第四街の一部が巻首に置かれ第四街が再出）を佚存叢書本系のまま保持します。並べ替え・補完は行いません。</p>'
    )

    geo_html = (
        "<p><span class=\"ev-badge ev-source\">原文根拠</span> 本巻は朱雀街の西側、皇城の西に並ぶ街と坊を記します。"
        "「次東曰」「次南曰」は前の坊・項目との位置關係、「第一曰」「次南曰」は街の北からの順序を示します。</p>"
        '<table class="gis-table"><thead><tr><th>街（原文の表示）</th><th>内容</th></tr></thead><tbody>'
        "<tr><td>朱雀街西之第四街（卽皇城第三街）</td><td>巻首（輔興坊〜大安坊）→ 安定坊〜（第四街が再出。錯簡のため）。安定坊・休祥坊・金城坊・醴泉坊・西市・懷遠坊ほか。</td></tr>"
        "<tr><td>朱雀街西第二街</td><td>含光門に當たる。太平坊・通義坊・興化坊・崇德坊・懷真坊・宣義坊・豐安坊・昌明坊・安樂坊（九坊）。</td></tr>"
        "<tr><td>朱雀街西之第三街（卽皇城西之第一街）</td><td>循德坊・通軌坊・歸義坊・昭行坊ほか（十一坊及西市）。南は安化門、北は芳林門。</td></tr>"
        "<tr><td>朱雀街西第五街（卽皇城西第三街）</td><td>修真坊・普寧坊・義寧坊・居德坊・群賢坊・懷德坊ほか（十三坊）。</td></tr>"
        "</tbody></table>"
        "<p>条50件（坊49・西市1）のうち、永安坊・敦義坊・大通坊・永遠坊・光行坊・宣義坊・豐安坊・昌明坊・通軌坊などは坊名のみで記事がありません。"
        "西市は坊ではなく、隋の利人市で、南北二坊の地を占め太府寺に隷属しました。</p>"
    )

    system_html = (
        "<p><span class=\"ev-badge ev-source\">原文根拠</span> 本巻に現れる制度・施設の語を整理します（詳細な一覧は右の「用語」カード）。</p>"
        '<table class="gis-table"><thead><tr><th>語</th><th>本巻での現れ方</th></tr></thead><tbody>'
        "<tr><td>坊・十字街</td><td>都城の区画「坊」と、坊内の十字路「十字街」。寺観・邸宅の位置を「東南隅」「十字街東之北」などと示す。</td></tr>"
        "<tr><td>皇城・朱雀街・京城</td><td>皇城は宮城の南の官庁街。朱雀街は都城中央の南北大路。京城は外郭城。</td></tr>"
        "<tr><td>西市・東市・市署・太府寺</td><td>西市は隋の利人市。店肆は東市の制に倣い、太府寺に隷す。市署の前に大衣行・市令載敏の碑、西北に放生の溝池。</td></tr>"
        "<tr><td>女官觀・波斯胡寺・胡祅祠・秡祠</td><td>公主の出家のための女官觀（金仙・玉真・三洞）。波斯人の祅教寺院（波斯胡寺）と胡天神の祠（胡祅祠・秡祠）。</td></tr>"
        "<tr><td>三階教・無盡藏院</td><td>信行の開いた三階教と、化度寺の無盡藏院（天下の伽藍修理に供した施捨の蔵）。</td></tr>"
        "<tr><td>官職・官号</td><td>開府儀同三司・尚書令・左僕射・御史大夫・給事中・京兆尹・少詹事・京兆府廨・長安縣廨など。</td></tr>"
        "</tbody></table>"
    )

    card_defs = [
        {"id": "ov-01", "category": "overview", "badge": "概要", "title": "『兩京新記』とは——唐・韋述が記した長安の坊々と西市", "row_range": ["L001", "L012"], "body_html": overview_html},
        {"id": "ov-02", "category": "overview", "badge": "構成", "title": "構成（巻頭・条50件・跋）と確定値——全377行・原文7,017字", "row_range": ["L001", "L377"], "body_html": structure_html},
        {"id": "prov-01", "category": "provenance", "badge": "伝存", "title": "伝存の経緯——金沢文庫本→佚存叢書本→正覺樓叢書本→識典古籍翻刻", "row_range": ["L364", "L377"], "body_html": provenance_html, "foot": [{"line": "L364", "label": "跋「題兩京新記後」"}, {"line": "L377", "label": "天瀑識"}]},
        {"id": "prov-02", "category": "provenance", "badge": "校注", "title": "校注候補——主要異同9件と欠字□75箇所（別に口8字）", "row_range": ["L001", "L363"], "body_html": kochu_html, "foot": [{"line": "L005", "label": "冒頭の碑文"}, {"line": "L065", "label": "光德功"}, {"line": "L328", "label": "陽坊坊"}]},
        {"id": "geo-01", "category": "geography", "badge": "地理", "title": "地理——皇城西の坊々と西市（朱雀街西の四街）", "row_range": ["L006", "L363"], "body_html": geo_html, "foot": [{"line": "L006", "label": "輔興坊（条1）"}, {"line": "L122", "label": "第四街の結語"}, {"line": "L157", "label": "西市"}]},
        {"id": "geo-02", "category": "geography", "badge": "GIS", "title": "唐長安ミクロGIS対応——120/155件が対応", "row_range": ["L006", "L363"], "body_html": gis_html, "foot": [{"line": "L006", "label": "輔興坊"}, {"line": "L157", "label": "西市"}]},
        {"id": "sys-01", "category": "system", "badge": "制度", "title": "制度——坊・皇城・西市・女官觀・三階教・官職", "row_range": ["L006", "L363"], "body_html": system_html},
        {"id": "people-all", "category": "people", "badge": "人物", "title": f"人物一覧（{ec['人物']}件）", "row_range": ["L001", "L377"], "entity_category": "人物",
         "intro_html": '<p class="entity-evidence"><span class="ev-badge ev-source">原文根拠</span> 帝王・皇族・官人・僧侶・道士・畫人・住民など。推定・未確認は説明文中または注に明記しています。</p>'},
        {"id": "temples-all", "category": "glossary", "badge": "寺観", "title": f"寺観一覧（{ec['寺観']}件）", "row_range": ["L006", "L364"], "entity_category": "寺観",
         "intro_html": '<p class="entity-evidence"><span class="ev-badge ev-source">原文根拠</span> 寺・尼寺・觀・女官觀・祠・廟・堂など。GISとの照合結果は各項目の説明末尾〔GIS: …〕に示します。</p>'},
        {"id": "residences-all", "category": "glossary", "badge": "邸宅", "title": f"邸宅・官署一覧（{ec['邸宅・官署']}件）", "row_range": ["L006", "L364"], "entity_category": "邸宅・官署",
         "intro_html": '<p class="entity-evidence"><span class="ev-badge ev-source">原文根拠</span> 宅・王府・宮・官署など。前身の宅から寺觀へ変わった事例も含みます。</p>'},
        {"id": "fang-all", "category": "glossary", "badge": "坊", "title": f"坊一覧（{ec['坊']}件・坊49＋西市1）", "row_range": ["L006", "L363"], "entity_category": "坊",
         "intro_html": '<p class="entity-evidence"><span class="ev-badge ev-source">原文根拠</span> 条ごとの坊（および西市）。GISの坊名と異なる場合は備考・注に記録しています。</p>'},
        {"id": "glossary-all", "category": "glossary", "badge": "用語", "title": f"用語・制度一覧（{ec['用語']}件）", "row_range": ["L001", "L377"], "entity_category": "用語",
         "intro_html": '<p class="entity-evidence"><span class="ev-badge ev-source">原文根拠</span> 都城制度・官職・宗教施設・年号などの語。</p>'},
        {"id": "poem-01", "category": "poems", "badge": "詩", "title": "詩注記——本文に引かれた五言絶句3首（12句）", "anchor": "poem-notes", "row_range": ["L095", "L257"], "body_html": poem_html, "foot": [{"line": "L095", "label": "徐德言の詩"}, {"line": "L103", "label": "樂昌公主の絶句"}, {"line": "L253", "label": "裴玄智の題詩"}]},
        {"id": "src-01", "category": "source", "badge": "出典", "title": "出典・ライセンス・底本", "anchor": "license", "row_range": ["L001", "L005"], "body_html": license_html, "foot": [{"line": "L003", "label": "巻見出し"}, {"line": "L364", "label": "跋"}]},
        {"id": "src-02", "category": "source", "badge": "リンク", "title": "史書ポータル・唐長安ミクロGIS・『長安志』へのリンク", "row_range": ["L001", "L377"], "body_html": links_html},
    ]

    doc = {
        "version": "1.0",
        "source_note": "T2-2: 解説カード。入力は 和訳/兩京新記_和訳.json・解説/人物地名用語一覧.json・解説/GIS対応表.json・和訳/詩注記.json。",
        "banner": {
            "badge": "唐・韋述『兩京新記』（現存 巻第三残巻・天瀑跋）",
            "title": "長安・朱雀街西の坊々と西市——開元の都城記録を読む",
            "desc": (
                f"唐・韋述が開元年間に記した『兩京新記』全5巻のうち、現存する巻第三残巻（正覺樓叢書本1881年重刊・識典古籍翻刻）の和訳と解説。"
                f"全{st['total_lines']}行（原文1行＝和訳1行）・条50件（坊49・西市1）・詩3首・人物地名用語{ent['total']}項目・"
                f"唐長安ミクロGIS対応120/155件を収録。"
            ),
        },
        "categories": [
            {"key": "all", "label": "すべて"},
            {"key": "overview", "label": "概要", "badge": "概要", "css": "cat-intro"},
            {"key": "provenance", "label": "伝存", "badge": "伝存", "css": "cat-prov"},
            {"key": "geography", "label": "地理", "badge": "地理", "css": "cat-geo"},
            {"key": "system", "label": "制度", "badge": "制度", "css": "cat-inst"},
            {"key": "people", "label": "人物", "badge": "人物", "css": "cat-people"},
            {"key": "glossary", "label": "用語", "badge": "用語", "css": "cat-glossary"},
            {"key": "poems", "label": "詩", "badge": "詩", "css": "cat-poem"},
            {"key": "source", "label": "出典", "badge": "出典", "css": "cat-source"},
        ],
        "cards": card_defs,
    }
    out = ROOT / "解説" / "解説カード.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"解説カード: {len(card_defs)}枚 / カテゴリ: {len(doc['categories'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
