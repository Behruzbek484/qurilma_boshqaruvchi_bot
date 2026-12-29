import asyncio
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pyautogui
from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand, BotCommandScopeChat, MenuButtonWebApp, WebAppInfo

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = False

import admin
import avto
import ilovalar
import boshqaruv
import foydali
import himoya
import kuzatuv
import qoshimcha
import telefon
import webapp
from config import ADMIN_ID, BOT_TOKEN, MINI_APP_URL

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
dp.include_router(admin.router)
dp.include_router(webapp.router)
dp.include_router(telefon.router)
dp.include_router(himoya.router)
dp.include_router(kuzatuv.router)
dp.include_router(qoshimcha.router)
dp.include_router(foydali.router)
dp.include_router(boshqaruv.router)
dp.include_router(ilovalar.router)
dp.include_router(avto.router)


async def set_commands():
    admin_cmds = [
        BotCommand(command="start", description="Boshqaruv paneli"),
        BotCommand(command="status", description="Tizim holati"),
        BotCommand(command="screen", description="Ekran skrinshoti"),
        BotCommand(command="camera", description="Veb-kamera"),
        BotCommand(command="browser", description="Brauzer"),
        BotCommand(command="help", description="Yordam"),
    ]
    try:
        await bot.set_my_commands(admin_cmds, scope=BotCommandScopeChat(chat_id=ADMIN_ID))
        if MINI_APP_URL:
            await bot.set_chat_menu_button(
                chat_id=ADMIN_ID,
                menu_button=MenuButtonWebApp(text="📱 Boshqaruv", web_app=WebAppInfo(url=MINI_APP_URL)),
            )
    except Exception:
        logging.warning("Admin menyusi qo'yilmadi: avval botga /start yozing")


async def main():
    while True:
        try:
            await bot.delete_webhook()
            break
        except Exception as e:
            logging.warning("Telegramga ulanish kutilmoqda: %s", e)
            await asyncio.sleep(5)

    await set_commands()
    await webapp.start_webapp(bot=bot)
    himoya.start_himoya(bot)
    try:
        while True:
            try:
                await dp.start_polling(bot)
                break
            except Exception as e:
                logging.error("Polling xatosi, 5 soniyada qayta ulanadi: %s", e)
                await asyncio.sleep(5)
    finally:
        himoya.stop_himoya()
        await webapp.stop_webapp()


if __name__ == "__main__":
    log_path = Path(__file__).resolve().parent / "bot.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=2, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    asyncio.run(main())
