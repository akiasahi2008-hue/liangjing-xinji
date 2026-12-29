# -*- coding: utf-8 -*-
"""
T2-3: OGP / Twitter Card 用の画像（assets/ogp.png、1200x630）を生成する。
数値は 和訳/兩京新記_和訳.json・解説/人物地名用語一覧.json・解説/GIS対応表.json の確定値から取得。
使い方: python scripts/build_ogp.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "ogp.png"

W, H = 1200, 630
BG_TOP = (250, 246, 233)
BG_BOTTOM = (239, 230, 205)
INK = (43, 34, 16)
GOLD = (176, 138, 46)
GOLD_DARK = (107, 80, 16)
GOLD_LIGHT = (217, 201, 158)
MUTED = (107, 88, 50)
WHITE = (255, 253, 245)


def pick_fonts() -> dict[str, ImageFont.FreeTypeFont]:
    win = Path(r"C:\Windows\Fonts")
    mincho_bold = next((p for p in (win / "yumindb.ttf", win / "BIZ-UDMinchoM.ttc", win / "msmincho.ttc") if p.exists()), None)
    mincho = next((p for p in (win / "yumin.ttf", win / "BIZ-UDMinchoM.ttc", win / "msmincho.ttc") if p.exists()), None)
    gothic_bold = next((p for p in (win / "YuGothB.ttc", win / "meiryob.ttc", win / "msgothic.ttc") if p.exists()), None)
    gothic = next((p for p in (win / "YuGothM.ttc", win / "meiryo.ttc", win / "msgothic.ttc") if p.exists()), None)
    if not (mincho_bold and mincho and gothic_bold and gothic):
        raise SystemExit("日本語フォントが見つかりません")
    return {
        "mincho_bold": ImageFont.truetype(str(mincho_bold), 128),
        "mincho_sub": ImageFont.truetype(str(mincho), 27),
        "gothic_label": ImageFont.truetype(str(gothic_bold), 22),
        "gothic_badge": ImageFont.truetype(str(gothic_bold), 18),
        "gothic_small": ImageFont.truetype(str(gothic), 19),
        "gothic_url": ImageFont.truetype(str(gothic), 19),
    }


def vertical_gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    img = Image.new("RGB", size, top)
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(w):
            px[x, y] = c
    return img


def center_text(draw: ImageDraw.ImageDraw, y: float, text: str, fnt: ImageFont.FreeTypeFont, fill) -> float:
    bbox = draw.textbbox((0, 0), text, font=fnt)
    w = bbox[2] - bbox[0]
    draw.text(((W - w) / 2 - bbox[0], y - bbox[1]), text, font=fnt, fill=fill)
    return y + (bbox[3] - bbox[1])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    tr = json.loads((ROOT / "和訳" / "兩京新記_和訳.json").read_text(encoding="utf-8"))
    ents = json.loads((ROOT / "解説" / "人物地名用語一覧.json").read_text(encoding="utf-8"))
    gis = json.loads((ROOT / "解説" / "GIS対応表.json").read_text(encoding="utf-8"))
    line_count = tr["stats"]["total_lines"]
    orig_chars = tr["stats"]["original_chars"]
    entity_count = ents["total"]
    gis_all = gis["summary"]["all"]
    assert line_count == 377 and entity_count == 328 and gis_all["total"] == 155, (line_count, entity_count, gis_all)

    f = pick_fonts()
    img = vertical_gradient((W, H), BG_TOP, BG_BOTTOM)
    draw = ImageDraw.Draw(img)
    draw.rectangle((22, 22, W - 22, H - 22), outline=GOLD, width=3)
    draw.rectangle((34, 34, W - 34, H - 34), outline=GOLD_LIGHT, width=1)

    y = 60
    y = center_text(draw, y, "唐・韋述『兩京新記』 和訳・解説", f["gothic_label"], GOLD_DARK)
    y += 6
    draw.line((W / 2 - 190, y + 8, W / 2 + 190, y + 8), fill=GOLD_LIGHT, width=1)

    y = 108
    tb = draw.textbbox((0, 0), "兩京新記", font=f["mincho_bold"])
    draw.text(((W - (tb[2] - tb[0])) / 2 - tb[0], y - tb[1]), "兩京新記", font=f["mincho_bold"], fill=INK)
    y = y + (tb[3] - tb[1]) + 24

    y = center_text(draw, y, "開元期、長安・朱雀街西の坊々と西市の記録 — 現存 巻第三残巻（正覺樓叢書本）", f["mincho_sub"], INK)
    y += 9
    y = center_text(draw, y, f"原文1行＝和訳1行　全{line_count}行・条50件（坊49・西市1）・詩3首・人物地名用語{entity_count}項目", f["gothic_small"], MUTED)

    badge_rows = [
        ["左：和訳本文（行クリックで原文・訳注）", "右：解説カード（概要・伝存・地理・制度・人物・用語・詩）"],
        [f"唐長安ミクロGIS対応 {gis_all['matched']}/{gis_all['total']}件", "底本：識典古籍「兩京新記」（正覺樓叢書本1881年重刊の翻刻）"],
    ]
    gap, bh, pad = 14, 44, 14
    rows_top, row_gap = 400, 12
    for r_i, row in enumerate(badge_rows):
        measured = []
        for label in row:
            bbox = draw.textbbox((0, 0), label, font=f["gothic_badge"])
            measured.append((bbox[2] - bbox[0], bbox[3] - bbox[1], bbox[0], bbox[1], label))
        total_w = sum(m[0] + 2 * pad for m in measured) + gap * (len(measured) - 1)
        bx = (W - total_w) / 2
        by = rows_top + r_i * (bh + row_gap)
        for bw, bh_text, offx, offy, label in measured:
            draw.rounded_rectangle((round(bx), by, round(bx + bw + 2 * pad), by + bh), bh // 2, fill=WHITE, outline=GOLD_LIGHT, width=1)
            draw.text((bx + pad - offx, by + (bh - bh_text) / 2 - offy), label, font=f["gothic_badge"], fill=GOLD_DARK)
            bx += bw + 2 * pad + gap

    y = 520
    y = center_text(draw, y, "https://aki-asahi.com/hobby/史書/両京新記/", f["gothic_url"], GOLD_DARK)
    y += 8
    center_text(draw, y, "底本：識典古籍「兩京新記」（正覺樓叢書本1881年重刊の翻刻）／対校：ctext正覺樓叢書本・国立公文書館『佚存叢書』画像", f["gothic_small"], MUTED)

    for cx, cy, dx, dy in ((48, 48, 1, 1), (W - 48, 48, -1, 1), (48, H - 48, 1, -1), (W - 48, H - 48, -1, -1)):
        draw.line((cx, cy, cx + 26 * dx, cy), fill=GOLD, width=2)
        draw.line((cx, cy, cx, cy + 26 * dy), fill=GOLD, width=2)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, format="PNG", optimize=True)
    print(f"OGP画像: {OUT}（{W}x{H}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
