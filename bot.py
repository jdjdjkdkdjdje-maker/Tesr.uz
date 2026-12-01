"""ZUKKO SINOV — bosh ishga tushiruvchi fayl.

Render Start Command: ``python bot.py``
Alternativ: ``python -m navigator``

Token GitHub'ga YOZILMAYDI — .env (BOT_TOKEN) yoki Render Environment bilan beriladi.
"""
from navigator.__main__ import run_forever

if __name__ == "__main__":
    run_forever()
