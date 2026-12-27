import asyncio
import os
from pathlib import Path

import pyautogui
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

import admin
from config import ADMIN_ID
from qoshimcha import buyruq, qiymat

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)
router.callback_query.filter(F.from_user.id == ADMIN_ID, lambda call: admin.OCHIQ)

PANELLAR = {
    "vlc": ("VLC", {
        "⏯ Pauza": ["space"],
        "⏪ Orqaga": ["alt", "left"],
        "⏩ Oldinga": ["alt", "right"],
        "⛶ Fullscreen": ["f"],
    }),
    "powerpoint": ("PowerPoint", {
        "▶️ Boshlash": ["f5"],
        "⬅️ Oldingi": ["left"],
        "➡️ Keyingi": ["right"],
        "⏹ Tugatish": ["esc"],
    }),
    "youtube": ("YouTube", {
        "⏯ Pauza": ["k"],
        "⏪ 10s": ["j"],
        "⏩ 10s": ["l"],
        "⛶ Fullscreen": ["f"],
        "🔇 Ovozsiz": ["m"],
        "💬 Subtitr": ["c"],
        "⏭ Keyingi": ["shift", "n"],
    }),
    "vscode": ("Visual Studio Code", {
        "💾 Saqlash": ["ctrl", "s"],
        "▶️ Ishga tushirish": ["ctrl", "f5"],
        "⌨️ Terminal": ["ctrl", "`"],
        "🔎 Buyruqlar": ["ctrl", "shift", "p"],
        "📄 Fayl ochish": ["ctrl", "p"],
        "✨ Formatlash": ["shift", "alt", "f"],
    }),
    "chrome": ("Google Chrome", {
        "➕ Yangi tab": ["ctrl", "t"],
        "✖️ Tabni yopish": ["ctrl", "w"],
        "➡️ Keyingi tab": ["ctrl", "tab"],
        "♻️ Yopilganni ochish": ["ctrl", "shift", "t"],
        "🔄 Yangilash": ["f5"],
        "📥 Yuklanishlar": ["ctrl", "j"],
        "🕘 Tarix": ["ctrl", "h"],
    }),
}


def yorliqlar():
    topilgan = {}
    for asos in ("APPDATA", "PROGRAMDATA"):
        papka = Path(os.environ.get(asos, "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        if os.environ.get(asos):
            for yol in papka.rglob("*.lnk"):
                topilgan[yol.stem.lower()] = yol
    return topilgan


def oyna_top(nom):
    oynalar = pyautogui.getWindowsWithTitle(nom)
    return oynalar[0] if oynalar else None


@router.message(F.text.lower() == "apps")
async def ilovalar_royxati(message: Message):
    nomlar = sorted(yorliqlar())
    matn = "\n".join(nomlar) or "Ilova topilmadi."
    for i in range(0, len(matn), 4000):
        await message.answer(matn[i:i + 4000])


@router.message(buyruq("app"))
async def ilova_och(message: Message):
    nom = qiymat(message).lower()
    hammasi = yorliqlar()
    mos = [n for n in hammasi if nom and nom in n]
    if not mos:
        await message.answer("❌ Topilmadi. Ro'yxat: apps")
        return
    tanlangan = nom if nom in mos else min(mos, key=len)
    os.startfile(hammasi[tanlangan])
    await asyncio.sleep(3)
    await admin.ekran_yubor(message, izoh=f"🚀 {tanlangan}")


@router.message(buyruq("quit"))
async def ilova_yop(message: Message):
    nom = qiymat(message)
    oynalar = pyautogui.getWindowsWithTitle(nom) if nom else []
    for oyna in oynalar:
        oyna.close()
    await message.answer(f"✅ {len(oynalar)} ta oynaga yopish buyrug'i yuborildi.")


@router.message(F.text.lower().in_(PANELLAR))
async def panel(message: Message):
    kalit = message.text.lower()
    tugmalar = [
        InlineKeyboardButton(text=nom, callback_data=f"il_{kalit}_{i}")
        for i, nom in enumerate(PANELLAR[kalit][1])
    ]
    qatorlar = [tugmalar[i:i + 2] for i in range(0, len(tugmalar), 2)]
    await message.answer(
        f"🎛 {PANELLAR[kalit][0]} pulti",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=qatorlar),
    )


@router.callback_query(F.data.startswith("il_"))
async def panel_bos(call: CallbackQuery):
    _, kalit, raqam = call.data.split("_")
    sarlavha, amallar = PANELLAR[kalit]
    oyna = oyna_top(sarlavha)
    if oyna is None:
        await call.answer(f"{sarlavha} oynasi topilmadi", show_alert=True)
        return
    try:
        oyna.restore()
        oyna.activate()
    except Exception:
        await call.answer("Oynaga o'tib bo'lmadi", show_alert=True)
        return
    await asyncio.sleep(0.5)
    pyautogui.hotkey(*list(amallar.values())[int(raqam)])
    await call.answer("✅")
