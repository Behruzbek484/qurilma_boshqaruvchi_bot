import asyncio
import ctypes
import io
import os
import secrets
import shutil
import socket
import string
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import quote_plus

import edge_tts

import psutil
import pyautogui
import pyperclip
from aiogram import F, Router
from aiogram.types import BufferedInputFile, Message
from PIL import ImageGrab

import admin
from config import ADMIN_ID

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)

QAYDLAR = Path(__file__).resolve().parent / "qaydlar.txt"

YORDAM_MATNI = (
    "➕ Qo'shimcha buyruqlar\n\n"
    "disk - diskdagi bo'sh joy\n"
    "uptime - noutbuk qachondan beri yoniq\n"
    "ip - lokal IP manzil\n"
    "jarayon - eng ko'p RAM yeyayotgan dasturlar\n"
    "kill nom.exe - dasturni yopish\n"
    "yt qidiruv - YouTube'dan qidirish\n"
    "say matn - noutbuk o'zbekcha ovoz chiqarib o'qiydi\n"
    "msg matn - ekranga xabar chiqaradi\n"
    "copy matn - buferga nusxalaydi\n"
    "gif 5 - ekranni 5 soniya yozib oladi\n"
    "find nom - fayl qidirish\n"
    "note matn - qayd saqlash\n"
    "notes - qaydlarni ko'rish\n"
    "clearnotes - qaydlarni o'chirish\n"
    "parol 12 - tasodifiy parol\n"
    "scroll 500 / scroll -500 - sahifani aylantirish\n"
    "calc (25+5)*4 - hisoblash\n"
    "kurs - valyuta kursi\n"
    "eslat 15 matn - eslatma\n"
    "screen 10 - 10 soniyadan keyin skrinshot\n"
    "windows - ochiq oynalar\n"
    "open nom - oynaga o'tish\n"
    "net - internet sarfi\n"
    "batwatch - batareya kamaysa ogohlantirish\n"
    "zip papka - Downloads'dagi papkani arxivlab yuborish\n"
    "sleep - uyqu rejimi\n"
    "rasm + wallpaper izohi - fon rasmini almashtirish\n\n"
    "🎛 Boshqaruv\n"
    "grid - koordinatali ekran\n"
    "click 500 300 - nuqtaga bosish\n"
    "key ctrl+shift+t - istalgan klavishlar\n"
    "light 50 - yorqinlik\n"
    "wifi - Wi-Fi holati\n"
    "off 30 - 30 daqiqadan keyin o'chirish\n"
    "ls Desktop - papkani ko'rish\n"
    "file Desktop/rasm.png - faylni ochish\n"
    "next, prev, present - taqdimot\n"
    "copyit, paste, save, undo, all\n"
    "newtab, reload, min, max, close\n\n"
    "🧩 Ilovalar\n"
    "apps - o'rnatilgan ilovalar\n"
    "app telegram - ilovani ochish\n"
    "quit telegram - oynasini yopish\n"
    "youtube, vscode, chrome, vlc, powerpoint - maxsus pultlar\n\n"
    "🤖 Avtomatik\n"
    "ish - ish rejimi\n"
    "daily 23:00 - har kuni o'chirish\n"
    "dwatch - yuklash tugashini kutish\n"
    "alarm - CPU va disk ogohlantirishi\n"
    "stopall - avtomatik vazifalarni to'xtatish"
)


def buyruq(nom):
    return F.text.lower().startswith(f"{nom} ")


def qiymat(message: Message):
    return message.text.partition(" ")[2].strip()


@router.message(F.text == "➕ Yana")
async def yordam(message: Message):
    await message.answer(YORDAM_MATNI)


@router.message(F.text.lower() == "disk")
async def disk(message: Message):
    joy = shutil.disk_usage(Path.home())
    gb = 1024 ** 3
    await message.answer(f"💽 Bo'sh: {joy.free / gb:.1f} GB / {joy.total / gb:.1f} GB")


@router.message(F.text.lower() == "uptime")
async def uptime(message: Message):
    soniya = int(time.time() - psutil.boot_time())
    await message.answer(f"⏱ {soniya // 3600} soat {soniya % 3600 // 60} daqiqa")


@router.message(F.text.lower() == "ip")
async def ip_manzil(message: Message):
    ulanish = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        ulanish.connect(("8.8.8.8", 80))
        await message.answer(f"🌍 Lokal IP: {ulanish.getsockname()[0]}")
    except OSError:
        await message.answer("❌ Internetga ulanish yo'q.")
    finally:
        ulanish.close()


@router.message(F.text.lower() == "jarayon")
async def jarayonlar(message: Message):
    royxat = []
    for p in psutil.process_iter(["name", "memory_info"]):
        if p.info["memory_info"]:
            royxat.append((p.info["memory_info"].rss, p.info["name"]))
    royxat.sort(reverse=True)
    matn = "\n".join(f"{nom}: {hajm // 1024 ** 2} MB" for hajm, nom in royxat[:10])
    await message.answer(matn or "Jarayonlar topilmadi.")


@router.message(buyruq("kill"))
async def yopish(message: Message):
    nom = qiymat(message).lower()
    soni = 0
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == nom and p.pid != os.getpid():
            try:
                p.terminate()
                soni += 1
            except psutil.Error:
                pass
    await message.answer(f"✅ {soni} ta jarayon yopildi." if soni else "❌ Yopilmadi.")


@router.message(buyruq("yt"))
async def youtube(message: Message):
    os.startfile(f"https://www.youtube.com/results?search_query={quote_plus(qiymat(message))}")
    await message.answer("▶️ YouTube ochildi.")


def _mp3_ijro_et(yol: str):
    winmm = ctypes.windll.winmm
    alias = f"bot_tts_{int(time.time() * 1000)}"
    try:
        winmm.mciSendStringW(f'open "{yol}" type mpegvideo alias {alias}', None, 0, None)
        winmm.mciSendStringW(f"play {alias} wait", None, 0, None)
    finally:
        winmm.mciSendStringW(f"close {alias}", None, 0, None)
        try:
            os.remove(yol)
        except OSError:
            pass


async def ovoz_chiqar(matn: str, ovoz: str = "uz-UZ-SardorNeural"):
    matn = matn.strip()[:500]
    if not matn:
        return
    try:
        fd, yol = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        await edge_tts.Communicate(matn, ovoz).save(yol)
        await asyncio.to_thread(_mp3_ijro_et, yol)
    except Exception:
        skript = (
            "Add-Type -AssemblyName System.Speech; "
            "(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak($env:MATN)"
        )
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(
            ["powershell", "-NoProfile", "-Command", skript],
            env={**os.environ, "MATN": matn},
            creationflags=flags,
        )


@router.message(buyruq("say"))
async def gapir(message: Message):
    matn = qiymat(message)
    if not matn:
        await message.answer("⚠️ Masalan: say Noutbukga tegma")
        return
    asyncio.create_task(ovoz_chiqar(matn))
    await message.answer("🗣 O'zbekcha o'qilmoqda...")


@router.message(buyruq("msg"))
async def xabar(message: Message):
    await message.answer("💬 Xabar ekranga chiqdi.")
    await asyncio.to_thread(pyautogui.alert, qiymat(message), "Telegram")
    await message.answer("✅ Xabar yopildi.")


@router.message(buyruq("copy"))
async def nusxala(message: Message):
    pyperclip.copy(qiymat(message))
    await message.answer("📋 Buferga nusxalandi.")


def gif_yoz(soniya):
    kadrlar = []
    for _ in range(soniya * 4):
        rasm = ImageGrab.grab().convert("RGB")
        rasm.thumbnail((800, 800))
        kadrlar.append(rasm)
        time.sleep(0.25)
    bufer = io.BytesIO()
    kadrlar[0].save(bufer, "GIF", save_all=True, append_images=kadrlar[1:], duration=250, loop=0)
    return bufer.getvalue()


@router.message(buyruq("gif"))
async def gif(message: Message):
    son = qiymat(message)
    if not son.isdecimal() or not 1 <= int(son) <= 15:
        await message.answer("⚠️ Masalan: gif 5 (1 dan 15 gacha)")
        return
    await message.answer("🎬 Yozilmoqda...")
    malumot = await asyncio.to_thread(gif_yoz, int(son))
    await message.answer_animation(BufferedInputFile(malumot, filename="ekran.gif"))


def fayl_qidir(nom):
    topilgan = []
    for papka in ("Desktop", "Documents", "Downloads"):
        for ildiz, _, fayllar in os.walk(Path.home() / papka):
            for f in fayllar:
                if nom in f.lower():
                    topilgan.append(os.path.join(ildiz, f))
                    if len(topilgan) == 15:
                        return topilgan
    return topilgan


@router.message(buyruq("find"))
async def qidir(message: Message):
    topilgan = await asyncio.to_thread(fayl_qidir, qiymat(message).lower())
    await message.answer("\n".join(topilgan)[:4000] or "❌ Hech narsa topilmadi.")


@router.message(buyruq("note"))
async def qayd_yoz(message: Message):
    with QAYDLAR.open("a", encoding="utf-8") as fayl:
        fayl.write(f"• {qiymat(message)}\n")
    await message.answer("📝 Saqlandi.")


@router.message(F.text.lower() == "notes")
async def qayd_oqi(message: Message):
    matn = QAYDLAR.read_text(encoding="utf-8") if QAYDLAR.exists() else ""
    await message.answer(matn[-4000:] or "📝 Qayd yo'q.")


@router.message(F.text.lower() == "clearnotes")
async def qayd_tozala(message: Message):
    QAYDLAR.unlink(missing_ok=True)
    await message.answer("🗑 Qaydlar o'chirildi.")


@router.message(buyruq("parol"))
async def parol(message: Message):
    son = qiymat(message)
    if not son.isdecimal() or not 8 <= int(son) <= 64:
        await message.answer("⚠️ Masalan: parol 12 (8 dan 64 gacha)")
        return
    belgilar = string.ascii_letters + string.digits + "!@#$%"
    await message.answer("".join(secrets.choice(belgilar) for _ in range(int(son))))


@router.message(buyruq("scroll"))
async def aylantir(message: Message):
    try:
        pyautogui.scroll(int(qiymat(message)))
        await message.answer("✅")
    except ValueError:
        await message.answer("⚠️ Masalan: scroll -500")
