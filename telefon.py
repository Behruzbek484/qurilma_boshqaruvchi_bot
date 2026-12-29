import asyncio
import base64
import io
import json
import re
import secrets
import socket
import subprocess
from pathlib import Path

import qrcode
from aiogram import F, Router
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from PIL import Image
from zeroconf import ServiceStateChange
from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo, AsyncZeroconf

import admin
from config import ADMIN_ID
from keyboards import TELEFON
from qoshimcha import buyruq, qiymat

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)
router.callback_query.filter(F.from_user.id == ADMIN_ID, lambda call: admin.OCHIQ)

ADB_PATH = Path(__file__).resolve().parent / "platform-tools" / "adb.exe"
_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_ws_agent = None
_ws_pending: dict[str, asyncio.Future] = {}


def set_ws_agent(ws):
    global _ws_agent
    _ws_agent = ws


def clear_ws_agent(ws):
    global _ws_agent
    if _ws_agent is ws:
        _ws_agent = None


def handle_ws_reply(raw: str):
    try:
        data = json.loads(raw)
        req_id = data.get("id")
        if req_id and req_id in _ws_pending and not _ws_pending[req_id].done():
            _ws_pending[req_id].set_result(data)
    except Exception:
        pass


async def _ws_cmd(payload: dict, timeout: float = 8.0) -> dict | None:
    if _ws_agent is None or _ws_agent.closed:
        return None
    req_id = secrets.token_hex(4)
    payload["id"] = req_id
    fut = asyncio.get_running_loop().create_future()
    _ws_pending[req_id] = fut
    try:
        await _ws_agent.send_json(payload)
        return await asyncio.wait_for(fut, timeout=timeout)
    except Exception:
        return None
    finally:
        _ws_pending.pop(req_id, None)


async def agent_ekran_yoki_adb() -> bytes | None:
    if _ws_agent is not None and not _ws_agent.closed:
        res = await _ws_cmd({"cmd": "screen"}, timeout=10.0)
        if res and res.get("image"):
            return base64.b64decode(res["image"])
    return await asyncio.to_thread(telefon_ekran_jpeg)


async def agent_yoki_adb_bos(rx: float, ry: float):
    if _ws_agent is not None and not _ws_agent.closed:
        await _ws_cmd({"cmd": "tap", "rx": rx, "ry": ry}, timeout=3.0)
        return
    w, h = await asyncio.to_thread(telefon_olchami)
    await asyncio.to_thread(telefon_bos, int(rx * w), int(ry * h))


async def agent_yoki_adb_tugma(keycode: int):
    if _ws_agent is not None and not _ws_agent.closed:
        await _ws_cmd({"cmd": "key", "keycode": keycode}, timeout=3.0)
        return
    await asyncio.to_thread(telefon_tugma, keycode)


async def agent_yoki_adb_sur(dy: int):
    if _ws_agent is not None and not _ws_agent.closed:
        await _ws_cmd({"cmd": "swipe", "dy": dy}, timeout=3.0)
        return
    w, h = await asyncio.to_thread(telefon_olchami)
    await asyncio.to_thread(telefon_sur, w // 2, h // 2, w // 2, max(50, min(h - 50, h // 2 + dy)))


async def agent_holati() -> str | None:
    if _ws_agent is not None and not _ws_agent.closed:
        res = await _ws_cmd({"cmd": "info"}, timeout=5.0)
        if res:
            return f"📲 Qurilma: {res.get('model', 'Android')} (APK)\n🔋 Batareya: {res.get('battery', '?')}%"
    devs = await asyncio.to_thread(qurilmalar)
    if devs:
        return await asyncio.to_thread(telefon_holati)
    return None

TELEFON_PULT = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="📸 Telefon ekrani", callback_data="ph_screen"),
            InlineKeyboardButton(text="🔋 Holat", callback_data="ph_info"),
        ],
        [
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="ph_key_4"),
            InlineKeyboardButton(text="🏠 Bosh ekran", callback_data="ph_key_3"),
            InlineKeyboardButton(text="🗂 Oynalar", callback_data="ph_key_187"),
        ],
        [
            InlineKeyboardButton(text="🔉 Ovoz -", callback_data="ph_key_25"),
            InlineKeyboardButton(text="🔊 Ovoz +", callback_data="ph_key_24"),
            InlineKeyboardButton(text="🔒 Quvvat", callback_data="ph_key_26"),
        ],
    ]
)

ULANISH_YOLLARI = (
    "📲 Telefon ulanmagan.\n\n"
    "Ulash uchun:\n"
    "1) Telefonda: Sozlamalar -> Telefon haqida -> Yig'ish raqami (7 marta bosing)\n"
    "2) Dasturchi parametrlari -> Wi-Fi orqali debugging (Wireless debugging) ni yoqing\n"
    "3) Pastdagi «📷 QR kod bilan ulash» tugmasini bosing!"
)

ULASH_TUGMA = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="📷 QR kod bilan ulash", callback_data="ph_qr")]
    ]
)


def _adb(*args: str, timeout: int = 10) -> tuple[int, bytes, bytes]:
    if not ADB_PATH.exists():
        return -1, b"", b"adb.exe topilmadi"
    res = subprocess.run(
        [str(ADB_PATH), *args],
        capture_output=True,
        timeout=timeout,
        creationflags=_FLAGS,
    )
    return res.returncode, res.stdout, res.stderr


def qurilmalar() -> list[str]:
    code, out, _ = _adb("devices")
    if code != 0:
        return []
    royxat = []
    for line in out.decode("utf-8", errors="ignore").splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            royxat.append(parts[0])
    return royxat


def telefon_olchami() -> tuple[int, int]:
    code, out, _ = _adb("shell", "wm", "size")
    if code == 0:
        m = re.search(r"(\d+)x(\d+)", out.decode("utf-8", errors="ignore"))
        if m:
            return int(m.group(1)), int(m.group(2))
    return 1080, 2400


def telefon_ekran_jpeg() -> bytes | None:
    if not qurilmalar():
        return None
    code, out, _ = _adb("exec-out", "screencap", "-p", timeout=15)
    if code != 0 or not out:
        return None
    try:
        img = Image.open(io.BytesIO(out)).convert("RGB")
        bufer = io.BytesIO()
        img.save(bufer, "JPEG", quality=70, optimize=True)
        return bufer.getvalue()
    except Exception:
        return None


def telefon_holati() -> str:
    devs = qurilmalar()
    if not devs:
        return "❌ Telefon ulanmagan."
    _, model_out, _ = _adb("shell", "getprop", "ro.product.model")
    _, bat_out, _ = _adb("shell", "dumpsys", "battery")
    model = model_out.decode("utf-8", errors="ignore").strip() or devs[0]
    level = "?"
    for line in bat_out.decode("utf-8", errors="ignore").splitlines():
        if "level:" in line:
            level = line.split(":", 1)[1].strip()
            break
    return f"📲 Qurilma: {model}\n🔗 Ulanish: {devs[0]}\n🔋 Batareya: {level}%"


def telefon_bos(x: int, y: int):
    _adb("shell", "input", "tap", str(x), str(y))


def telefon_sur(x1: int, y1: int, x2: int, y2: int):
    _adb("shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), "250")


def telefon_tugma(keycode: int):
    _adb("shell", "input", "keyevent", str(keycode))


def telefon_matn(matn: str):
    xavfsiz = matn.replace(" ", "%s")
    _adb("shell", "input", "text", xavfsiz)


@router.message(F.text == TELEFON)
async def telefon_menyu(message: Message):
    holat = await agent_holati()
    if not holat:
        import webapp
        url_info = f"\n\n🌐 APK Server URL: {webapp.TUNNEL_URL or 'kutilmoqda...'}"
        await message.answer(ULANISH_YOLLARI + url_info, reply_markup=ULASH_TUGMA)
        return
    rasm = await agent_ekran_yoki_adb()
    if rasm:
        await message.answer_photo(
            BufferedInputFile(rasm, filename="phone.jpg"),
            caption=holat,
            reply_markup=TELEFON_PULT,
        )
    else:
        await message.answer(holat, reply_markup=TELEFON_PULT)


@router.callback_query(F.data == "ph_screen")
async def telefon_ekran_yubor(call: CallbackQuery):
    rasm = await agent_ekran_yoki_adb()
    if not rasm:
        await call.answer("❌ Telefon ulanmagan", show_alert=True)
        return
    await call.message.answer_photo(
        BufferedInputFile(rasm, filename="phone.jpg"),
        caption="📲 Telefon ekrani",
        reply_markup=TELEFON_PULT,
    )
    await call.answer()


@router.callback_query(F.data == "ph_info")
async def telefon_info(call: CallbackQuery):
    holat = await agent_holati() or "❌ Telefon ulanmagan."
    await call.answer(holat, show_alert=True)


@router.callback_query(F.data.startswith("ph_key_"))
async def telefon_tugma_bos(call: CallbackQuery):
    kod = int(call.data.removeprefix("ph_key_"))
    await agent_yoki_adb_tugma(kod)
    await call.answer("✅")


@router.message(buyruq("phone_pair"))
async def telefon_pair(message: Message):
    qismlar = qiymat(message).split()
    if len(qismlar) != 2:
        await message.answer("⚠️ Masalan: phone_pair 192.168.1.15:37123 123456")
        return
    _, out, err = await asyncio.to_thread(_adb, "pair", qismlar[0], qismlar[1], timeout=15)
    javob = (out + err).decode("utf-8", errors="ignore").strip()
    await message.answer(javob or "Bajarildi.")


@router.message(buyruq("phone_connect"))
async def telefon_connect(message: Message):
    manzil = qiymat(message)
    if not manzil:
        await message.answer("⚠️ Masalan: phone_connect 192.168.1.15:5555")
        return
    _, out, err = await asyncio.to_thread(_adb, "connect", manzil, timeout=15)
    javob = (out + err).decode("utf-8", errors="ignore").strip()
    await message.answer(javob or "Bajarildi.", reply_markup=TELEFON_PULT)


@router.message(buyruq("phone_tap"))
async def telefon_tap_cmd(message: Message):
    sonlar = qiymat(message).split()
    if len(sonlar) != 2 or not all(s.isdecimal() for s in sonlar):
        await message.answer("⚠️ Masalan: phone_tap 540 1200")
        return
    await asyncio.to_thread(telefon_bos, int(sonlar[0]), int(sonlar[1]))
    await message.answer("✅ Bosildi.")


@router.message(buyruq("phone_text"))
async def telefon_text_cmd(message: Message):
    matn = qiymat(message)
    if not matn:
        await message.answer("⚠️ Masalan: phone_text salom")
        return
    await asyncio.to_thread(telefon_matn, matn)
    await message.answer("⌨️ Telefonga yozildi.")


async def _qr_ulanish_kut(message: Message, service_name: str, password: str):
    azc = AsyncZeroconf()
    paired = asyncio.Event()
    connected = asyncio.Event()
    connect_target: list[str] = []

    async def _handle_service(zc, service_type: str, name: str):
        info = AsyncServiceInfo(service_type, name)
        await info.async_request(zc, 3000)
        if not info.addresses or not info.port:
            return
        ip = socket.inet_ntoa(info.addresses[0])
        addr = f"{ip}:{info.port}"

        if service_type == "_adb-tls-pairing._tcp.local." and service_name in name and not paired.is_set():
            code, out, err = await asyncio.to_thread(_adb, "pair", addr, password, timeout=15)
            txt = (out + err).decode("utf-8", errors="ignore").strip()
            if code == 0 and "Successfully paired" in txt:
                paired.set()
            else:
                await message.answer(f"⚠️ Pair natijasi: {txt}")
        elif service_type == "_adb-tls-connect._tcp.local." and not connected.is_set():
            connect_target.append(addr)
            if paired.is_set():
                code, out, err = await asyncio.to_thread(_adb, "connect", addr, timeout=15)
                if code == 0:
                    connected.set()

    def _on_change(zeroconf, service_type, name, state_change):
        if state_change in (ServiceStateChange.Added, ServiceStateChange.Updated):
            asyncio.create_task(_handle_service(zeroconf, service_type, name))

    browser = AsyncServiceBrowser(
        azc.zeroconf,
        ["_adb-tls-pairing._tcp.local.", "_adb-tls-connect._tcp.local."],
        handlers=[_on_change],
    )
    try:
        await asyncio.wait_for(paired.wait(), timeout=90)
        if not connected.is_set() and connect_target:
            await asyncio.to_thread(_adb, "connect", connect_target[-1], timeout=15)
            connected.set()
        else:
            await asyncio.wait_for(connected.wait(), timeout=15)
        holat = await asyncio.to_thread(telefon_holati)
        await message.answer(f"✅ Telefon muvaffaqiyatli ulandi!\n\n{holat}", reply_markup=TELEFON_PULT)
    except asyncio.TimeoutError:
        if paired.is_set():
            await message.answer("✅ Ulandi! Endi `📲 Telefon` tugmasini bosing.", reply_markup=TELEFON_PULT)
        else:
            await message.answer("⏱ QR kod vaqti tugadi (90s). Qaytadan urinib ko'ring.")
    finally:
        await browser.async_cancel()
        await azc.async_close()


@router.callback_query(F.data == "ph_qr")
@router.message(F.text.lower() == "phone_qr")
async def telefon_qr_boshla(event: CallbackQuery | Message):
    msg = event.message if isinstance(event, CallbackQuery) else event
    service_name = f"studio-{secrets.token_hex(3)}"
    password = secrets.token_hex(4)
    payload = f"WIFI:T:ADB;S:{service_name};P:{password};;"

    img = qrcode.make(payload)
    bufer = io.BytesIO()
    img.save(bufer, format="PNG")

    await msg.answer_photo(
        BufferedInputFile(bufer.getvalue(), filename="adb_qr.png"),
        caption=(
            "📷 Telefonda:\n"
            "Wi-Fi orqali debugging -> **Qurilmani QR kod orqali ulash** ni oching va shu QR kodni skanerlang (90 soniya)."
        ),
    )
    if isinstance(event, CallbackQuery):
        await event.answer()
    asyncio.create_task(_qr_ulanish_kut(msg, service_name, password))


@router.message(buyruq("phone_url"))
async def telefon_url_cmd(message: Message):
    url = qiymat(message)
    if not url:
        await message.answer("⚠️ Masalan: phone_url https://youtube.com")
        return
    await asyncio.to_thread(_adb, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url)
    await message.answer("🌐 Telefonda ochildi.")
