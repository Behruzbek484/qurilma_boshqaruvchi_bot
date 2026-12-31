import ast
import asyncio
import ctypes
import operator
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import aiohttp
import psutil
import pyautogui
from aiogram import F, Router
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message

import admin
from config import ADMIN_ID
from qoshimcha import buyruq, qiymat

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)

AMALLAR = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def hisobla(tugun):
    if isinstance(tugun, ast.Constant) and type(tugun.value) in (int, float):
        return tugun.value
    if isinstance(tugun, ast.BinOp) and type(tugun.op) in AMALLAR:
        return AMALLAR[type(tugun.op)](hisobla(tugun.left), hisobla(tugun.right))
    if isinstance(tugun, ast.UnaryOp) and isinstance(tugun.op, ast.USub):
        return -hisobla(tugun.operand)
    raise ValueError


@router.message(buyruq("calc"))
async def kalkulyator(message: Message):
    try:
        natija = hisobla(ast.parse(qiymat(message)[:200], mode="eval").body)
        await message.answer(f"🧮 {natija}")
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, RecursionError):
        await message.answer("⚠️ Masalan: calc (25+5)*4")


@router.message(F.text.lower() == "kurs")
async def kurs(message: Message):
    try:
        vaqt = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=vaqt) as s:
            async with s.get("https://cbu.uz/uz/arkhiv-kursov-valyut/json/") as javob:
                malumot = await javob.json(content_type=None)
        qatorlar = [f"{v['Ccy']}: {v['Rate']} so'm" for v in malumot if v["Ccy"] in ("USD", "EUR", "RUB")]
        await message.answer("\n".join(qatorlar))
    except Exception:
        await message.answer("❌ Kursni olib bo'lmadi.")


@router.message(buyruq("eslat"))
async def eslatma(message: Message):
    daqiqa, _, matn = qiymat(message).partition(" ")
    if not daqiqa.isdecimal() or not 1 <= int(daqiqa) <= 1440 or not matn:
        await message.answer("⚠️ Masalan: eslat 15 choy damlash")
        return
    await message.answer("⏰ Eslatib qo'yaman.")
    await asyncio.sleep(int(daqiqa) * 60)
    await message.answer(f"🔔 Eslatma: {matn}")


@router.message(buyruq("screen"))
async def kechikkan_skrinshot(message: Message):
    son = qiymat(message)
    if not son.isdecimal() or not 1 <= int(son) <= 300:
        await message.answer("⚠️ Masalan: screen 10 (soniya)")
        return
    await asyncio.sleep(int(son))
    await admin.ekran_yubor(message, izoh=f"🖥 {son} soniyadan keyin")


@router.message(F.text.lower() == "windows")
async def oynalar(message: Message):
    nomlar = [n for n in pyautogui.getAllTitles() if n.strip()]
    await message.answer("\n".join(nomlar)[:4000] or "Ochiq oyna topilmadi.")


@router.message(buyruq("open"))
async def oynaga_otish(message: Message):
    oynalar_royxati = pyautogui.getWindowsWithTitle(qiymat(message))
    if not oynalar_royxati:
        await message.answer("❌ Bunday oyna topilmadi.")
        return
    try:
        oyna = oynalar_royxati[0]
        oyna.restore()
        oyna.activate()
        await asyncio.sleep(1)
        await admin.ekran_yubor(message, izoh="🪟 Oyna")
    except Exception:
        await message.answer("❌ Oynaga o'tib bo'lmadi.")


@router.message(F.text.lower() == "net")
async def internet_hajmi(message: Message):
    hisob = psutil.net_io_counters()
    mb = 1024 ** 2
    await message.answer(f"⬇️ {hisob.bytes_recv / mb:.0f} MB\n⬆️ {hisob.bytes_sent / mb:.0f} MB")


@router.message(F.text.lower() == "batwatch")
async def batareya_kuzat(message: Message):
    holat = psutil.sensors_battery()
    if holat is None:
        await message.answer("Batareya topilmadi.")
        return
    await message.answer("👀 Batareya 20% ga tushsa xabar beraman.")
    while holat.percent > 20 or holat.power_plugged:
        await asyncio.sleep(60)
        holat = psutil.sensors_battery()
    await message.answer(f"🪫 Batareya {holat.percent}%. Quvvatga ulang!")


@router.message(buyruq("zip"))
async def arxivla(message: Message):
    nom = Path(qiymat(message)).name
    papka = Path.home() / "Downloads" / nom
    if nom in ("", "..") or not papka.is_dir():
        await message.answer("❌ Downloads ichida bunday papka yo'q.")
        return
    with tempfile.TemporaryDirectory() as vaqtincha:
        yol = await asyncio.to_thread(shutil.make_archive, str(Path(vaqtincha) / nom), "zip", papka)
        if Path(yol).stat().st_size > 50 * 1024 * 1024:
            await message.answer("❌ Arxiv 50 MB dan katta.")
            return
        await message.answer_document(FSInputFile(yol))


@router.message(F.photo, F.caption.lower() == "wallpaper")
async def fon_rasmi(message: Message):
    yol = Path.home() / "Pictures" / "bot_fon.jpg"
    yol.parent.mkdir(exist_ok=True)
    await message.bot.download(message.photo[-1], destination=yol)
    ctypes.windll.user32.SystemParametersInfoW(20, 0, str(yol), 3)
    await message.answer("🖼 Fon rasmi o'zgartirildi.")


@router.message(F.photo)
async def rasm_yuborish(message: Message):
    papka = Path.home() / "Pictures" / "BotRasmlar"
    papka.mkdir(parents=True, exist_ok=True)
    nom = f"rasm_{int(time.time())}.jpg"
    yol = papka / nom
    await message.bot.download(message.photo[-1], destination=yol)
    os.startfile(yol)
    await message.answer(
        f"🖼 Rasm noutbukka saqlandi va ekranda ochildi:\n{yol}",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🖥 Fon rasmi qilish", callback_data=f"wp_{nom}")]
            ]
        ),
    )


@router.callback_query(F.from_user.id == ADMIN_ID, F.data.startswith("wp_"))
async def rasmni_fon_qil(call: CallbackQuery):
    if not admin.OCHIQ:
        await call.answer("🔒 Tizim qulflangan")
        return
    nom = Path(call.data.removeprefix("wp_")).name
    yol = Path.home() / "Pictures" / "BotRasmlar" / nom
    if not yol.is_file():
        await call.answer("❌ Rasm topilmadi", show_alert=True)
        return
    ctypes.windll.user32.SystemParametersInfoW(20, 0, str(yol), 3)
    await call.answer("🖥 Fon rasmi o'zgartirildi!", show_alert=True)


@router.message(F.text.lower() == "sleep")
async def uyqu(message: Message):
    await message.answer("😴 Noutbuk uxlaydi. Uyg'onguncha bot javob bermaydi.")
    subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
