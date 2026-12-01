"""Bot konfiguratsiyasi (.env yoki muhit o'zgaruvchilaridan) va o'yin qoidalari."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

try:  # python-dotenv ixtiyoriy
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

# Ballar va test hajmi qat'iy belgilangan — server tomonda o'zgarmas qoidalar.
POINTS_PER_CORRECT = 10
POINTS_PER_WRONG = 0
XP_PER_CORRECT = 10          # to'g'ri javob uchun XP (ball bilan birga o'sadi)
QUESTIONS_PER_TEST = 30
MIN_TEST_QUESTIONS = 10      # kamida shuncha savol bo'lsa test boshlanadi
OPTION_LETTERS = "ABCDEF"

# Daraja tizimi: har LEVEL_XP XP = +1 daraja (quiz.level_of)
LEVEL_XP = 500
ACHIEVEMENT_XP = 50         # yutuq ochilganda standart XP (xavfsizlik qiymati)
DAILY_BONUS_XP = 30         # kunlik vazifa uchun bonus XP

# Telegram Bot API "message effect" — 🎉 (faqat shaxsiy chatlarda ishlaydi)
DEFAULT_PARTY_EFFECT_ID = "5046509860389126442"


def _csv(value: str | None) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


# ---------------------------------------------------------------- kunlik vazifalar
# (kalit, ko'rsatiladigan matn, maqsad soni)
DAILY_TASKS: list[tuple[str, str, int]] = [
    ("answer10", "10 ta javob berish", 10),
    ("correct5", "5 ta to'g'ri javob", 5),
    ("test1", "1 ta testni yakunlash", 1),
]

# ---------------------------------------------------------------- yutuqlar
# check_achievements "desc" kalitini o'qiydi; DBda ustun "description"
ACHIEVEMENTS: list[dict] = [
    {"key": "first_test", "name": "Birinchi test", "emoji": "🎯",
     "desc": "Birinchi testni yakunlang", "xp": 20},
    {"key": "tests_10", "name": "10 ta test", "emoji": "📝",
     "desc": "10 ta testni yakunlang", "xp": 50},
    {"key": "tests_50", "name": "50 ta test", "emoji": "📚",
     "desc": "50 ta testni yakunlang", "xp": 150},
    {"key": "perfect", "name": "Mukammal natija", "emoji": "💯",
     "desc": "Barcha savollarga to'g'ri javob bering", "xp": 100},
    {"key": "score_500", "name": "500 ball", "emoji": "⭐",
     "desc": "500 umumiy ball to'plang", "xp": 50},
    {"key": "score_1000", "name": "1000 ball", "emoji": "🌟",
     "desc": "1000 umumiy ball to'plang", "xp": 100},
    {"key": "streak_3", "name": "3 kun streak", "emoji": "🔥",
     "desc": "3 kun ketma-ket test ishlang", "xp": 60},
    {"key": "abit_done", "name": "Abituriyent sinovi", "emoji": "🎓",
     "desc": "Abituriyentlik sinov testini yakunlang", "xp": 80},
    {"key": "daily_all", "name": "Kunlik barchasi", "emoji": "📅",
     "desc": "Barcha kunlik vazifalarni bajarib, bonusni oling", "xp": 70},
]

# ---------------------------------------------------------------- abituriyentlar
# Fan majmualari: 3 ta fan, nomi SUBJECT_BUTTONS / CATALOG bilan mos bo'lishi shart
ABIT_COMBOS: list[dict] = [
    {"key": "engineer", "name": "Muhandislik yo'nalishi",
     "subjects": ["Matematika", "Fizika", "Ingliz tili"]},
    {"key": "it", "name": "IT va kompyuter injiniringi",
     "subjects": ["Matematika", "Informatika", "Ingliz tili"]},
    {"key": "medical", "name": "Tibbiyot yo'nalishi",
     "subjects": ["Biologiya", "Kimyo", "Fizika"]},
    {"key": "humanities", "name": "Gumanitar yo'nalish",
     "subjects": ["Ona tili", "Tarix", "Ingliz tili"]},
    {"key": "law", "name": "Huquq yo'nalishi",
     "subjects": ["Huquq", "Ona tili", "Tarix"]},
    {"key": "economics", "name": "Iqtisodiyot yo'nalishi",
     "subjects": ["Matematika", "Ingliz tili", "Ona tili"]},
]

# Sinov testi hajmi → umumiy vaqt (soniya). O'rtacha 1 daqiqa/savol.
ABIT_SIZES: dict[int, int] = {
    30: 30 * 60,
    60: 60 * 60,
    90: 90 * 60,
}

# ---------------------------------------------------------------- sinf → fanlar
# Faqat bazada mavjud fanlar ko'rsatiladi (qolganlari admin tomonidan qo'shiladi)
CLASS_SUBJECTS: dict[int, list[str]] = {
    1: ["Ona tili", "Matematika", "Ingliz tili"],
    2: ["Ona tili", "Matematika", "Ingliz tili"],
    3: ["Ona tili", "Matematika", "Ingliz tili"],
    4: ["Ona tili", "Matematika", "Ingliz tili", "Tarix"],
    5: ["Ona tili", "Matematika", "Ingliz tili", "Tarix", "Biologiya", "Informatika"],
    6: ["Ona tili", "Matematika", "Ingliz tili", "Tarix", "Geografiya", "Biologiya"],
    7: ["Ona tili", "Matematika", "Ingliz tili", "Tarix", "Fizika", "Biologiya"],
    8: ["Ona tili", "Matematika", "Ingliz tili", "Tarix", "Fizika", "Kimyo", "Biologiya"],
    9: ["Ona tili", "Matematika", "Ingliz tili", "Tarix", "Geografiya", "Fizika",
        "Kimyo", "Biologiya"],
    10: ["Ona tili", "Matematika", "Ingliz tili", "Tarix", "Fizika", "Kimyo",
         "Biologiya", "Huquq"],
    11: ["Ona tili", "Matematika", "Ingliz tili", "Tarix", "Fizika", "Kimyo",
         "Biologiya", "Huquq"],
}


@dataclass
class Config:
    bot_token: str = ""
    db_path: str = "data/navigator.db"
    admin_ids: set[int] = field(default_factory=set)
    sticker_set: str = ""
    sticker_ids: list[str] = field(default_factory=list)
    gif_sources: list[str] = field(default_factory=list)
    effect_id: str | None = DEFAULT_PARTY_EFFECT_ID

    @classmethod
    def from_env(cls) -> "Config":
        effect = os.getenv("CELEBRATION_EFFECT_ID", DEFAULT_PARTY_EFFECT_ID).strip()
        return cls(
            bot_token=os.getenv("BOT_TOKEN", "").strip(),
            db_path=os.getenv("DB_PATH", "data/navigator.db").strip(),
            admin_ids={int(x) for x in _csv(os.getenv("ADMIN_IDS")) if x.lstrip("-").isdigit()},
            sticker_set=os.getenv("CELEBRATION_STICKER_SET", "").strip(),
            sticker_ids=_csv(os.getenv("CELEBRATION_STICKERS")),
            gif_sources=_csv(os.getenv("CELEBRATION_GIFS")),
            effect_id=None if effect in ("", "0") else effect,
        )
