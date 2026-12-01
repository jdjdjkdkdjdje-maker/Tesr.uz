"""🛠 Admin panel: statistika, savollar boshqaruvi, ommaviy xabar, bloklash, universitetlar."""
from __future__ import annotations

import asyncio
import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import texts
from ..db import Database
from ..quiz import QuizService

log = logging.getLogger(__name__)
router = Router(name="admin")


class AddQ(StatesGroup):
    subject = State()
    topic = State()
    level = State()
    text = State()
    options = State()
    correct = State()
    expl = State()


class Broadcast(StatesGroup):
    text = State()


class BlockFSM(StatesGroup):
    uid = State()


class DelQ(StatesGroup):
    qid = State()


class AddUni(StatesGroup):
    name = State()
    city = State()
    kind = State()
    desc = State()


class AddDir(StatesGroup):
    uni_id = State()
    name = State()
    forms = State()
    entrance = State()
    desc = State()


def _is_admin(uid: int, config) -> bool:
    return uid in config.admin_ids


async def _need_admin(message: Message) -> bool:
    await message.answer(texts.ADMIN_NEED_ADMIN)
    return True


# ---------------------------------------------------------------- panel
@router.message(Command("admin"))
async def cmd_admin(message: Message, quiz: QuizService, db: Database, config):
    if not _is_admin(message.from_user.id, config):
        return
    st = db.stats_overview()
    await message.answer(texts.ADMIN_PANEL.format(**st), reply_markup=kb.admin_kb())


@router.callback_query(kb.AdminCb.filter(F.action == "stats"))
async def cb_stats(cb: CallbackQuery, db: Database, config):
    if not _is_admin(cb.from_user.id, config):
        await cb.answer(texts.ADMIN_NEED_ADMIN, show_alert=True)
        return
    st = db.stats_overview()
    await cb.answer()
    await cb.message.answer(texts.ADMIN_PANEL.format(**st), reply_markup=kb.admin_kb())


# ---------------------------------------------------------------- yangi savol (FSM)
@router.callback_query(kb.AdminCb.filter(F.action == "addq"))
async def cb_addq(cb: CallbackQuery, state: FSMContext, config):
    if not _is_admin(cb.from_user.id, config):
        await cb.answer(texts.ADMIN_NEED_ADMIN, show_alert=True)
        return
    await cb.answer()
    await state.set_state(AddQ.subject)
    await cb.message.answer(
        "➕ <b>Yangi savol</b>\n\n1/7 — <b>Fan nomini</b> yozing (masalan: Tarix).\n"
        "Bekor qilish: /cancel")


@router.message(AddQ.subject, F.text)
async def aq_subject(message: Message, state: FSMContext):
    await state.update_data(subject=message.text.strip())
    await state.set_state(AddQ.topic)
    await message.answer("2/7 — <b>Mavzu nomini</b> yozing (masalan: Amir Temur davri).")


@router.message(AddQ.topic, F.text)
async def aq_topic(message: Message, state: FSMContext):
    await state.update_data(topic=message.text.strip())
    await state.set_state(AddQ.level)
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from ..content.catalog import LEVELS
    b = InlineKeyboardBuilder()
    for lvl, name in LEVELS.items():
        b.button(text=name, callback_data=kb.AdminLevelCb(level=lvl))
    b.adjust(3)
    await message.answer("3/7 — <b>Darajani tanlang:</b>", reply_markup=b.as_markup())


@router.callback_query(AddQ.level, kb.AdminLevelCb.filter())
async def aq_level(cb: CallbackQuery, callback_data: kb.AdminLevelCb, state: FSMContext):
    await state.update_data(level=callback_data.level)
    await state.set_state(AddQ.text)
    await cb.answer()
    await cb.message.answer("4/7 — <b>Savol matnini</b> yozing.")


@router.message(AddQ.text, F.text)
async def aq_text(message: Message, state: FSMContext):
    await state.update_data(text=message.text.strip())
    await state.set_state(AddQ.options)
    await message.answer(
        "5/7 — <b>4 ta javob variantini</b> har biri yangi qatordan yozing:\n\n"
        "<code>Variant A</code>\n<code>Variant B</code>\n<code>Variant C</code>\n<code>Variant D</code>")


@router.message(AddQ.options, F.text)
async def aq_options(message: Message, state: FSMContext):
    lines = [l.strip() for l in message.text.strip().split("\n") if l.strip()]
    if len(lines) < 4:
        await message.answer(f"⚠️ Kamida 4 ta qator kerak (hozir {len(lines)} ta). Qayta yozing.")
        return
    await state.update_data(options=lines[:6])
    await state.set_state(AddQ.correct)
    await message.answer("6/7 — <b>To'g'ri javob raqamini</b> yozing (1 yoki 2 yoki 3 yoki 4).")


@router.message(AddQ.correct, F.text)
async def aq_correct(message: Message, state: FSMContext, db: Database):
    raw = message.text.strip().lower().replace(")", "").replace(".", "")
    idx = {"a": 0, "b": 1, "c": 2, "d": 3, "1": 0, "2": 1, "3": 2, "4": 3}.get(raw)
    if idx is None:
        await message.answer("⚠️ 1/2/3/4 yoki A/B/C/D kiriting.")
        return
    data = await state.get_data()
    opts = data["options"]
    if idx >= len(opts):
        await message.answer("⚠️ Bunday variant yo'q.")
        return
    await state.update_data(correct=idx)
    await state.set_state(AddQ.expl)
    await message.answer("7/7 — <b>Izoh</b> yozing yoki o'tkazib yuborish uchun /skip yozing.")


@router.message(AddQ.expl, F.text)
async def aq_expl(message: Message, state: FSMContext, db: Database):
    expl = "" if message.text.strip() == "/skip" else message.text.strip()
    data = await state.get_data()
    try:
        sid = db.ensure_subject(data["subject"], "📘", 100)
        tid = db.ensure_topic(sid, data["topic"], None, 100)
        qid = db.insert_question(sid, tid, data["level"], data["text"], data["options"],
                                 data["correct"], expl, source=f"admin:{message.from_user.id}")
    except ValueError as e:
        await state.clear()
        await message.answer(f"❌ Xato: {texts.e(e)}")
        return
    await state.clear()
    if qid:
        await message.answer(texts.admin_qadded(data["subject"], data["topic"], data["level"]) +
                             f"\nID: <code>#{qid}</code>", reply_markup=kb.admin_kb())
    else:
        await message.answer("⚠️ Bu savol allaqachon bazada bor (dublikat).", reply_markup=kb.admin_kb())


# ---------------------------------------------------------------- savol o'chirish
@router.callback_query(kb.AdminCb.filter(F.action == "delq"))
async def cb_delq(cb: CallbackQuery, state: FSMContext, config):
    if not _is_admin(cb.from_user.id, config):
        await cb.answer(texts.ADMIN_NEED_ADMIN, show_alert=True)
        return
    await cb.answer()
    await state.set_state(DelQ.qid)
    await cb.message.answer("🗑 O'chiriladigan <b>savol ID sini</b> yozing (masalan: 123).\n"
                            "ID ni /qbuyruq orqali ham ko'rish mumkin.")


@router.message(DelQ.qid, F.text)
async def aq_del(message: Message, state: FSMContext, db: Database):
    raw = message.text.strip().lstrip("#")
    if not raw.isdigit():
        await message.answer("⚠️ Son kiriting (masalan: 123).")
        return
    qid = int(raw)
    ok = db.delete_question(qid)
    await state.clear()
    await message.answer(texts.ADMIN_QDELETED.format(qid=qid) if ok
                         else texts.ADMIN_QNOTFOUND.format(qid=qid), reply_markup=kb.admin_kb())


# ---------------------------------------------------------------- ommaviy xabar
@router.callback_query(kb.AdminCb.filter(F.action == "broadcast"))
async def cb_broadcast(cb: CallbackQuery, state: FSMContext, config):
    if not _is_admin(cb.from_user.id, config):
        await cb.answer(texts.ADMIN_NEED_ADMIN, show_alert=True)
        return
    await cb.answer()
    await state.set_state(Broadcast.text)
    await cb.message.answer("📡 <b>Ommaviy xabar</b>\n\nYuboriladigan matnni yozing.\n"
                            "Bekor qilish: /cancel")


@router.message(Broadcast.text, F.text)
async def aq_broadcast(message: Message, state: FSMContext, db: Database, bot):
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=kb.admin_kb())
        return
    await state.clear()
    users = db.all("SELECT id FROM users WHERE blocked = 0")
    sent = 0
    for row in users:
        try:
            await bot.send_message(row["id"], message.text)
            sent += 1
        except (TelegramBadRequest, TelegramForbiddenError):
            continue
        if sent % 25 == 0:
            await asyncio.sleep(0.5)  # limitga urinmaslik
    await message.answer(texts.ADMIN_BROADCAST_DONE.format(n=sent), reply_markup=kb.admin_kb())


# ---------------------------------------------------------------- bloklash
@router.callback_query(kb.AdminCb.filter(F.action == "block"))
async def cb_block(cb: CallbackQuery, state: FSMContext, config):
    if not _is_admin(cb.from_user.id, config):
        await cb.answer(texts.ADMIN_NEED_ADMIN, show_alert=True)
        return
    await cb.answer()
    await state.set_state(BlockFSM.uid)
    await cb.message.answer("🚫 <b>Bloklash/ochish</b>\n\n"
                            "Foydalanuvchi ID sini yozing.\n"
                            "Format: <code>123456789</code> (bloklash) yoki "
                            "<code>unblock 123456789</code> (ochish).")


@router.message(BlockFSM.uid, F.text)
async def aq_block(message: Message, state: FSMContext, db: Database):
    parts = message.text.strip().split()
    try:
        if parts[0].lower() in ("unblock", "ochish", "och"):
            uid = int(parts[1])
            db.set_blocked(uid, False)
            await message.answer(texts.ADMIN_UNBLOCKED_OK.format(uid=uid))
        else:
            uid = int(parts[0])
            db.set_blocked(uid, True)
            await message.answer(texts.ADMIN_BLOCKED_OK.format(uid=uid))
    except (IndexError, ValueError):
        await message.answer("⚠️ Noto'g'ri format. Namuna: <code>123456789</code>")
        return
    await state.clear()
    await message.answer(texts.ADMIN_PANEL.format(**db.stats_overview()), reply_markup=kb.admin_kb())


# ---------------------------------------------------------------- universitetlar
@router.callback_query(kb.AdminCb.filter(F.action == "unis"))
async def cb_unis(cb: CallbackQuery, db: Database, config):
    if not _is_admin(cb.from_user.id, config):
        await cb.answer(texts.ADMIN_NEED_ADMIN, show_alert=True)
        return
    await cb.answer()
    rows = db.universities()
    lines = ["🏫 <b>Universitetlar boshqaruvi</b>", ""]
    if not rows:
        lines.append("Hozircha yo'q — «➕ Universitet» bilan qo'shing.")
    for u in rows[:20]:
        lines.append(f"<code>{u['id']}</code> · {texts.e(u['name'])} ({texts.e(u['kind'])}) — "
                     f"yo'nalishlar: {u['dcount']}")
    lines += ["", "Yo'nalish qo'shish: «➕ Yo'nalish» tugmasi (keyin muassasa ID sini yozing)."]
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Universitet", callback_data=kb.AdminCb(action="adduni").pack())],
        [InlineKeyboardButton(text="➕ Yo'nalish", callback_data=kb.AdminCb(action="adddir").pack())],
        [InlineKeyboardButton(text="🔙 Panel", callback_data=kb.AdminCb(action="stats").pack())],
    ])
    await cb.message.answer("\n".join(lines), reply_markup=markup)


@router.callback_query(kb.AdminCb.filter(F.action == "adduni"))
async def cb_adduni(cb: CallbackQuery, state: FSMContext, config):
    if not _is_admin(cb.from_user.id, config):
        await cb.answer(texts.ADMIN_NEED_ADMIN, show_alert=True)
        return
    await cb.answer()
    await state.set_state(AddUni.name)
    await cb.message.answer("➕ <b>Yangi muassasa</b>\n\n1/4 — <b>Nomi</b> ni yozing.\n"
                            "Bekor: /cancel")


@router.message(AddUni.name, F.text)
async def uni_name(message: Message, state: FSMContext):
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=kb.admin_kb())
        return
    await state.update_data(name=message.text.strip())
    await state.set_state(AddUni.city)
    await message.answer("2/4 — <b>Shahar</b> (masalan: Toshkent).")


@router.message(AddUni.city, F.text)
async def uni_city(message: Message, state: FSMContext):
    await state.update_data(city=message.text.strip())
    await state.set_state(AddUni.kind)
    await message.answer("3/4 — <b>Turi</b>: Universitet / Institut / Akademiya")


@router.message(AddUni.kind, F.text)
async def uni_kind(message: Message, state: FSMContext):
    kind = message.text.strip()
    if kind.lower() not in ("universitet", "institut", "akademiya"):
        await message.answer("Faqat: Universitet / Institut / Akademiya")
        return
    await state.update_data(kind=kind[0].upper() + kind[1:].lower())
    await state.set_state(AddUni.desc)
    await message.answer("4/4 — <b>Tavsif</b> (ixtiyoriy). O'tkazish uchun /skip")


@router.message(AddUni.desc, F.text)
async def uni_desc(message: Message, state: FSMContext, db: Database):
    desc = "" if message.text.strip() == "/skip" else message.text.strip()
    data = await state.get_data()
    await state.clear()
    uid = db.add_university(data["name"], data["city"], data.get("kind", "Universitet"), desc)
    if uid is None:
        await message.answer("⚠️ Bunday nomli muassasa allaqachon mavjud.", reply_markup=kb.admin_kb())
        return
    await message.answer(f"✅ Qo'shildi: <b>{texts.e(data['name'])}</b> (ID: <code>{uid}</code>)",
                         reply_markup=kb.admin_kb())


@router.callback_query(kb.AdminCb.filter(F.action == "adddir"))
async def cb_adddir(cb: CallbackQuery, state: FSMContext, config):
    if not _is_admin(cb.from_user.id, config):
        await cb.answer(texts.ADMIN_NEED_ADMIN, show_alert=True)
        return
    await cb.answer()
    await state.set_state(AddDir.uni_id)
    await cb.message.answer("➕ <b>Yangi yo'nalish</b>\n\n1/5 — Muassasa <b>ID sini</b> yozing "
                            "(ro'yxatdagi <code>code</code> raqam).\nBekor: /cancel")


@router.message(AddDir.uni_id, F.text)
async def dir_uni(message: Message, state: FSMContext, db: Database):
    raw = message.text.strip().lstrip("#")
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=kb.admin_kb())
        return
    if not raw.isdigit() or not db.university(int(raw)):
        await message.answer("⚠️ Bunday ID li muassasa topilmadi.")
        return
    await state.update_data(uni_id=int(raw))
    await state.set_state(AddDir.name)
    await message.answer("2/5 — Yo'nalish <b>nomi</b> (masalan: Kompyuter injiniringi).")


@router.message(AddDir.name, F.text)
async def dir_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(AddDir.forms)
    await message.answer("3/5 — <b>Ta'lim shakllari</b> (masalan: Kunduzgi, Sirtqi).\n"
                         "Bilmasangiz /skip")


@router.message(AddDir.forms, F.text)
async def dir_forms(message: Message, state: FSMContext):
    await state.update_data(forms="" if message.text.strip() == "/skip" else message.text.strip())
    await state.set_state(AddDir.entrance)
    await message.answer("4/5 — <b>Kirish fanlari</b> (masalan: Matematika, Fizika, Ingliz tili).\n"
                         "Bilmasangiz /skip — keyin to'ldirasiz.")


@router.message(AddDir.entrance, F.text)
async def dir_entrance(message: Message, state: FSMContext):
    await state.update_data(entrance="" if message.text.strip() == "/skip" else message.text.strip())
    await state.set_state(AddDir.desc)
    await message.answer("5/5 — <b>Tavsif</b> (ixtiyoriy) yoki /skip")


@router.message(AddDir.desc, F.text)
async def dir_desc(message: Message, state: FSMContext, db: Database):
    desc = "" if message.text.strip() == "/skip" else message.text.strip()
    data = await state.get_data()
    await state.clear()
    did = db.add_direction(data["uni_id"], data["name"], data.get("forms", ""),
                           data.get("entrance", ""), desc)
    if did is None:
        await message.answer("⚠️ Xato yoki bunday yo'nalish allaqachon mavjud.", reply_markup=kb.admin_kb())
        return
    await message.answer(f"✅ Yo'nalish qo'shildi: <b>{texts.e(data['name'])}</b> "
                         f"(ID: <code>{did}</code>)", reply_markup=kb.admin_kb())


# ---------------------------------------------------------------- bekor qilish
@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    if await state.get_state() is None:
        return
    await state.clear()
    await message.answer("❌ Bajariluvchi amal bekor qilindi.", reply_markup=kb.admin_kb())
