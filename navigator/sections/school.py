"""📚 Maktab fanlari (1–11-sinf) va 📖 darsliklar bo'limi."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import texts
from ..config import CLASS_SUBJECTS
from ..handlers import _edit_or_send, _user
from ..quiz import QuizService

router = Router(name="school")


@router.message(F.text == texts.BTN_SCHOOL)
async def btn_school(message: Message, quiz: QuizService):
    _user(message, quiz)
    await message.answer(texts.SCHOOL_INTRO, reply_markup=kb.classes_kb())


@router.callback_query(kb.MenuCb.filter(F.action == "school"))
async def cb_school_home(cb: CallbackQuery, quiz: QuizService):
    _user(cb, quiz)
    await cb.answer()
    await _edit_or_send(cb, texts.SCHOOL_INTRO, kb.classes_kb())


@router.callback_query(kb.ClassCb.filter())
async def cb_class(cb: CallbackQuery, callback_data: kb.ClassCb, quiz: QuizService):
    _user(cb, quiz)
    c = callback_data.class_no
    await cb.answer()
    if c > 100:  # darsliklar (101..111)
        await _edit_or_send(cb, texts.materials_text(c - 100), kb.materials_kb())
        return
    names = CLASS_SUBJECTS.get(c, [])
    all_subjects = {s["name"]: s for s in quiz.subjects()}
    subjects = [all_subjects[n] for n in names if n in all_subjects]
    if not subjects:
        await _edit_or_send(cb, f"🏫 <b>{c}-sinf</b> uchun fanlar hozircha mavjud emas.", kb.classes_kb())
        return
    await _edit_or_send(cb, texts.school_class_text(c, subjects), kb.school_subjects_kb(c, subjects))


@router.callback_query(kb.SchoolSubjectCb.filter())
async def cb_school_subject(cb: CallbackQuery, callback_data: kb.SchoolSubjectCb, quiz: QuizService):
    _user(cb, quiz)
    s = quiz.subject(callback_data.subject_id)
    if not s:
        await cb.answer("Fan topilmadi", show_alert=True)
        return
    await cb.answer()
    await _edit_or_send(
        cb,
        f"🏫 {callback_data.class_no}-sinf › {s['emoji']} <b>{texts.e(s['name'])}</b>\n\n📖 Mavzuni tanlang:",
        kb.topics_kb(s["id"], quiz.topics(s["id"])),
    )
