"""🌍🧮🌎🏺🧪⚛️🧬💻🇺🇿📜🧠 Fan bo'limlari (6–16-bo'limlar).

Har bir tugma tegishli fan mavzulariga olib boradi va mavjud test
oqimini (mavzu → daraja → test) ishlatadi.
"""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from .. import keyboards as kb
from .. import texts
from ..handlers import _user
from ..quiz import QuizService

router = Router(name="subjects")


def _subject_view(quiz: QuizService, subject: dict) -> tuple[str, InlineKeyboardMarkup]:
    topics = quiz.topics(subject["id"])
    lines = [f"{subject['emoji']} <b>{texts.e(subject['name'])}</b>", "", "📖 Mavzuni tanlang:"]
    return "\n".join(lines), kb.topics_kb(subject["id"], topics)


async def open_subject(message: Message, quiz: QuizService, name: str) -> None:
    subject = quiz.subject_by_name(name)
    if not subject:
        await message.answer(
            f"ℹ️ <b>{texts.e(name)}</b> fan hozircha bazada yo'q.\n\n"
            "Admin panel orqali fan va savollar qo'shilganda bu bo'lim avtomatik ishlaydi.",
            reply_markup=kb.main_menu(),
        )
        return
    text, markup = _subject_view(quiz, subject)
    await message.answer(text, reply_markup=markup)


for _btn, _name in texts.SUBJECT_BUTTONS:
    # Har bir tugma uchun alohida handler (nom barqaror ushlanadi)
    async def _handler(message: Message, quiz: QuizService, _n: str = _name) -> None:
        _user(message, quiz)
        await open_subject(message, quiz, _n)

    router.message.register(_handler, F.text == _btn)


# ---------------------------------------------------------------- kategoriyalar
@router.message(F.text.in_([b for b, _ in texts.CATEGORY_BUTTONS]))
async def btn_category(message: Message, quiz: QuizService):
    """📐 Aniq fanlar / 🌿 Tabiat / 📖 Til / 🏛 Ijtimoiy / 🧠 Mantiq — kategoriya ichi."""
    _user(message, quiz)
    cat = next((c for b, c in texts.CATEGORY_BUTTONS if b == message.text), None)
    if not cat:
        await message.answer(texts.welcome(message.from_user.first_name or ""),
                             reply_markup=kb.main_menu())
        return
    from ..content.catalog import CATEGORIES, subjects_by_category
    title = next((f"{e} {t}" for k, e, t in CATEGORIES if k == cat), cat)
    subs = subjects_by_category(cat)
    # Bazada mavjud fanlarni qcount bilan
    known = {s["name"]: s for s in quiz.subjects()}
    rows = []
    for s in subs:
        if s["name"] in known:
            rows.append(known[s["name"]])
    if not rows:
        await message.answer(f"<b>{title}</b>\n\nHozircha bu kategoriyada fanlar yo'q.",
                             reply_markup=kb.main_menu())
        return
    lines = [f"<b>{title}</b>", "", "Fanni tanlang:"]
    await message.answer("\n".join(lines), reply_markup=kb.subjects_kb(rows))


@router.message(F.text == texts.BTN_LANG)
async def btn_lang(message: Message, quiz: QuizService):
    """🇺🇿 Ona tili va adabiyot — ikki fan bitta bo'limda."""
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    _user(message, quiz)
    names = ["Ona tili", "Adabiyot"]
    b = InlineKeyboardBuilder()
    found = False
    for n in names:
        s = quiz.subject_by_name(n)
        if s:
            found = True
            b.button(text=f"{s['emoji']} {s['name']}", callback_data=kb.SubjectCb(subject_id=s["id"]))
    if not found:
        await message.answer("ℹ️ Ona tili va Adabiyot fanlari hozircha bazada yo'q.",
                             reply_markup=kb.main_menu())
        return
    b.adjust(1)
    b.button(text=texts.BTN_HOME, callback_data=kb.MenuCb(action="home").pack())
    await message.answer("🇺🇿 <b>Ona tili va adabiyot</b>\n\nFanni tanlang:", reply_markup=b.as_markup())
