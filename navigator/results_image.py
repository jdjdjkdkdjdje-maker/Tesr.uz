"""Natijalarni chiroyli rasm (Pillow) ko'rinishida chiqarish."""
from __future__ import annotations

import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .quiz import TestSummary

BG = (16, 20, 46)
CARD = (28, 34, 68)
GREEN = (76, 217, 100)
RED = (255, 99, 99)
YELLOW = (255, 205, 60)
BLUE = (90, 170, 255)
TEXT = (240, 244, 255)
MUTED = (150, 160, 200)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # eski Pillow
        return ImageFont.load_default()


def _bar(d: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, pct: int, color) -> None:
    d.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=(50, 58, 100))
    fw = max(h, int(w * max(0, min(100, pct)) / 100))
    d.rounded_rectangle((x, y, x + fw, y + h), radius=h // 2, fill=color)


def make_result_card(s: TestSummary, out_dir: str | Path | None = None) -> Path:
    """Test natijasi kartasini PNG ko'rinishida chizadi va yo'lini qaytaradi."""
    topics = s.by_topic[:6]
    width = 780
    height = 300 + 54 * len(topics) + (60 if not topics else 0)
    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)

    f_title = _font(34)
    f_big = _font(72)
    f_h = _font(22)
    f_b = _font(20)
    f_s = _font(17)

    # sarlavha
    d.rounded_rectangle((20, 18, width - 20, 96), radius=16, fill=CARD)
    d.text((44, 36), "ZUKKO SINOV — NATIJA", font=f_title, fill=YELLOW)
    sub = s.label or (f"{s.subject or ''} › {s.topic or 'Aralash'}" if s.kind == "normal"
                      else "Xatolar ustida ishlash")
    d.text((44, 74), sub[:70], font=f_s, fill=MUTED)

    # foiz
    d.rounded_rectangle((20, 112, 250, 268), radius=16, fill=CARD)
    pct_color = GREEN if s.percent >= 70 else YELLOW if s.percent >= 50 else RED
    pct_text = f"{s.percent}%"
    tb = d.textbbox((0, 0), pct_text, font=f_big)
    d.text(((230 - (tb[2] - tb[0])) / 2, 130), pct_text, font=f_big, fill=pct_color)
    d.text((60, 226), "natija", font=f_s, fill=MUTED)

    # statistika
    d.rounded_rectangle((266, 112, width - 20, 268), radius=16, fill=CARD)
    lines = [
        (f"✅ To'g'ri: {s.correct}", GREEN),
        (f"❌ Noto'g'ri: {s.wrong}", RED),
        (f"⭐ Ball: {s.score}", YELLOW),
        (f"🏅 Umumiy: {s.user_total_score}", BLUE),
        (f"✨ XP: {s.user_xp}  ·  📈 Daraja {s.user_level}", TEXT),
        (f"⏱ {s.duration_sec // 60} daq {s.duration_sec % 60} sec", MUTED),
    ]
    y = 126
    for text, color in lines:
        d.text((290, y), text, font=f_b, fill=color)
        y += 24

    # mavzular bo'yicha
    y = 290
    d.text((30, y - 34), "Mavzular bo'yicha:", font=f_h, fill=TEXT)
    if not topics:
        d.text((30, y), "—", font=f_b, fill=MUTED)
    for name, ok, n in topics:
        pct = round(100 * ok / n) if n else 0
        color = GREEN if pct >= 80 else YELLOW if pct >= 50 else RED
        d.text((30, y + 2), name[:34], font=f_s, fill=TEXT)
        d.text((width - 90, y + 2), f"{ok}/{n}", font=f_s, fill=MUTED)
        _bar(d, 30, y + 28, width - 140, 14, pct, color)
        y += 54

    directory = Path(out_dir) if out_dir else Path(tempfile.mkdtemp(prefix="zukko_"))
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"result_{s.test_id}.png"
    img.save(path, "PNG")
    return path
