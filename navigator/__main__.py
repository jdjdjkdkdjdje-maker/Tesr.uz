"""Ishga tushirish: ``python bot.py`` yoki ``python -m navigator``.

Render Start Command: ``python bot.py``
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand
from aiohttp import web

from .config import Config
from .content.catalog import seed
from .db import Database
from .effects import Celebrator
from .fireworks import ensure_fireworks
from .handlers import router as handlers_router
from .quiz import QuizService
from .sections import abit, admin, materials, school, social, subjects, uni

log = logging.getLogger(__name__)


def _extract_user_and_reply(update):
    """Update'dan foydalanuvchi va javob beriladigan xabarni ajratib oladi.

    AIogram 3 da ``Update`` obyektida to'g'ridan-to'g'ri ``from_user``
    attribute yo'q — u faqat update turida (message, callback_query,
    edited_message, my_chat_member, chat_member) mavjud.
    Qaytaradi: ``(User | None, Message | None)``.
    ``ChatMemberUpdated`` da ``message`` yo'q — reply=None qaytariladi.
    """
    if update.message is not None:
        return update.message.from_user, update.message
    if update.callback_query is not None:
        return update.callback_query.from_user, update.callback_query.message
    if update.edited_message is not None:
        return update.edited_message.from_user, update.edited_message
    if update.my_chat_member is not None:
        # ChatMemberUpdated'da message fieldi yo'q — faqat user kerak
        return update.my_chat_member.from_user, None
    if update.chat_member is not None:
        return update.chat_member.from_user, None
    return None, None


def build(config: Config, bot: Bot | None = None) -> tuple[Dispatcher, Bot, Database, Celebrator]:
    db = Database(config.db_path)
    seed(db)
    bot = bot or Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        gifs = ensure_fireworks() if os.getenv("USE_GIF", "0").strip() in ("1", "true", "True") else []
    except Exception:  # noqa: BLE001 — GIF yaratilmasa ham bot ishlayveradi (matnli effekt)
        logging.exception("Salyut GIF yaratilmadi")
        gifs = []
    celebrator = Celebrator(bot, db, config, gifs)
    dp = Dispatcher(
        quiz=QuizService(db),
        celebrator=celebrator,
        config=config,
        db=db,
    )

    # Bloklangan foydalanuvchilar uchun oddiy himoya
    # AIogram 3: outer_middleware ga Update keladi — unda to'g'ridan-to'g'ri
    # from_user YO'Q (_extract_user_and_reply orqali update turidan olamiz).
    @dp.update.outer_middleware()
    async def _block_guard(handler, event, data):
        tg_user, reply_to = _extract_user_and_reply(event)

        if tg_user is not None and db.is_blocked(tg_user.id):
            if reply_to is not None:
                from .texts import BLOCKED_NOTICE
                try:
                    await reply_to.answer(BLOCKED_NOTICE)
                except Exception:  # noqa: BLE001
                    pass
            if event.callback_query is not None:
                try:
                    await event.callback_query.answer("⛔ Bloklangansiz", show_alert=True)
                except Exception:  # noqa: BLE001
                    pass
            return None
        return await handler(event, data)

    # Barcha bo'lim routerlari
    if handlers_router.parent_router is not None:  # build() qayta chaqirilganda
        handlers_router._parent_router = None
    dp.include_router(handlers_router)
    for section in (school, abit, uni, materials, subjects, social, admin):
        r = section.router
        if r.parent_router is not None:
            r._parent_router = None
        dp.include_router(r)
    return dp, bot, db, celebrator


async def _start_health_server() -> web.AppRunner | None:
    """Render Web Service port so'raydi: PORT berilgan bo'lsagina kichik HTTP server ochamiz."""
    port = os.getenv("PORT")
    if not port:
        return None
    app = web.Application()

    async def ok(_request: web.Request) -> web.Response:
        return web.Response(text="OK")

    app.router.add_get("/", ok)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(port)).start()
    return runner


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = Config.from_env()
    if not config.bot_token:
        # .env / token.txt — Render uchun env orqali beriladi
        if os.path.exists("token.txt"):
            config.bot_token = open("token.txt", encoding="utf-8").read().strip()
    if not config.bot_token:
        sys.exit("BOT_TOKEN topilmadi. .env faylini yarating yoki BOT_TOKEN muhit o'zgaruvchisini bering.")
    dp, bot, db, celebrator = build(config)
    health = await _start_health_server()
    try:
        await celebrator.setup()
        await bot.set_my_commands([
            BotCommand(command="start", description="Bosh menyu"),
            BotCommand(command="test", description="Yangi test (30 ta savol)"),
            BotCommand(command="mistakes", description="Xatolarim ustida ishlash"),
            BotCommand(command="profile", description="Profil va umumiy ball"),
            BotCommand(command="history", description="Test tarixi"),
            BotCommand(command="rating", description="Reyting"),
            BotCommand(command="result", description="Mening natijalarim"),
            BotCommand(command="daily", description="Kunlik vazifalar"),
            BotCommand(command="admin", description="Admin panel"),
            BotCommand(command="help", description="Yordam"),
        ])
        print("Bot ishga tushdi — /start yuboring", flush=True)
        await dp.start_polling(bot)
    finally:
        if health is not None:
            await health.cleanup()
        db.close()
        await bot.session.close()


def run_forever() -> None:
    """Bot.py uchun barqaror ishga tushirish (xatodan keyin qayta urinish)."""
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    while True:
        try:
            asyncio.run(main())
            break
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as e:  # noqa: BLE001
            import traceback
            print("XATO:", repr(e), flush=True)
            traceback.print_exc(file=sys.stdout)
            sys.stdout.flush()
            print("5 soniyadan keyin qayta uriniladi...", flush=True)
            import time
            time.sleep(5)


if __name__ == "__main__":
    run_forever()
