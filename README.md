# ZUKKO SINOV — Telegram ta'lim boti

**Tesr.uz** — maktab o'quvchilari, abituriyentlar va talabalar uchun ta'lim platformasi.

## Tuzilish

```
bot.py                 # Ishga tushiruvchi (python bot.py)
requirements.txt       # Bog'liqliklar
navigator/
  __main__.py          # build(), main(), run_forever()
  config.py            # O'yin qoidalari, ABIT, yutuqlar, Config
  db.py                # SQLite + migratsiya (eski baza saqlanadi)
  handlers.py          # Asosiy test oqimi
  quiz.py              # Test / ball / XP / yutuqlar biznes-logikasi
  texts.py, keyboards.py
  effects.py, fireworks.py, results_image.py, diagnostics.py
  content/
    catalog.py         # Fanlar katalogi + seed / import
    generators.py      # Savol generatorlari (matematika, geo, en, mantiq)
    questions/*.json   # Tarix/Adabiyot/Ona tili/Informatika savollari
  sections/
    school.py, abit.py, uni.py, materials.py,
    subjects.py, social.py, admin.py
tests/                 # pytest
```

## Ishga tushirish

```bash
pip install -r requirements.txt
echo "BOT_TOKEN=..." > .env
python bot.py
```

## Render (Web Service)

- **Start Command:** `python bot.py`
- **Environment:** `BOT_TOKEN` (majburiy), `ADMIN_IDS`, `DB_PATH` (ixtiyoriy)
- PORT berilsa — `/` da health-check `OK` javob beradi

## Migratsiya

Eski `data/navigator.db` avtomatik ravishda qo'shimcha ustun/jadvallar bilan
yangilanadi (`ALTER TABLE` / `CREATE TABLE IF NOT EXISTS`). Foydalanuvchilar,
ballar va test tarixi **saqlanadi**.

## Testlar

```bash
pip install pytest
python -m pytest tests/ -q
```

## Xavfsizlik

- Bot tokeni koddagi `TOKEN` sifatida saqlanmaydi — faqat `.env` / Render env.
- `.env` gitga kirmaydi.
