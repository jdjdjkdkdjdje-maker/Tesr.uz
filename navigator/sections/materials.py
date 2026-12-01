"""📖 Darsliklar va qo'llanmalar bo'limi (sinf tanlash → darsliklar ro'yxati)."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from .. import keyboards as kb
from .. import texts
from ..handlers import _user
from ..quiz import QuizService

router = Router(name="materials")


@router.message(F.text == texts.BTN_MATERIALS)
async def btn_materials(message: Message, quiz: QuizService):
    _user(message, quiz)
    await message.answer(texts.MATERIALS_INTRO, reply_markup=kb.materials_kb())
