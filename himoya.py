import asyncio
import ctypes
import json
import logging
import os
from datetime import datetime
from pathlib import Path

import psutil
from aiogram import Bot, F, Router
from aiogram.types import BufferedInputFile, Message

import admin
import kuzatuv
from config import ADMIN_ID
from qoshimcha import buyruq, qiymat

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)

BASE_DIR = Path(__file__).resolve().parent
BLOK_FAYL = BASE_DIR / "bloklangan.json"
FAOLLIK_FAYL = BASE_DIR / "faollik.json"

user32 = ctypes.windll.user32
_himoya_task: asyncio.Task | None = None


def _yuklash_json(yol: Path, default):
    if not yol.exists():
        return default
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except Exception:
        return default


def _saqlash_json(yol: Path, malumot):
    try:
        yol.write_text(json.dumps(malumot, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def bloklanganlar() -> list[str]:
    data = _yuklash_json(BLOK_FAYL, [])
    return sorted({str(x).lower() for x in data if x})


def blok_qosh(nom: str) -> list[str]:
    nom = nom.strip().lower()
    if nom and not nom.endswith(".exe"):
        nom = f"{nom}.exe"
    royxat = set(bloklanganlar())
    if nom and nom not in kuzatuv.TIZIM_JARAYONLARI:
        royxat.add(nom)
    natija = sorted(royxat)
    _saqlash_json(BLOK_FAYL, natija)
    return natija


def blok_ochir(nom: str) -> list[str]:
    nom = nom.strip().lower()
    royxat = [x for x in bloklanganlar() if x != nom and x != f"{nom}.exe"]
    _saqlash_json(BLOK_FAYL, royxat)
    return royxat


def bugungi_faollik() -> dict[str, int]:
    bugun = datetime.now().strftime("%Y-%m-%d")
    data = _yuklash_json(FAOLLIK_FAYL, {})
    if data.get("date") != bugun:
        return {}
    return dict(data.get("apps", {}))


def _faollik_saqla(bugun: str, apps: dict[str, int]):
    _saqlash_json(FAOLLIK_FAYL, {"date": bugun, "apps": apps})


def _ekran_ochiqmi() -> bool:
    hdesk = user32.OpenInputDesktop(0, False, 0x0001)
    if hdesk:
        user32.CloseDesktop(hdesk)
        return True
    return False


async def xabar_va_selfie(bot: Bot, sarlavha: str):
    vaqt = datetime.now().strftime("%H:%M:%S")
    try:
        kamera = await asyncio.to_thread(admin.kadr_ol)
        if kamera:
            await bot.send_photo(
                ADMIN_ID,
                BufferedInputFile(kamera, filename="selfie.jpg"),
                caption=f"{sarlavha} ({vaqt})",
            )
        else:
            await bot.send_message(ADMIN_ID, f"{sarlavha} ({vaqt})")
        ekran = await asyncio.to_thread(kuzatuv.ekran_bayt)
        await bot.send_photo(
            ADMIN_ID,
            BufferedInputFile(ekran, filename="screen.jpg"),
            caption="🖥 Joriy ekran",
        )
    except Exception as e:
        logging.warning("Kirish xabari yuborilmadi: %s", e)


async def _himoya_oqimi(bot: Bot):
    await asyncio.sleep(8)
    await xabar_va_selfie(bot, "🔓 Noutbuk yoqildi / bot ishga tushdi")

    oxirgi_ochiq = _ekran_ochiqmi()
    oxirgi_selfie_vaqti = asyncio.get_running_loop().time()
    bugun = datetime.now().strftime("%Y-%m-%d")
    faollik = bugungi_faollik()
    saqlash_hisob = 0
    oxirgi_ogohlantirish: dict[str, float] = {}

    while True:
        try:
            hozir = asyncio.get_running_loop().time()
            hozirgi_sana = datetime.now().strftime("%Y-%m-%d")
            if hozirgi_sana != bugun:
                bugun = hozirgi_sana
                faollik = {}

            # 1. Blokdan ochilishni aniqlash (kamida 60s oraliq bilan)
            ochiq = _ekran_ochiqmi()
            if ochiq and not oxirgi_ochiq and (hozir - oxirgi_selfie_vaqti > 60):
                oxirgi_selfie_vaqti = hozir
                await xabar_va_selfie(bot, "🔓 Noutbuk blokdan ochildi")
            oxirgi_ochiq = ochiq

            # 2. Qora ro'yxatdagi ilovalarni yopish
            qora = set(bloklanganlar())
            if qora:
                for p in psutil.process_iter(["pid", "name"]):
                    nom = (p.info["name"] or "").lower()
                    if nom in qora and p.info["pid"] != os.getpid():
                        try:
                            p.terminate()
                            if hozir - oxirgi_ogohlantirish.get(nom, 0) > 15:
                                oxirgi_ogohlantirish[nom] = hozir
                                await bot.send_message(
                                    ADMIN_ID,
                                    f"⛔ Bloklangan ilova yopildi: {p.info['name']}",
                                )
                        except psutil.Error:
                            pass

            # 3. Kunlik faollikni hisoblash
            if ochiq:
                faol = await asyncio.to_thread(kuzatuv.faol_ilova)
                if faol:
                    _, ilova_nomi, _ = faol
                    faollik[ilova_nomi] = faollik.get(ilova_nomi, 0) + 5

            saqlash_hisob += 1
            if saqlash_hisob >= 6:
                saqlash_hisob = 0
                _faollik_saqla(bugun, faollik)
        except Exception as e:
            logging.warning("Himoya oqimida xato: %s", e)

        await asyncio.sleep(5)


def start_himoya(bot: Bot):
    global _himoya_task
    _himoya_task = asyncio.create_task(_himoya_oqimi(bot))


def stop_himoya():
    if _himoya_task:
        _himoya_task.cancel()


def format_vaqt(soniya: int) -> str:
    soat = soniya // 3600
    daq = (soniya % 3600) // 60
    if soat:
        return f"{soat} soat {daq} daq"
    if daq:
        return f"{daq} daqiqa"
    return f"{soniya} soniya"


@router.message(buyruq("block"))
async def ilova_blokla(message: Message):
    nom = qiymat(message)
    if not nom:
        await message.answer("⚠️ Masalan: block steam.exe")
        return
    royxat = blok_qosh(nom)
    await message.answer("⛔ Qora ro'yxat:\n" + ("\n".join(f"• {x}" for x in royxat) or "Bo'sh"))


@router.message(buyruq("unblock"))
async def ilova_och(message: Message):
    nom = qiymat(message)
    if not nom:
        await message.answer("⚠️ Masalan: unblock steam.exe")
        return
    royxat = blok_ochir(nom)
    await message.answer("✅ Yangilangan qora ro'yxat:\n" + ("\n".join(f"• {x}" for x in royxat) or "Bo'sh"))


@router.message(F.text.lower() == "blocklist")
async def blok_royxat(message: Message):
    royxat = bloklanganlar()
    await message.answer(
        "⛔ Bloklangan ilovalar:\n" + ("\n".join(f"• {x}" for x in royxat) if royxat else "Hozircha yo'q.")
    )


@router.message(F.text.lower().in_({"stats", "faollik"}))
async def kunlik_hisobot(message: Message):
    data = bugungi_faollik()
    if not data:
        await message.answer("📊 Bugun hali faollik qayd etilmadi.")
        return
    saralangan = sorted(data.items(), key=lambda x: x[1], reverse=True)[:12]
    matn = "\n".join(f"• {nom} — {format_vaqt(s)}" for nom, s in saralangan)
    await message.answer(f"📊 Bugungi faollik:\n\n{matn}")
