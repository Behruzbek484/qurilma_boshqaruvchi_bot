import asyncio
import base64
import json
import secrets

from aiogram import F, Router
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

import admin
from config import ADMIN_ID
from keyboards import TELEFON
from qoshimcha import buyruq, qiymat

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)
router.callback_query.filter(F.from_user.id == ADMIN_ID, lambda call: admin.OCHIQ)

_ws_agent = None
_ws_pending: dict[str, asyncio.Future] = {}

TELEFON_PULT = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="📸 Ekran", callback_data="ph_screen"),
            InlineKeyboardButton(text="🔋 Holat", callback_data="ph_info"),
            InlineKeyboardButton(text="🚨 Signal", callback_data="ph_cmd_alarm"),
        ],
        [
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="ph_key_4"),
            InlineKeyboardButton(text="🏠 Home", callback_data="ph_key_3"),
            InlineKeyboardButton(text="🗂 Oynalar", callback_data="ph_key_187"),
        ],
        [
            InlineKeyboardButton(text="⬅️", callback_data="ph_sw_left"),
            InlineKeyboardButton(text="⬆️", callback_data="ph_sw_up"),
            InlineKeyboardButton(text="⬇️", callback_data="ph_sw_down"),
            InlineKeyboardButton(text="➡️", callback_data="ph_sw_right"),
        ],
        [
            InlineKeyboardButton(text="🔉 -", callback_data="ph_vol_down"),
            InlineKeyboardButton(text="🔊 +", callback_data="ph_vol_up"),
            InlineKeyboardButton(text="⏯ Media", callback_data="ph_med_play_pause"),
            InlineKeyboardButton(text="🔒 Qulf", callback_data="ph_key_26"),
        ],
        [
            InlineKeyboardButton(text="🔔 Parda", callback_data="ph_key_901"),
            InlineKeyboardButton(text="⚙️ Tez menyu", callback_data="ph_key_902"),
            InlineKeyboardButton(text="📳 Vibratsiya", callback_data="ph_cmd_vibrate"),
        ],
    ]
)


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
    res = await _ws_cmd({"cmd": "screen"}, timeout=10.0)
    if res and res.get("image"):
        return base64.b64decode(res["image"])
    return None


async def agent_yoki_adb_bos(rx: float, ry: float, long_press: bool = False):
    await _ws_cmd({"cmd": "tap", "rx": rx, "ry": ry, "long": long_press}, timeout=3.0)


async def agent_yoki_adb_tugma(keycode: int):
    await _ws_cmd({"cmd": "key", "keycode": keycode}, timeout=3.0)


async def agent_yoki_adb_sur(dy: int = -400, direction: str = ""):
    payload = {"cmd": "swipe", "dy": dy}
    if direction:
        payload["dir"] = direction
    await _ws_cmd(payload, timeout=3.0)


async def agent_buyruq(payload: dict) -> dict | None:
    return await _ws_cmd(payload, timeout=5.0)


async def agent_holati() -> str | None:
    res = await _ws_cmd({"cmd": "info"}, timeout=5.0)
    if res:
        quvvat = "⚡ quvvatlanmoqda" if res.get("charging") else "batareyada"
        return (
            f"📲 {res.get('model', 'Android')} (Android {res.get('android', '?')})\n"
            f"🔋 Batareya: {res.get('battery', '?')}% ({quvvat})\n"
            f"🔊 Ovoz: {res.get('volume', '?')}"
        )
    return None


@router.message(F.text == TELEFON)
async def telefon_menyu(message: Message):
    holat = await agent_holati()
    if not holat:
        import webapp
        url = webapp.TUNNEL_URL or "kutilmoqda..."
        await message.answer(
            "📲 Telefon (Nazorat Agent APK) ulanmagan.\n\n"
            f"🌐 Server URL:\n{url}\n\n"
            "Telefondagi Nazorat Agent ilovasiga shu URL va BOT_PIN kodingizni kiritib «Saqlash va Ulash» ni bosing."
        )
        return
    rasm = await agent_ekran_yoki_adb()
    caption = (
        f"{holat}\n\n"
        "Buyruqlar: phone_msg, phone_say, phone_type, phone_url, phone_clip"
    )
    if rasm:
        await message.answer_photo(
            BufferedInputFile(rasm, filename="phone.jpg"),
            caption=caption,
            reply_markup=TELEFON_PULT,
        )
    else:
        await message.answer(caption, reply_markup=TELEFON_PULT)


@router.callback_query(F.data == "ph_screen")
async def telefon_ekran_yubor(call: CallbackQuery):
    rasm = await agent_ekran_yoki_adb()
    if not rasm:
        await call.answer("❌ Telefon ulanmagan yoki Accessibility yoqilmagan", show_alert=True)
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


@router.callback_query(F.data.startswith("ph_sw_"))
async def telefon_surish(call: CallbackQuery):
    direction = call.data.removeprefix("ph_sw_")
    await agent_yoki_adb_sur(direction=direction)
    await call.answer("✅")


@router.callback_query(F.data.startswith("ph_vol_"))
async def telefon_ovoz(call: CallbackQuery):
    direction = call.data.removeprefix("ph_vol_")
    await agent_buyruq({"cmd": "volume", "dir": direction})
    await call.answer("🔊")


@router.callback_query(F.data.startswith("ph_med_"))
async def telefon_media(call: CallbackQuery):
    action = call.data.removeprefix("ph_med_")
    await agent_buyruq({"cmd": "media", "action": action})
    await call.answer("⏯")


@router.callback_query(F.data.startswith("ph_cmd_"))
async def telefon_tezkor(call: CallbackQuery):
    cmd = call.data.removeprefix("ph_cmd_")
    await agent_buyruq({"cmd": cmd})
    await call.answer("✅ Yuborildi")


@router.message(buyruq("phone_msg"))
async def telefon_xabar(message: Message):
    matn = qiymat(message)
    if not matn:
        await message.answer("⚠️ Masalan: phone_msg Salom!")
        return
    await agent_buyruq({"cmd": "toast", "text": matn})
    await message.answer("💬 Telefonga chiqarildi.")


@router.message(buyruq("phone_say"))
async def telefon_gapir(message: Message):
    matn = qiymat(message)
    if not matn:
        await message.answer("⚠️ Masalan: phone_say Telefonni qo'y")
        return
    await agent_buyruq({"cmd": "say", "text": matn})
    await message.answer("🗣 Telefondan o'qilmoqda.")


@router.message(buyruq("phone_type"))
async def telefon_yoz(message: Message):
    matn = qiymat(message)
    if not matn:
        await message.answer("⚠️ Masalan: phone_type salom")
        return
    res = await agent_buyruq({"cmd": "type", "text": matn})
    await message.answer("⌨️ Yozildi." if res and res.get("ok") else "❌ Faol yozish maydoni topilmadi.")


@router.message(buyruq("phone_url"))
async def telefon_url(message: Message):
    url = qiymat(message)
    if not url:
        await message.answer("⚠️ Masalan: phone_url https://youtube.com")
        return
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    await agent_buyruq({"cmd": "open_url", "url": url})
    await message.answer("🌐 Telefonda ochildi.")


@router.message(F.text.lower() == "phone_clip")
async def telefon_bufer(message: Message):
    res = await agent_buyruq({"cmd": "get_clip"})
    txt = (res or {}).get("text", "").strip()
    await message.answer(f"📋 Telefon buferi:\n{txt[:3000]}" if txt else "📋 Telefon buferi bo'sh.")
