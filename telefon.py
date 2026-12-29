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

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)
router.callback_query.filter(F.from_user.id == ADMIN_ID, lambda call: admin.OCHIQ)

_ws_agent = None
_ws_pending: dict[str, asyncio.Future] = {}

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
            InlineKeyboardButton(text="🔒 Quvvat", callback_data="ph_key_26"),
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


async def agent_yoki_adb_bos(rx: float, ry: float):
    await _ws_cmd({"cmd": "tap", "rx": rx, "ry": ry}, timeout=3.0)


async def agent_yoki_adb_tugma(keycode: int):
    await _ws_cmd({"cmd": "key", "keycode": keycode}, timeout=3.0)


async def agent_yoki_adb_sur(dy: int):
    await _ws_cmd({"cmd": "swipe", "dy": dy}, timeout=3.0)


async def agent_holati() -> str | None:
    res = await _ws_cmd({"cmd": "info"}, timeout=5.0)
    if res:
        return f"📲 Qurilma: {res.get('model', 'Android')}\n🔋 Batareya: {res.get('battery', '?')}%"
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
