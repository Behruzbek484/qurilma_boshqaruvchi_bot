import asyncio
import io
import os
import subprocess
from pathlib import Path

import pyautogui
from aiogram import F, Router
from aiogram.types import BufferedInputFile, Message
from PIL import ImageDraw, ImageGrab

import admin
from config import ADMIN_ID
from qoshimcha import buyruq, qiymat

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)

XAVFLI = {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".msi", ".lnk", ".scr", ".com", ".py"}

KLAVISH_BUYRUQLARI = {
    "next": ["right"],
    "prev": ["left"],
    "present": ["f5"],
    "copyit": ["ctrl", "c"],
    "paste": ["ctrl", "v"],
    "save": ["ctrl", "s"],
    "undo": ["ctrl", "z"],
    "all": ["ctrl", "a"],
    "newtab": ["ctrl", "t"],
    "reload": ["f5"],
    "min": ["win", "down"],
    "max": ["win", "up"],
    "close": ["alt", "f4"],
}


def ichki_yol(nom):
    uy = Path.home().resolve()
    yol = (uy / nom).resolve()
    return yol if yol.is_relative_to(uy) else None


@router.message(F.text.lower().in_(KLAVISH_BUYRUQLARI))
async def tezkor(message: Message):
    pyautogui.hotkey(*KLAVISH_BUYRUQLARI[message.text.lower()])
    await asyncio.sleep(1)
    await admin.ekran_yubor(message, izoh=f"✅ {message.text}")


@router.message(buyruq("key"))
async def klavish(message: Message):
    tugmalar = qiymat(message).lower().split("+")
    if not all(t in pyautogui.KEYBOARD_KEYS for t in tugmalar):
        await message.answer("⚠️ Masalan: key ctrl+shift+t")
        return
    pyautogui.hotkey(*tugmalar)
    await asyncio.sleep(1)
    await admin.ekran_yubor(message, izoh="⌨️ Bosildi")


@router.message(F.text.lower() == "grid")
async def tor(message: Message):
    rasm = ImageGrab.grab().convert("RGB")
    chizma = ImageDraw.Draw(rasm)
    for x in range(0, rasm.width, 200):
        chizma.line([(x, 0), (x, rasm.height)], fill="red")
        chizma.text((x + 3, 3), str(x), fill="red")
    for y in range(0, rasm.height, 200):
        chizma.line([(0, y), (rasm.width, y)], fill="red")
        chizma.text((3, y + 3), str(y), fill="red")
    bufer = io.BytesIO()
    rasm.save(bufer, "PNG")
    await message.answer_document(BufferedInputFile(bufer.getvalue(), filename="grid.png"))


@router.message(buyruq("click"))
async def nuqtaga_bos(message: Message):
    sonlar = qiymat(message).split()
    eni, boyi = pyautogui.size()
    if len(sonlar) != 2 or not all(s.isdecimal() for s in sonlar):
        await message.answer("⚠️ Masalan: click 500 300")
        return
    x, y = int(sonlar[0]), int(sonlar[1])
    if not (0 <= x < eni and 0 <= y < boyi):
        await message.answer(f"⚠️ Ekran o'lchami: {eni}x{boyi}")
        return
    pyautogui.click(x, y)
    await asyncio.sleep(1)
    await admin.ekran_yubor(message, izoh=f"🖱 {x}, {y}")


@router.message(buyruq("light"))
async def yorqinlik(message: Message):
    son = qiymat(message)
    if not son.isdecimal() or not 0 <= int(son) <= 100:
        await message.answer("⚠️ Masalan: light 50")
        return
    skript = (
        "Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | "
        "Invoke-CimMethod -MethodName WmiSetBrightness "
        f"-Arguments @{{Timeout=1; Brightness={int(son)}}}"
    )
    javob = await asyncio.to_thread(
        subprocess.run, ["powershell", "-NoProfile", "-Command", skript], capture_output=True
    )
    await message.answer("🔆 O'zgartirildi." if javob.returncode == 0 else "❌ Bu ekranda ishlamadi.")


@router.message(F.text.lower() == "wifi")
async def wifi(message: Message):
    javob = await asyncio.to_thread(
        subprocess.run, ["netsh", "wlan", "show", "interfaces"], capture_output=True
    )
    matn = javob.stdout.decode("cp866", errors="ignore").strip()
    await message.answer(matn[:4000] or "❌ Wi-Fi ma'lumoti topilmadi.")


@router.message(buyruq("off"))
async def kechikib_ochir(message: Message):
    son = qiymat(message)
    if not son.isdecimal() or not 1 <= int(son) <= 1440:
        await message.answer("⚠️ Masalan: off 30 (daqiqa)")
        return
    subprocess.Popen(["shutdown", "/s", "/t", str(int(son) * 60)])
    await message.answer(f"⏻ {son} daqiqadan keyin o'chadi. Bekor qilish: ⚡ Quvvat tugmasi.")


@router.message(F.text.lower() == "ls")
@router.message(buyruq("ls"))
async def papka_korish(message: Message):
    yol = ichki_yol(message.text[2:].strip())
    if yol is None or not yol.is_dir():
        await message.answer("❌ Bunday papka yo'q.")
        return
    nomlar = [("📁 " if f.is_dir() else "📄 ") + f.name for f in sorted(yol.iterdir())]
    await message.answer("\n".join(nomlar)[:4000] or "Papka bo'sh.")


@router.message(buyruq("file"))
async def fayl_och(message: Message):
    yol = ichki_yol(qiymat(message))
    if yol is None or not yol.exists():
        await message.answer("❌ Topilmadi.")
        return
    if yol.suffix.lower() in XAVFLI:
        await message.answer("⛔ Bu turdagi faylni ochmayman.")
        return
    os.startfile(yol)
    await asyncio.sleep(2)
    await admin.ekran_yubor(message, izoh=f"📂 {yol.name}")
