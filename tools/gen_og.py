#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""딱말해 OG 이미지(1200x630) 생성 — public/og-image.png"""
from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "public", "og-image.png")
FONT_PATH = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"

W, H = 1200, 630
NAVY = (30, 42, 90)
INDIGO = (47, 73, 201)
INDIGO_SOFT = (238, 242, 255)
TEXT = (23, 32, 58)
MUTED = (91, 100, 120)
LINE = (226, 230, 240)


def F(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size)


def rounded(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def main():
    img = Image.new("RGB", (W, H), (246, 247, 251))
    d = ImageDraw.Draw(img)

    # 위 → 아래 옅은 그라데이션
    for y in range(H):
        t = y / (H - 1)
        c = (
            int(255 - 10 * t),
            int(255 - 9 * t),
            int(255 - 5 * t),
        )
        d.line([(0, y), (W, y)], fill=c)

    # 상단 브랜드
    rounded(d, (64, 56, 190, 108), 14, fill=NAVY)
    d.text((82, 64), "딱말해", font=F(29), fill=(255, 255, 255), stroke_width=1, stroke_fill=(255, 255, 255))
    d.text((208, 69), "해지·거절 문장 조립기", font=F(22), fill=MUTED)

    # 헤드라인
    d.text((64, 158), "해지·거절 문장,", font=F(82), fill=TEXT, stroke_width=2, stroke_fill=TEXT)
    d.text((64, 258), "상황 고르고 복사만 하세요.", font=F(70), fill=NAVY, stroke_width=2, stroke_fill=NAVY)

    # 서브
    d.text((68, 372), "무료체험 해지 · 자동결제 취소 · 7일 환불 · 수신거부 · 정중한 거절", font=F(27), fill=MUTED)

    # 샘플 말풍선 3개
    bubbles = [
        ("무료체험 끝나기 전에 해지 처리 부탁드립니다.", INDIGO_SOFT, INDIGO),
        ("광고성 문자는 받지 않습니다. 수신거부 부탁드립니다.", (255, 255, 255), TEXT),
        ("이번 미팅은 일정상 참석이 어렵습니다. 양해 부탁드립니다.", (255, 255, 255), TEXT),
    ]
    y = 428
    for text, bg, fg in bubbles:
        w = d.textlength(text, font=F(22)) + 34
        rounded(d, (64, y, 64 + w, y + 44), 22, fill=bg, outline=LINE, width=1)
        d.text((81, y + 9), text, font=F(22), fill=fg)
        y += 54

    # 오른쪽 하단 도메인
    d.text((W - 64, H - 62), "say.1yeol.com", font=F(30), fill=INDIGO, anchor="ra", stroke_width=1, stroke_fill=INDIGO)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT, "PNG", optimize=True)
    print("saved", OUT, img.size)


if __name__ == "__main__":
    main()
