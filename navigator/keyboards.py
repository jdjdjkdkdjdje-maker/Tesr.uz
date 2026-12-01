from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from . import texts
from .config import ABIT_SIZES, OPTION_LETTERS
from .content.catalog import LEVELS


class SubjectCb(CallbackData, prefix="s"):
    subject_id: int


class TopicCb(CallbackData, prefix="t"):
    subject_id: int
    topic_id: int  # 0 = aralash


class LevelCb(CallbackData, prefix="l"):
    subject_id: int
    topic_id: int
    level: int


class AnswerCb(CallbackData, prefix="a"):
    test_id: int
    pos: int
    opt: int


class NextCb(CallbackData, prefix="n"):
    test_id: int


class ActiveCb(CallbackData, prefix="act"):
    action: str  # cont | drop
    test_id: int


class FillCb(CallbackData, prefix="f"):
    action: str  # gen | import
    subject_id: int
    topic_id: int
    level: int


class MistakesCb(CallbackData, prefix="m"):
    action: str  # start


class MenuCb(CallbackData, prefix="menu"):
    action: str  # subjects | mistakes | home


# ---------------------------------------------------------------- yangi CallbackData
class ClassCb(CallbackData, prefix="cls"):
    class_no: int


class SchoolSubjectCb(CallbackData, prefix="ss"):
    class_no: int
    subject_id: int


class AbitStepCb(CallbackData, prefix="abit"):
    action: str  # menu | mandatory | rating


class AbitComboCb(CallbackData, prefix="ac"):
    key: str


class AbitLevelCb(CallbackData, prefix="al"):
    key: str
    level: int


class AbitSizeCb(CallbackData, prefix="asz"):
    key: str
    level: int
    size: int


class UniListCb(CallbackData, prefix="ul"):
    kind: str  # u | i | a | all


class UniCb(CallbackData, prefix="uni"):
    uni_id: int


class DirCb(CallbackData, prefix="dir"):
    dir_id: int


class PageCb(CallbackData, prefix="pg"):
    what: str  # uni
    kind: str
    page: int


class ClaimCb(CallbackData, prefix="claim"):
    task: str


class SetClassCb(CallbackData, prefix="setc"):
    class_no: int


class SetGoalCb(CallbackData, prefix="setg"):
    goal: str


class AdminCb(CallbackData, prefix="adm"):
    action: str
    data: int = 0


class AdminLevelCb(CallbackData, prefix="adml"):
    level: int


class CategoryCb(CallbackData, prefix="cat"):
    category: str


class SubjectNameCb(CallbackData, prefix="snm"):
    name: str  # fan nomi (bazadagi nom bilan bir xil)


# ---------------------------------------------------------------- ReplyKeyboard
def main_menu() -> ReplyKeyboardMarkup:
    """Asosiy menyu — kategoriyalar va bo'limlar, mobilda ixcham."""
    kb = [
        [texts.BTN_START_TEST],
        [texts.BTN_SCHOOL, texts.BTN_ABIT],
        [texts.BTN_UNI, texts.BTN_MATERIALS],
        # Fanlar kategoriyalarda (5 qator — telefon uchun qulay)
        [texts.BTN_CAT_STEM, texts.BTN_CAT_NATURE],
        [texts.BTN_CAT_LANG, texts.BTN_CAT_SOCIAL],
        [texts.BTN_CAT_LOGIC],
        [texts.BTN_RATING, texts.BTN_RESULTS],
        [texts.BTN_DAILY, texts.BTN_BONUS],
        [texts.BTN_MISTAKES, texts.BTN_PROFILE],
        [texts.BTN_HISTORY, texts.BTN_HELP],
    ]
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t) for t in row] for row in kb],
        resize_keyboard=True,
        input_field_placeholder="Bo'limni tanlang…",
    )


def category_subjects_kb(category: str) -> InlineKeyboardMarkup:
    """Bir kategoriyadagi fanlar (inline-kartochkalar)."""
    from .content.catalog import CATEGORIES, subjects_by_category

    b = InlineKeyboardBuilder()
    for s in subjects_by_category(category):
        b.button(text=f"{s['emoji']} {s['name']}",
                 callback_data=SubjectNameCb(name=s["name"]))
    b.button(text="🔙 Kategoriyalar", callback_data=MenuCb(action="categories").pack())
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(1, 2, 1)
    return b.as_markup()


def categories_kb() -> InlineKeyboardMarkup:
    """Barcha fan kategoriyalari."""
    from .content.catalog import CATEGORIES

    b = InlineKeyboardBuilder()
    for key, emoji, title in CATEGORIES:
        b.button(text=f"{emoji} {title}", callback_data=CategoryCb(category=key))
    b.button(text="📚 Barcha fanlar", callback_data=MenuCb(action="subjects").pack())
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(1, 2, 1)
    return b.as_markup()


def home_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())]])


# ---------------------------------------------------------------- test oqimi (eski)
def subjects_kb(subjects: list[dict]) -> InlineKeyboardMarkup:
    """Barcha fanlar — kategoriya sarlavhalari bilan (mobil uchun tartibli)."""
    from .content.catalog import CATEGORIES

    name_to_cat = {}
    try:
        from .content.catalog import CATALOG
        for s in CATALOG:
            name_to_cat[s["name"]] = s.get("category", "stem")
    except Exception:  # noqa: BLE001
        pass

    b = InlineKeyboardBuilder()
    by_cat: dict[str, list[dict]] = {}
    for s in subjects:
        cat = name_to_cat.get(s["name"], "other")
        by_cat.setdefault(cat, []).append(s)

    # Avval kategoriyalarga tartiblangan holda, keyin "other"
    order = [c[0] for c in CATEGORIES] + ["other"]
    cat_titles = {c[0]: f"{c[1]} {c[2]}" for c in CATEGORIES}
    cat_titles["other"] = "📚 Boshqa fanlar"

    for cat in order:
        rows = by_cat.get(cat)
        if not rows:
            continue
        b.button(text=f"— {cat_titles.get(cat, cat)} —",
                 callback_data=CategoryCb(category=cat))
        for s in rows:
            b.button(text=f"{s['emoji']} {s['name']} ({s['qcount']})",
                     callback_data=SubjectCb(subject_id=s["id"]))
    b.button(text="🗂 Kategoriyalar", callback_data=MenuCb(action="categories").pack())
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(1)
    return b.as_markup()


def topics_kb(subject_id: int, topics: list[dict]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for t in topics:
        b.button(text=f"📖 {t['name']} ({t['qcount']})", callback_data=TopicCb(subject_id=subject_id, topic_id=t["id"]))
    if len(topics) > 1:
        b.button(text="🎲 Aralash (barcha mavzular)", callback_data=TopicCb(subject_id=subject_id, topic_id=0))
    b.button(text="🔙 Fanlar", callback_data=MenuCb(action="subjects"))
    b.adjust(1)
    return b.as_markup()


def levels_kb(subject_id: int, topic_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for lvl, name in LEVELS.items():
        b.button(text=name, callback_data=LevelCb(subject_id=subject_id, topic_id=topic_id, level=lvl))
    b.button(text="🔙 Mavzular", callback_data=SubjectCb(subject_id=subject_id))
    b.adjust(3, 1)
    return b.as_markup()


def answers_kb(test_id: int, pos: int, n_options: int) -> InlineKeyboardMarkup:
    row = [InlineKeyboardButton(text=OPTION_LETTERS[i], callback_data=AnswerCb(test_id=test_id, pos=pos, opt=i).pack())
           for i in range(n_options)]
    return InlineKeyboardMarkup(inline_keyboard=[row])


def next_kb(test_id: int, is_last: bool = False) -> InlineKeyboardMarkup:
    text = "🏁 Natijani ko'rish" if is_last else "➡️ Keyingi savol"
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text,
                                                                       callback_data=NextCb(test_id=test_id).pack())]])


def active_test_kb(test_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="▶️ Davom ettirish", callback_data=ActiveCb(action="cont", test_id=test_id).pack())],
        [InlineKeyboardButton(text="🗑 Yakunlamasdan bekor qilish",
                              callback_data=ActiveCb(action="drop", test_id=test_id).pack())],
    ])


def not_enough_kb(subject_id: int, topic_id: int, level: int, can_generate: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if can_generate:
        b.button(text="🤖 Yangi savollar yaratish",
                 callback_data=FillCb(action="gen", subject_id=subject_id, topic_id=topic_id, level=level))
    b.button(text="📥 Bazani to'ldirish",
             callback_data=FillCb(action="import", subject_id=subject_id, topic_id=topic_id, level=level))
    b.button(text="🔙 Boshqa daraja", callback_data=TopicCb(subject_id=subject_id, topic_id=topic_id))
    b.button(text="🔙 Boshqa mavzu", callback_data=SubjectCb(subject_id=subject_id))
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(1)
    return b.as_markup()


def after_summary_kb(has_mistakes: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📝 Yangi test", callback_data=MenuCb(action="subjects"))
    if has_mistakes:
        b.button(text="🔁 Xatolarim ustida ishlash", callback_data=MenuCb(action="mistakes"))
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(1)
    return b.as_markup()


def mistakes_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="▶️ Xatolarni qayta ishlash", callback_data=MistakesCb(action="start"))
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    return b.as_markup()


# ---------------------------------------------------------------- maktab
def classes_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for c in range(1, 12):
        b.button(text=f"{c}-sinf", callback_data=ClassCb(class_no=c))
    b.adjust(4)
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(4, 1)
    return b.as_markup()


def school_subjects_kb(class_no: int, subjects: list[dict]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for s in subjects:
        b.button(text=f"{s['emoji']} {s['name']} ({s['qcount']})",
                 callback_data=SchoolSubjectCb(class_no=class_no, subject_id=s["id"]))
    b.button(text="🔙 Sinf tanlash", callback_data=MenuCb(action="school").pack())
    b.adjust(1)
    return b.as_markup()


# ---------------------------------------------------------------- abituriyentlar
def abit_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Majburiy fanlar", callback_data=AbitStepCb(action="mandatory").pack())],
        [InlineKeyboardButton(text="📚 Fan majmuasini tanlash", callback_data=AbitStepCb(action="combos").pack())],
        [InlineKeyboardButton(text="⏱ Sinov testi (30/60/90)", callback_data=AbitStepCb(action="sizes").pack())],
        [InlineKeyboardButton(text="🏆 Abituriyent reytingi", callback_data=AbitStepCb(action="rating").pack())],
        [InlineKeyboardButton(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())],
    ])


def abit_combos_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    from .config import ABIT_COMBOS
    for c in ABIT_COMBOS:
        b.button(text=f"🎯 {c['name']}", callback_data=AbitComboCb(key=c["key"]))
    b.button(text="🔙 Abituriyentlar", callback_data=AbitStepCb(action="menu").pack())
    b.adjust(1)
    return b.as_markup()


def abit_levels_kb(key: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for lvl, name in LEVELS.items():
        b.button(text=name, callback_data=AbitLevelCb(key=key, level=lvl))
    b.button(text="🔙 Majmua tanlash", callback_data=AbitStepCb(action="combos").pack())
    b.adjust(3, 1)
    return b.as_markup()


def abit_sizes_kb(key: str, level: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for size, sec in ABIT_SIZES.items():
        b.button(text=f"📝 {size} savol · {sec // 60} daq",
                 callback_data=AbitSizeCb(key=key, level=level, size=size))
    b.button(text="🔙 Daraja tanlash", callback_data=AbitLevelCb(key=key, level=level).pack())
    b.adjust(1)
    return b.as_markup()


# ---------------------------------------------------------------- universitetlar
def uni_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏛 Universitetlar", callback_data=UniListCb(kind="u").pack())],
        [InlineKeyboardButton(text="🏗 Institutlar", callback_data=UniListCb(kind="i").pack())],
        [InlineKeyboardButton(text="📚 Barchasi", callback_data=UniListCb(kind="all").pack())],
        [InlineKeyboardButton(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())],
    ])


def uni_list_kb(kind: str, rows: list[dict], page: int = 0, per_page: int = 8) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    total_pages = max(1, (len(rows) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    for u in rows[page * per_page:(page + 1) * per_page]:
        b.button(text=f"{u['name']} ({u['dcount']})",
                 callback_data=UniCb(uni_id=u["id"]))
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=PageCb(what="uni", kind=kind, page=page - 1).pack()))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=PageCb(what="uni", kind=kind, page=page + 1).pack()))
    if nav:
        b.row(*nav)
    b.button(text="🔙 Bo'lim", callback_data=MenuCb(action="uni").pack())
    b.adjust(1)
    return b.as_markup()


def uni_detail_kb(uni_id: int, has_dirs: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if has_dirs:
        b.button(text="📚 Yo'nalishlar", callback_data=UniCb(uni_id=uni_id))  # uni sahifasida ro'yxat
    b.button(text="🔙 Ro'yxat", callback_data=UniListCb(kind="all").pack())
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(1)
    return b.as_markup()


def dir_list_kb(uni_id: int, dirs: list[dict]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for d in dirs:
        b.button(text=f"📚 {d['name']}", callback_data=DirCb(dir_id=d["id"]))
    b.button(text="🔙 Universitet", callback_data=UniCb(uni_id=uni_id).pack())
    b.adjust(1)
    return b.as_markup()


def dir_detail_kb(dir_id: int, uni_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔙 Yo'nalishlar", callback_data=UniCb(uni_id=uni_id).pack())
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(1)
    return b.as_markup()


# ---------------------------------------------------------------- darsliklar
def materials_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for c in range(1, 12):
        b.button(text=f"{c}-sinf", callback_data=ClassCb(class_no=100 + c))  # 101..111 = darsliklar
    b.adjust(4)
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(4, 1)
    return b.as_markup()


# ---------------------------------------------------------------- reyting / natija / kunlik / bonus
def results_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📈 Grafikni yangilash", callback_data=MenuCb(action="results").pack())],
        [InlineKeyboardButton(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())],
    ])


def daily_kb(progress: dict[str, tuple[int, int]], claimed: set[str]) -> InlineKeyboardMarkup:
    from .config import DAILY_TASKS
    titles = {k: m for k, m, _ in DAILY_TASKS}
    b = InlineKeyboardBuilder()
    for key, (cur, target) in progress.items():
        title = titles.get(key, key)
        if key in claimed:
            b.button(text=f"✅ {title}", callback_data=ClaimCb(task=key))  # allaqachon olingan
        elif cur >= target:
            b.button(text=f"🎁 Bonusni olish: {title}", callback_data=ClaimCb(task=key))
        else:
            b.button(text=f"⬜ {title} ({cur}/{target})", callback_data=ClaimCb(task=key))
    b.button(text="🔄 Yangilash", callback_data=MenuCb(action="daily").pack())
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(1)
    return b.as_markup()


def bonus_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data=MenuCb(action="bonus").pack())],
        [InlineKeyboardButton(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())],
    ])


def profile_kb(p: dict) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🏫 Sinfni tanlash", callback_data=MenuCb(action="setclass"))
    b.button(text="🎯 Maqsadni tanlash", callback_data=MenuCb(action="setgoal"))
    b.button(text=texts.BTN_HISTORY, callback_data=MenuCb(action="history"))
    b.button(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())
    b.adjust(2, 2)
    return b.as_markup()


def setclass_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for c in range(1, 12):
        b.button(text=str(c), callback_data=SetClassCb(class_no=c))
    b.adjust(6, 5, 1)
    return b.as_markup()


GOALS = ["Maktabni a'lo bitirish", "Oliy ta'limga kirish", "Fan olimpiadasi", "Kunlik bilimni oshirish"]


def setgoal_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for g in GOALS:
        b.button(text=g, callback_data=SetGoalCb(goal=g))
    b.adjust(1)
    return b.as_markup()


# ---------------------------------------------------------------- admin
def admin_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Yangi savol", callback_data=AdminCb(action="addq").pack()),
         InlineKeyboardButton(text="🗑 Savol o'chirish", callback_data=AdminCb(action="delq").pack())],
        [InlineKeyboardButton(text="📡 Ommaviy xabar", callback_data=AdminCb(action="broadcast").pack()),
         InlineKeyboardButton(text="🚫 Bloklash", callback_data=AdminCb(action="block").pack())],
        [InlineKeyboardButton(text="🏫 Universitetlar", callback_data=AdminCb(action="unis").pack()),
         InlineKeyboardButton(text="➕ Universitet", callback_data=AdminCb(action="adduni").pack())],
        [InlineKeyboardButton(text="📈 Statistika", callback_data=AdminCb(action="stats").pack())],
        [InlineKeyboardButton(text=texts.BTN_HOME, callback_data=MenuCb(action="home").pack())],
    ])
