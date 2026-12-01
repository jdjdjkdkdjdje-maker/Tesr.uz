"""🏛 Universitet va institutlar bo'limi (ma'lumotlar bazada, admin boshqaradi)."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import texts
from ..db import Database
from ..handlers import _edit_or_send, _user
from ..quiz import QuizService

router = Router(name="uni")

KIND_MAP = {"u": "Universitet", "i": "Institut", "a": "Akademiya"}


def _rows(db: Database, kind: str) -> list[dict]:
    if kind == "all":
        return db.universities()
    # "i" — institut va akademiyalar ham
    wanted = {"Institut", "Akademiya"} if kind == "i" else {KIND_MAP.get(kind, kind)}
    return [u for u in db.universities() if u["kind"] in wanted]


@router.message(F.text == texts.BTN_UNI)
async def btn_uni(message: Message, quiz: QuizService):
    _user(message, quiz)
    await message.answer(texts.UNI_INTRO, reply_markup=kb.uni_menu_kb())


@router.callback_query(kb.MenuCb.filter(F.action == "uni"))
async def cb_uni_home(cb: CallbackQuery, quiz: QuizService):
    _user(cb, quiz)
    await cb.answer()
    await _edit_or_send(cb, texts.UNI_INTRO, kb.uni_menu_kb())


@router.callback_query(kb.UniListCb.filter())
async def cb_uni_list(cb: CallbackQuery, callback_data: kb.UniListCb, quiz: QuizService, db: Database):
    _user(cb, quiz)
    await cb.answer()
    rows = _rows(db, callback_data.kind)
    if not rows:
        await _edit_or_send(
            cb,
            "🏫 <b>Ro'yxat hozircha bo'sh</b>\n\n"
            "Ma'lumotlar admin paneli orqali kiritiladi. "
            "Narx va kirish ballari tasdiqlanmagan holda ko'rsatilmaydi.",
            kb.uni_menu_kb())
        return
    titles = {"u": "Universitetlar", "i": "Institutlar", "a": "Akademiyalar", "all": "Barcha muassasalar"}
    title = titles.get(callback_data.kind, "Ro'yxat")
    text = (f"🏛 <b>{title}</b>\n\n"
            f"Jami: <b>{len(rows)}</b> ta muassasa. Tanlang:\n\n"
            "ℹ️ Qabul narxi va kirish ballari har yili rasmiy e'lonlarda e'lon qilinadi.")
    await _edit_or_send(cb, text, kb.uni_list_kb(callback_data.kind, rows, page=0))


@router.callback_query(kb.PageCb.filter())
async def cb_page(cb: CallbackQuery, callback_data: kb.PageCb, quiz: QuizService, db: Database):
    _user(cb, quiz)
    await cb.answer()
    rows = _rows(db, callback_data.kind)
    await _edit_or_send(cb, f"🏛 Ro'yxat · sahifa {callback_data.page + 1}",
                        kb.uni_list_kb(callback_data.kind, rows, page=callback_data.page))


@router.callback_query(kb.UniCb.filter())
async def cb_uni(cb: CallbackQuery, callback_data: kb.UniCb, quiz: QuizService, db: Database):
    _user(cb, quiz)
    u = db.university(callback_data.uni_id)
    if not u:
        await cb.answer("Muassasa topilmadi", show_alert=True)
        return
    await cb.answer()
    dirs = db.directions(u["id"])
    u["dcount"] = len(dirs)
    text = texts.uni_detail(u)
    if dirs:
        markup = kb.dir_list_kb(u["id"], dirs)
    else:
        markup = kb.uni_detail_kb(u["id"], has_dirs=False)
    await _edit_or_send(cb, text, markup)


@router.callback_query(kb.DirCb.filter())
async def cb_dir(cb: CallbackQuery, callback_data: kb.DirCb, quiz: QuizService, db: Database):
    _user(cb, quiz)
    d = db.direction(callback_data.dir_id)
    if not d:
        await cb.answer("Yo'nalish topilmadi", show_alert=True)
        return
    await cb.answer()
    await _edit_or_send(cb, texts.dir_detail(d), kb.dir_detail_kb(d["id"], d["uni_id"]))
