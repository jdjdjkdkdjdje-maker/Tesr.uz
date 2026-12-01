"""🏆 Reyting, 📊 natijalar, 🎯 kunlik vazifalar, ⭐ bonus va yutuqlar, profil sozlamalari."""
from __future__ import annotations

import logging
import os

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import texts
from ..config import ACHIEVEMENT_XP, DAILY_BONUS_XP
from ..db import Database
from ..handlers import _edit_or_send, _user
from ..quiz import QuizService
from ..results_image import make_result_card

log = logging.getLogger(__name__)
router = Router(name="social")


# ---------------------------------------------------------------- 17. Reyting
@router.message(F.text == texts.BTN_RATING)
async def btn_rating(message: Message, quiz: QuizService, db: Database):
    uid = _user(message, quiz)
    rows = db.leaderboard(10)
    me = quiz.profile(uid)
    await message.answer(texts.rating_text(rows, me), reply_markup=kb.main_menu())


# ---------------------------------------------------------------- 18. Natijalar
async def _results_text(uid: int, quiz: QuizService) -> str:
    p = quiz.profile(uid)
    today = quiz.today_stats(uid)
    return texts.results_text(p, today)


async def _send_results_image(bot, chat_id: int, uid: int, quiz: QuizService) -> None:
    """Oxirgi test bo'yicha grafik rasm (Pillow) — imkoni bo'lsa."""
    try:
        history = quiz.history(uid, limit=1)
        if not history:
            return
        s = quiz.summary(uid, history[0]["id"])
        path = make_result_card(s, out_dir=os.path.join("data", "tmp"))
        from aiogram.types import FSInputFile
        await bot.send_photo(chat_id, FSInputFile(str(path)), reply_markup=kb.results_kb())
        try:
            os.remove(path)
        except OSError:
            pass
    except Exception:  # noqa: BLE001 — rasm chiqmasa ham bo'lim ishlaydi
        log.exception("Natija rasmi yuborilmadi")


@router.message(F.text == texts.BTN_RESULTS)
async def btn_results(message: Message, bot, quiz: QuizService, db: Database):
    uid = _user(message, quiz)
    await message.answer(await _results_text(uid, quiz), reply_markup=kb.main_menu())
    await _send_results_image(bot, message.chat.id, uid, quiz)


@router.callback_query(kb.MenuCb.filter(F.action == "results"))
async def cb_results(cb: CallbackQuery, bot, quiz: QuizService, db: Database):
    uid = _user(cb, quiz)
    await cb.answer()
    await _edit_or_send(cb, await _results_text(uid, quiz), kb.results_kb())
    await _send_results_image(bot, cb.message.chat.id, uid, quiz)


# ---------------------------------------------------------------- 19. Kunlik vazifalar
def _daily_view(quiz: QuizService, uid: int) -> tuple[str, "kb.InlineKeyboardMarkup"]:
    progress = quiz.daily_progress(uid)
    claimed = quiz.daily_claimed(uid)
    return texts.daily_text(progress, claimed), kb.daily_kb(progress, claimed)


@router.message(F.text == texts.BTN_DAILY)
async def btn_daily(message: Message, quiz: QuizService):
    uid = _user(message, quiz)
    text, markup = _daily_view(quiz, uid)
    await message.answer(text, reply_markup=markup)


@router.callback_query(kb.MenuCb.filter(F.action == "daily"))
async def cb_daily(cb: CallbackQuery, quiz: QuizService):
    uid = _user(cb, quiz)
    await cb.answer()
    text, markup = _daily_view(quiz, uid)
    await _edit_or_send(cb, text, markup)


@router.callback_query(kb.ClaimCb.filter())
async def cb_claim(cb: CallbackQuery, callback_data: kb.ClaimCb, quiz: QuizService):
    uid = _user(cb, quiz)
    task = callback_data.task
    if task in quiz.daily_claimed(uid):
        await cb.answer("Bu vazifa allaqachon olindi ✅", show_alert=True)
        return
    ok = quiz.claim_daily(uid, task)
    if not ok:
        await cb.answer("Vazifa hali bajarilmagan ⬜", show_alert=True)
        return
    await cb.answer(f"🎁 +{DAILY_BONUS_XP} XP!", show_alert=True)
    new_achs = quiz.check_achievements(uid)
    text, markup = _daily_view(quiz, uid)
    text = f"✅ <b>Vazifa bajarildi!</b> +{DAILY_BONUS_XP} XP 🎉\n\n" + text
    if new_achs:
        text += "\n\n" + texts.achievements_message(new_achs)
    await _edit_or_send(cb, text, markup)


# ---------------------------------------------------------------- 20. Bonus va yutuqlar
def _bonus_view(quiz: QuizService, db: Database, uid: int) -> tuple[str, "kb.InlineKeyboardMarkup"]:
    p = quiz.profile(uid)
    all_ach = db.achievements_all()
    unlocked = db.achievements_of(uid)
    return texts.achievements_text(unlocked, all_ach, p), kb.bonus_kb()


@router.message(F.text == texts.BTN_BONUS)
async def btn_bonus(message: Message, quiz: QuizService, db: Database):
    uid = _user(message, quiz)
    text, markup = _bonus_view(quiz, db, uid)
    await message.answer(text, reply_markup=markup)


@router.callback_query(kb.MenuCb.filter(F.action == "bonus"))
async def cb_bonus(cb: CallbackQuery, quiz: QuizService, db: Database):
    uid = _user(cb, quiz)
    await cb.answer()
    text, markup = _bonus_view(quiz, db, uid)
    await _edit_or_send(cb, text, markup)


# ---------------------------------------------------------------- Profil sozlamalari
@router.callback_query(kb.MenuCb.filter(F.action == "history"))
async def cb_history(cb: CallbackQuery, quiz: QuizService):
    uid = _user(cb, quiz)
    await cb.answer()
    await _edit_or_send(cb, texts.history_text(quiz.history(uid)), kb.home_kb())


@router.callback_query(kb.MenuCb.filter(F.action == "setclass"))
async def cb_setclass(cb: CallbackQuery, quiz: QuizService):
    _user(cb, quiz)
    await cb.answer()
    await _edit_or_send(cb, "🏫 <b>Sinfingizni tanlang</b> — natijalar sinfingizga mos tahlil qilinadi.",
                        kb.setclass_kb())


@router.callback_query(kb.SetClassCb.filter())
async def cb_setclass_pick(cb: CallbackQuery, callback_data: kb.SetClassCb, quiz: QuizService, db: Database):
    uid = _user(cb, quiz)
    db.set_profile(uid, class_no=callback_data.class_no)
    await cb.answer(f"{callback_data.class_no}-sinf saqlandi ✅", show_alert=True)
    p = quiz.profile(uid)
    await _edit_or_send(cb, texts.profile_text(p), kb.profile_kb(p))


@router.callback_query(kb.MenuCb.filter(F.action == "setgoal"))
async def cb_setgoal(cb: CallbackQuery, quiz: QuizService):
    _user(cb, quiz)
    await cb.answer()
    await _edit_or_send(cb, texts.goal_text("", 0) + "\n\nQuyidagilardan birini tanlang:",
                        kb.setgoal_kb())


@router.callback_query(kb.SetGoalCb.filter())
async def cb_setgoal_pick(cb: CallbackQuery, callback_data: kb.SetGoalCb, quiz: QuizService, db: Database):
    uid = _user(cb, quiz)
    db.set_profile(uid, goal=callback_data.goal)
    await cb.answer("Maqsad saqlandi ✅", show_alert=True)
    p = quiz.profile(uid)
    await _edit_or_send(cb, texts.profile_text(p), kb.profile_kb(p))
