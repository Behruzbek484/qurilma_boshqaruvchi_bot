import asyncio
import io
import json
import platform
import subprocess
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

import cv2
import psutil
import pyautogui
import pyperclip
from aiogram import BaseMiddleware, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message, ReplyKeyboardRemove
from PIL import ImageGrab

from config import ADMIN_ID, BOT_PIN
from keyboards import (
    BEKOR,
    BRAUZER,
    EKRAN,
    HOLAT,
    QULFLASH,
    YORDAM,
    bekor_kb,
    brauzer_pult,
    VSCODE,
    KAMERA,
    pc_menu,
    BATAREYA,
    BUFER,
    MEDIA,
    QUVVAT,
    media_pult,
    quvvat_pult,
    SICHQONCHA,
    KLAVISH,
    DASTUR,
    FAYLLAR,
    sichqoncha_pult,
    klavish_pult,
    dastur_pult,
)


router = Router()
router.message.filter(F.from_user.id == ADMIN_ID)
router.callback_query.filter(F.from_user.id == ADMIN_ID)
SOROVLAR = []
LIMIT = 120
OYNA = 60

HOLAT_FAYL = Path(__file__).resolve().parent / "holat.json"
QULF_MUDDATI = 12 * 3600


def _holat_oqish() -> float:
    try:
        if HOLAT_FAYL.exists():
            data = json.loads(HOLAT_FAYL.read_text(encoding="utf-8"))
            return float(data.get("ochiq_vaqt", 0))
    except Exception:
        pass
    return 0.0


def _holat_saqlash(vaqt: float):
    try:
        HOLAT_FAYL.write_text(json.dumps({"ochiq_vaqt": vaqt}), encoding="utf-8")
    except Exception:
        pass


_OCHIQ_VAQTI = _holat_oqish()
OCHIQ = (time.time() - _OCHIQ_VAQTI) < QULF_MUDDATI


class RateLimitMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        global SOROVLAR, OCHIQ
        hozir = time.time()
        if OCHIQ and (hozir - _OCHIQ_VAQTI) >= QULF_MUDDATI:
            OCHIQ = False
            _holat_saqlash(0)

        SOROVLAR = [t for t in SOROVLAR if hozir - t < OYNA]

        if len(SOROVLAR) >= LIMIT:
            return

        SOROVLAR.append(hozir)
        return await handler(event, data)

router.message.middleware(RateLimitMiddleware())


@router.message(F.text == QULFLASH)
async def qulflash(message: Message, state: FSMContext):
    global OCHIQ, _OCHIQ_VAQTI
    OCHIQ = False
    _OCHIQ_VAQTI = 0.0
    _holat_saqlash(0)
    await state.clear()
    await message.answer("🔒 Tizim qulflandi.", reply_markup=ReplyKeyboardRemove())

@router.message(lambda message: not OCHIQ)
async def pin_tekshir(message: Message):
    global OCHIQ, _OCHIQ_VAQTI
    if message.text == BOT_PIN:
        OCHIQ = True
        _OCHIQ_VAQTI = time.time()
        _holat_saqlash(_OCHIQ_VAQTI)
        try:
            await message.delete()
        except Exception:
            pass
        await message.answer("🔓 Ruxsat berildi! (12 soat ochiq turadi)", reply_markup=pc_menu)
    else:
        await message.answer(
            "🔒 Tizim qulflangan. Kirish uchun PIN-kodni yozing:",
            reply_markup=ReplyKeyboardRemove(),
        )


MATN = (
    "🖥 Noutbuk boshqaruv paneli\n\n"
    "📊 Tizim holati (/status)\n"
    "📸 Skrinshot (/screen)\n"
    "📷 Kamera (/camera)\n"
    "🌐 Brauzer (/browser)\n\n"
    "⌨️ write matn - yozib Enter bosadi\n"
    "⌨️ type matn - faqat yozadi\n"
    "📂 cd nom - sahifadan topib bosadi\n\n"
    "📎 Fayl yuborsangiz, Downloads papkasiga saqlanadi\n"
    "📤 get fayl_nomi - Downloads'dan faylni yuboradi\n"
    "⏰ timer 10 - 10 daqiqadan keyin eslatadi"
)


@router.message(CommandStart())
@router.message(Command("help"))
@router.message(F.text == YORDAM)
async def panel(message: Message):
    await message.answer(MATN, reply_markup=pc_menu)


@router.message(Command("status"))
@router.message(F.text == HOLAT)
async def tizim_holati(message: Message):
    vaqt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    javob = (
        f"💻 Qurilma: {platform.node()}\n"
        f"⚙️ Tizim: {platform.system()} {platform.release()}\n"
        f"🕒 Vaqt: {vaqt}"
    )
    await message.answer(javob)


@router.message(Command("screen"))
@router.message(F.text == EKRAN)
async def skrinshot(message: Message):
    await ekran_yubor(message)

def kadr_ol() -> bytes | None:
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    try:
        if not cap.isOpened():
            return None

        for _ in range(5):
            cap.read()

        ret, frame = cap.read()
        if not ret:
            return None

        ok, buffer = cv2.imencode(".jpg", frame)
        return buffer.tobytes() if ok else None
    except Exception:
        return None
    finally:
        cap.release()


@router.message(Command("camera"))
@router.message(F.text == KAMERA)
async def kamera_handler(message: Message):
    kutish = await message.answer("📷 Kamera ishga tushirilmoqda...")
    rasm_bayt = await asyncio.to_thread(kadr_ol)

    if rasm_bayt is None:
        await kutish.edit_text("❌ Kameraga ulanib bo'lmadi yoki kamera band.")
        return

    await kutish.delete()
    fayl = BufferedInputFile(rasm_bayt, filename="kamera.jpg")
    await message.answer_photo(
        photo=fayl,
        caption="📷 Veb-kamera kadri",
        reply_markup=pc_menu,
    )


@router.message(F.text == VSCODE)
async def vscode_ochish(message: Message):
    try:
        subprocess.Popen(["cmd", "/c", "start", "code"])
        await message.answer("⏳ VS Code ochilmoqda...")
        await asyncio.sleep(3)
        await ekran_yubor(message, izoh="💻 VS Code", pult=brauzer_pult)
    except Exception as e:
        await message.answer(f"❌ Xatolik: {e}", reply_markup=pc_menu)


@router.message(F.text == BATAREYA)
async def batareya(message: Message):
    holat = psutil.sensors_battery()
    ram = psutil.virtual_memory().percent
    cpu = await asyncio.to_thread(psutil.cpu_percent, 1)
    if holat is None:
        quvvat = "Batareya topilmadi"
    else:
        manba = "quvvatlanmoqda" if holat.power_plugged else "batareyada"
        quvvat = f"🔋 {holat.percent}% ({manba})"
    await message.answer(f"{quvvat}\n🧠 RAM: {ram}%\n⚙️ CPU: {cpu}%")


@router.message(F.text == BUFER)
async def bufer_oqi(message: Message):
    matn = pyperclip.paste()
    await message.answer(matn[:4000] if matn.strip() else "📋 Buferda matn yo'q.")


@router.message(F.text == MEDIA)
async def media_menyu(message: Message):
    await message.answer("🎵 Ovoz va media:", reply_markup=media_pult)


@router.callback_query(F.data.startswith("md_"))
async def media_boshqaruv(call: CallbackQuery):
    if not OCHIQ:
        await call.answer("🔒 Tizim qulflangan")
        return
    pyautogui.press(call.data.removeprefix("md_"))
    await call.answer("✅")


@router.message(F.text == QUVVAT)
async def quvvat_menyu(message: Message):
    await message.answer("⚡ Nima qilamiz?", reply_markup=quvvat_pult)


@router.callback_query(F.data.startswith("pw_"))
async def quvvat_boshqaruv(call: CallbackQuery):
    if not OCHIQ:
        await call.answer("🔒 Tizim qulflangan")
        return
    buyruqlar = {
        "pw_lock": ["rundll32.exe", "user32.dll,LockWorkStation"],
        "pw_off": ["shutdown", "/s", "/t", "60"],
        "pw_restart": ["shutdown", "/r", "/t", "60"],
        "pw_cancel": ["shutdown", "/a"],
    }
    subprocess.Popen(buyruqlar[call.data])
    await call.answer("✅ Bajarildi")


@router.message(F.document)
async def fayl_saqla(message: Message):
    papka = Path.home() / "Downloads"
    papka.mkdir(exist_ok=True)
    nom = Path(message.document.file_name or "fayl").name
    yol = papka / nom
    if yol.exists():
        yol = papka / f"{int(time.time())}_{nom}"
    try:
        await message.bot.download(message.document, destination=yol)
        await message.answer(f"✅ Saqlandi: {yol}")
    except Exception as e:
        await message.answer(f"❌ Saqlab bo'lmadi: {e}")


@router.message(F.text == SICHQONCHA)
async def sichqoncha_menyu(message: Message):
    await ekran_yubor(message, izoh="🖱 Sichqoncha", pult=sichqoncha_pult)


@router.callback_query(F.data.startswith("ms_"))
async def sichqoncha_boshqaruv(call: CallbackQuery):
    if not OCHIQ:
        await call.answer("🔒 Tizim qulflangan")
        return
    amal = call.data.removeprefix("ms_")
    surish = {"up": (0, -80), "down": (0, 80), "left": (-80, 0), "right": (80, 0)}
    if amal in surish:
        pyautogui.moveRel(*surish[amal])
    elif amal == "click":
        pyautogui.click()
    elif amal == "double":
        pyautogui.doubleClick()
    elif amal == "context":
        pyautogui.rightClick()
    await call.answer()
    await asyncio.sleep(0.5)
    await ekran_yubor(call.message, izoh="🖱 Sichqoncha", pult=sichqoncha_pult)


@router.message(F.text == KLAVISH)
async def klavish_menyu(message: Message):
    await message.answer("⌨️ Klavishni tanlang:", reply_markup=klavish_pult)


@router.callback_query(F.data.startswith("kl_"))
async def klavish_bos(call: CallbackQuery):
    if not OCHIQ:
        await call.answer("🔒 Tizim qulflangan")
        return
    pyautogui.hotkey(*call.data.removeprefix("kl_").split("+"))
    await call.answer("✅")


@router.message(F.text == DASTUR)
async def dastur_menyu(message: Message):
    await message.answer("🚀 Qaysi dasturni ochamiz?", reply_markup=dastur_pult)


@router.callback_query(F.data.startswith("ap_"))
async def dastur_och(call: CallbackQuery):
    if not OCHIQ:
        await call.answer("🔒 Tizim qulflangan")
        return
    subprocess.Popen(["cmd", "/c", "start", call.data.removeprefix("ap_")])
    await call.answer("✅ Ochildi")


@router.message(F.text == FAYLLAR)
async def fayllar_royxati(message: Message):
    papka = Path.home() / "Downloads"
    fayllar = [f for f in papka.glob("*") if f.is_file()]
    fayllar.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    if not fayllar:
        await message.answer("📁 Downloads papkasida fayl yo'q.")
        return
    royxat = "\n".join(f.name for f in fayllar[:15])
    await message.answer(f"📁 Oxirgi fayllar:\n\n{royxat}\n\nOlish uchun: get fayl_nomi"[:4000])


@router.message(F.text.lower().startswith("get "))
async def fayl_yubor(message: Message):
    nom = Path(message.text[4:].strip()).name
    yol = Path.home() / "Downloads" / nom
    if not yol.is_file():
        await message.answer("❌ Bunday fayl topilmadi.")
        return
    if yol.stat().st_size > 50 * 1024 * 1024:
        await message.answer("❌ Fayl 50 MB dan katta.")
        return
    await message.answer_document(FSInputFile(yol))


@router.message(F.text.lower().startswith("timer "))
async def taymer(message: Message):
    son = message.text[6:].strip()
    if not son.isdecimal() or not 1 <= int(son) <= 1440:
        await message.answer("⚠️ Masalan: timer 10 (1 dan 1440 daqiqagacha)")
        return
    await message.answer(f"⏰ {son} daqiqadan keyin eslataman.")
    await asyncio.sleep(int(son) * 60)
    await message.answer(f"⏰ {son} daqiqa o'tdi!")


class BrauzerHolati(StatesGroup):
    sorov_kutish = State()

@router.message(Command("browser"))
@router.message(F.text == BRAUZER)
async def brauzer_sorash(message: Message, state: FSMContext):
    await state.set_state(BrauzerHolati.sorov_kutish)
    await message.answer(
        "🌐 Sayt manzilini (masalan: kun.uz) yoki qidiruv so‘zini yozing:",
        reply_markup=bekor_kb,
    )

@router.message(BrauzerHolati.sorov_kutish, F.text == BEKOR)
async def brauzer_bekor(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Bekor qilindi.", reply_markup=pc_menu)

@router.message(BrauzerHolati.sorov_kutish)
async def brauzer_bajar(message: Message, state: FSMContext):
    matn = (message.text or "").strip()
    if not matn:
        await message.answer("⚠️ Iltimos, matn yoki sayt manzilini yozing:")
        return

    await state.clear()

    if "." in matn and " " not in matn:
        url = matn if matn.startswith(("http://", "https://")) else f"https://{matn}"
    else:
        url = f"https://www.google.com/search?q={quote_plus(matn)}"

    try:
        subprocess.Popen(["cmd", "/c", "start", "chrome", url.replace("&", "^&")])
        await message.answer("⏳ Sahifa ochilmoqda, 3 soniyadan so‘ng ekran yuboriladi...")
        await asyncio.sleep(3)
        await ekran_yubor(message, izoh=f"🌐 {matn}", pult=brauzer_pult)
    except Exception as e:
        await message.answer(f"❌ Xatolik: {e}", reply_markup=pc_menu)


async def ekran_yubor(message: Message, izoh: str = "🖥 Joriy ekran", pult=None):
    bufer = io.BytesIO()
    ImageGrab.grab().convert("RGB").save(bufer, "JPEG", quality=65, optimize=True)
    await message.answer_photo(
        BufferedInputFile(bufer.getvalue(), filename="screen.jpg"),
        caption=izoh,
        reply_markup=pult or pc_menu,
    )


def sariq_nuqtani_top():
    rasm = ImageGrab.grab().convert("RGB")
    eni, boyi = rasm.size
    piksel = rasm.load()
    for y in range(100, boyi - 50, 4):
        for x in range(50, eni - 50, 4):
            r, g, b = piksel[x, y]
            if r > 240 and 135 <= g <= 165 and 35 <= b <= 65:
                return x + 10, y + 5
    return None

@router.message(F.text.lower().startswith("cd "))
async def bolimga_kirish(message: Message):
    soz = message.text[3:].strip()
    if not soz:
        await message.answer("⚠️ Masalan: cd Iqtisodiyot")
        return

    pyperclip.copy(soz)
    pyautogui.hotkey("ctrl", "f")
    await asyncio.sleep(0.3)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.hotkey("ctrl", "v")
    await asyncio.sleep(0.6)

    nuqta = sariq_nuqtani_top()
    pyautogui.press("esc")
    await asyncio.sleep(0.2)

    if nuqta:
        pyautogui.click(nuqta[0], nuqta[1])
        await asyncio.sleep(3)
        await ekran_yubor(message, izoh=f"📂 {soz}", pult=brauzer_pult)
    else:
        await message.answer(f"❌ '{soz}' sahifada topilmadi.", reply_markup=brauzer_pult)

@router.callback_query(F.data.startswith("br_"))
async def brauzer_boshqaruv(call: CallbackQuery):
    if not OCHIQ:
        await call.answer("🔒 Tizim qulflangan")
        return

    amal = call.data
    if amal == "br_down":
        pyautogui.press("pagedown")
    elif amal == "br_up":
        pyautogui.press("pageup")
    elif amal == "br_back":
        pyautogui.hotkey("alt", "left")
    elif amal == "br_close":
        pyautogui.hotkey("ctrl", "w")
        await call.message.answer("❌ Tab yopildi.", reply_markup=pc_menu)
        await call.answer()
        return

    await call.answer()
    await asyncio.sleep(1)
    await ekran_yubor(call.message, izoh="🌐 Yangilangan sahifa", pult=brauzer_pult)


@router.message(lambda m: m.text and m.text.lower().startswith(("write ", "type ")))
async def matn_yozish(message: Message):
    buyruq, _, matn = message.text.partition(" ")
    matn = matn.strip()
    if not matn:
        await message.answer("⚠️ Masalan: write salom dunyo")
        return

    pyperclip.copy(matn)
    pyautogui.hotkey("ctrl", "v")

    if buyruq.lower() == "write":
        await asyncio.sleep(0.2)
        pyautogui.press("enter")

    await asyncio.sleep(1.5)
    await ekran_yubor(message, izoh=f"⌨️ Yozildi: {matn}", pult=brauzer_pult)
