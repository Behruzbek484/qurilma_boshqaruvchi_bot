import asyncio
import os
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import psutil
from aiogram import F, Router
from aiogram.types import Message

import admin
from config import ADMIN_ID
from ilovalar import yorliqlar
from qoshimcha import buyruq, qiymat

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)

ISH_ILOVALARI = ["visual studio code", "google chrome", "telegram"]
vazifalar = {}


def boshla(nom, ish):
    if nom in vazifalar:
        vazifalar[nom].cancel()
    vazifalar[nom] = asyncio.create_task(ish)


@router.message(F.text.lower() == "ish")
async def ish_rejimi(message: Message):
    hammasi = yorliqlar()
    ochildi = []
    for nom in ISH_ILOVALARI:
        if nom in hammasi:
            os.startfile(hammasi[nom])
            ochildi.append(nom)
    await message.answer("💼 Ochildi: " + ", ".join(ochildi) if ochildi else "❌ Ilovalar topilmadi.")


async def kunlik_ochirish(message: Message, soat, daqiqa):
    while True:
        hozir = datetime.now()
        vaqt = hozir.replace(hour=soat, minute=daqiqa, second=0, microsecond=0)
        if vaqt <= hozir:
            vaqt += timedelta(days=1)
        await asyncio.sleep((vaqt - hozir).total_seconds())
        subprocess.Popen(["shutdown", "/s", "/t", "300"])
        await message.answer("🌙 5 daqiqadan keyin o'chadi. Bekor qilish: ⚡ Quvvat tugmasi.")


@router.message(buyruq("daily"))
async def kunlik(message: Message):
    matn = qiymat(message)
    try:
        vaqt = datetime.strptime(matn, "%H:%M")
    except ValueError:
        await message.answer("⚠️ Masalan: daily 23:00")
        return
    boshla("daily", kunlik_ochirish(message, vaqt.hour, vaqt.minute))
    await message.answer(f"🌙 Har kuni {matn} da o'chirish yoqildi.")


def yuklanmoqda():
    papka = Path.home() / "Downloads"
    return any(f.suffix in (".crdownload", ".part") for f in papka.glob("*"))


async def yuklash_kuzat(message: Message):
    while yuklanmoqda():
        await asyncio.sleep(10)
    await message.answer("📥 Yuklash tugadi yoki to'xtadi.")


@router.message(F.text.lower() == "dwatch")
async def dwatch(message: Message):
    if not yuklanmoqda():
        await message.answer("Hozir yuklanayotgan fayl yo'q.")
        return
    boshla("dwatch", yuklash_kuzat(message))
    await message.answer("👀 Yuklash tugasa xabar beraman.")


async def tizim_kuzat(message: Message):
    psutil.cpu_percent()
    while True:
        await asyncio.sleep(60)
        cpu = psutil.cpu_percent()
        bosh = shutil.disk_usage(Path.home()).free / 1024 ** 3
        if cpu > 90:
            await message.answer(f"🔥 CPU yuklamasi: {cpu}%")
        if bosh < 5:
            await message.answer(f"💽 Diskda {bosh:.1f} GB qoldi.")
            await asyncio.sleep(3600)


@router.message(F.text.lower() == "alarm")
async def alarm(message: Message):
    boshla("alarm", tizim_kuzat(message))
    await message.answer("🚨 CPU va disk kuzatuvi yoqildi.")


@router.message(F.text.lower() == "stopall")
async def toxtat(message: Message):
    for vazifa in vazifalar.values():
        vazifa.cancel()
    vazifalar.clear()
    await message.answer("✅ daily, dwatch va alarm to'xtatildi.")
