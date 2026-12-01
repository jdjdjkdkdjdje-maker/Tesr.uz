"""🎓 Abituriyentlar uchun: majburiy fanlar, fan majmualari, vaqtli sinov testlari."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import texts
from ..config import ABIT_COMBOS, ABIT_SIZES
from ..db import Database
from ..effects import Celebrator
from ..handlers import _active_text, _edit_or_send, _user, send_next, send_summary
from ..quiz import (
    ActiveTestExists,
    NotEnoughQuestions,
    QuizService,
    TestSummary,
    TimeExpired,
)

log = logging.getLogger(__name__)
router = Router(name="abit")


def _combo(key: str) -> dict | None:
    return next((c for c in ABIT_COMBOS if c["key"] == key), None)


@router.message(F.text == texts.BTN_ABIT)
async def btn_abit(message: Message, quiz: QuizService):
    _user(message, quiz)
    await message.answer(texts.ABIT_INTRO, reply_markup=kb.abit_menu_kb())


@router.callback_query(kb.MenuCb.filter(F.action == "abit"))
async def cb_abit_home(cb: CallbackQuery, quiz: QuizService):
    _user(cb, quiz)
    await cb.answer()
    await _edit_or_send(cb, texts.ABIT_INTRO, kb.abit_menu_kb())


@router.callback_query(kb.AbitStepCb.filter())
async def cb_abit_step(cb: CallbackQuery, callback_data: kb.AbitStepCb, quiz: QuizService,
                       db: Database):
    uid = _user(cb, quiz)
    await cb.answer()
    act = callback_data.action
    if act == "menu":
        await _edit_or_send(cb, texts.ABIT_INTRO, kb.abit_menu_kb())
    elif act == "mandatory":
        await _edit_or_send(cb, texts.ABIT_MANDATORY, kb.abit_menu_kb())
    elif act == "combos":
        await _edit_or_send(cb, "📚 <b>Fan majmuasini tanlang</b>\n\nYo'nalishni tanlang — "
                                "unda 3 ta fan bo'yicha test ishlanadi:", kb.abit_combos_kb())
    elif act == "sizes":
        # Avval majmua → daraja kerak
        await _edit_or_send(cb, texts.ABIT_SIZE_TEXT + "\n\nAvval «📚 Fan majmuasini tanlash» "
                                "orqali yo'nalishni tanlang.", kb.abit_combos_kb())
    elif act == "rating":
        rows = db.leaderboard(10)
        me = quiz.profile(uid)
        await _edit_or_send(cb, texts.rating_text(rows, me, "Abituriyentlar orasida"), kb.abit_menu_kb())


@router.callback_query(kb.AbitComboCb.filter())
async def cb_abit_combo(cb: CallbackQuery, callback_data: kb.AbitComboCb, quiz: QuizService):
    _user(cb, quiz)
    combo = _combo(callback_data.key)
    if not combo:
        await cb.answer("Majmua topilmadi", show_alert=True)
        return
    await cb.answer()
    subs = " + ".join(texts.e(s) for s in combo["subjects"])
    await _edit_or_send(cb, f"🎯 <b>{texts.e(combo['name'])}</b>\n\nFanlar: <b>{subs}</b>\n\n"
                            "Darajani tanlang:", kb.abit_levels_kb(combo["key"]))


@router.callback_query(kb.AbitLevelCb.filter())
async def cb_abit_level(cb: CallbackQuery, callback_data: kb.AbitLevelCb, quiz: QuizService):
    _user(cb, quiz)
    combo = _combo(callback_data.key)
    if not combo:
        await cb.answer("Majmua topilmadi", show_alert=True)
        return
    await cb.answer()
    ids = _subject_ids(quiz, combo["subjects"])
    available = quiz.combo_available(ids, callback_data.level) if ids else 0
    text = texts.abit_combo_text(combo, available, callback_data.level)
    await _edit_or_send(cb, text, kb.abit_sizes_kb(combo["key"], callback_data.level))


def _subject_ids(quiz: QuizService, names: list[str]) -> list[int]:
    ids = []
    for n in names:
        s = quiz.subject_by_name(n)
        if s:
            ids.append(s["id"])
    return ids


@router.callback_query(kb.AbitSizeCb.filter())
async def cb_abit_size(cb: CallbackQuery, callback_data: kb.AbitSizeCb, bot, quiz: QuizService,
                       celebrator: Celebrator):
    uid = _user(cb, quiz)
    combo = _combo(callback_data.key)
    if not combo:
        await cb.answer("Majmua topilmadi", show_alert=True)
        return
    await cb.answer()
    size = callback_data.size
    time_limit = ABIT_SIZES.get(size, size * 60)
    ids = _subject_ids(quiz, combo["subjects"])
    if not ids:
        await _edit_or_send(cb, "⚠️ Majmuadagi fanlar hozircha bazada yo'q.", kb.abit_combos_kb())
        return
    label = f"{combo['name']} · {size} savol"
    try:
        test_id = quiz.start_combo_test(uid, ids, callback_data.level, size, time_limit, label)
    except ActiveTestExists as e:
        await _edit_or_send(cb, _active_text(quiz.active_test(uid)), kb.active_test_kb(e.test_id))
        return
    except NotEnoughQuestions as exc:
        await _edit_or_send(cb, texts.abit_not_enough(exc.available, exc.required),
                            kb.abit_levels_kb(combo["key"]))
        return
    scope = f"🎓 {texts.e(combo['name'])} · {texts.level_name(callback_data.level)}"
    intro = (f"🚀 <b>Sinov testi boshlandi!</b>\n{scope}\n\n"
             f"📋 Savollar: <b>{size} ta</b>\n"
             f"⏳ Umumiy vaqt: <b>{time_limit // 60} daqiqa</b>\n"
             f"⭐ Har bir to'g'ri javob: <b>+10 ball</b>\n\n"
             "Omad! 🍀")
    await _edit_or_send(cb, intro, None)
    await send_next(bot, cb.message.chat.id, uid, test_id, quiz, celebrator)


# ---------------------------------------------------------------- vaqt tugashi
async def handle_expiry(bot, chat_id: int, uid: int, quiz: QuizService,
                        celebrator: Celebrator, message=None) -> None:
    """Vaqt tugagan testni yakunlaydi va natijani yuboradi."""
    summary: TestSummary | None = quiz.expire_if_needed(uid)
    if summary:
        try:
            if message is not None:
                await message.edit_reply_markup(reply_markup=None)
        except TelegramBadRequest:
            pass
        if message is not None:
            await message.answer(texts.TIME_UP_NOTICE)
        await send_summary(bot, chat_id, uid, summary.test_id, quiz, celebrator)
