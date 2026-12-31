import asyncio
import base64
import ctypes
import hashlib
import hmac
import json
import logging
import os
import re
import subprocess
from ctypes import wintypes
from pathlib import Path
from urllib.parse import parse_qsl

import psutil
import pyautogui
import pyperclip
from aiohttp import ClientSession, ClientTimeout, WSMsgType, web
from aiogram import F, Router
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

import admin
import himoya
import kuzatuv
import qoshimcha
import telefon
from config import ADMIN_ID, BOT_PIN, BOT_TOKEN, CF_TUNNEL_TOKEN, MINI_APP_URL
from keyboards import MINI_APP

_user32 = ctypes.windll.user32
_MOUSEEVENTF_LEFTDOWN = 0x0002
_MOUSEEVENTF_LEFTUP = 0x0004
_MOUSEEVENTF_RIGHTDOWN = 0x0008
_MOUSEEVENTF_RIGHTUP = 0x0010
_MOUSEEVENTF_WHEEL = 0x0800


def _tez_sichqoncha(action: str, body: dict):
    pt = wintypes.POINT()
    if action == "move":
        dx = max(-200, min(200, int(body.get("dx", 0))))
        dy = max(-200, min(200, int(body.get("dy", 0))))
        _user32.GetCursorPos(ctypes.byref(pt))
        _user32.SetCursorPos(pt.x + dx, pt.y + dy)
    elif action == "click_at":
        rx = float(body.get("rx", 0))
        ry = float(body.get("ry", 0))
        if 0.0 <= rx <= 1.0 and 0.0 <= ry <= 1.0:
            eni = _user32.GetSystemMetrics(0)
            boyi = _user32.GetSystemMetrics(1)
            x = max(0, min(eni - 1, int(rx * eni)))
            y = max(0, min(boyi - 1, int(ry * boyi)))
            _user32.SetCursorPos(x, y)
            _user32.mouse_event(_MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            _user32.mouse_event(_MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    elif action == "click":
        _user32.mouse_event(_MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        _user32.mouse_event(_MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    elif action == "double":
        for _ in range(2):
            _user32.mouse_event(_MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            _user32.mouse_event(_MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    elif action == "right":
        _user32.mouse_event(_MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
        _user32.mouse_event(_MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
    elif action == "scroll":
        delta = max(-1000, min(1000, int(body.get("delta", 0))))
        _user32.mouse_event(_MOUSEEVENTF_WHEEL, 0, 0, delta, 0)

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)

STATIC_DIR = Path(__file__).resolve().parent / "static"
CLOUDFLARED = Path(__file__).resolve().parent / "cloudflared.exe"
TUNNEL_URL: str | None = None
_tunnel_proc: asyncio.subprocess.Process | None = None
_tunnel_task: asyncio.Task | None = None
_watchdog_task: asyncio.Task | None = None
_runner: web.AppRunner | None = None
_bot = None
_last_phone_notify = 0.0

ALLOWED_HOTKEYS = {
    "esc": ["esc"],
    "enter": ["enter"],
    "space": ["space"],
    "alt+tab": ["alt", "tab"],
    "win+d": ["win", "d"],
    "ctrl+w": ["ctrl", "w"],
}


def verify_init_data(init_data: str) -> dict | None:
    if not init_data:
        return None
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
    calculated_hash = hmac.new(
        secret_key, data_check_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        return None

    try:
        user = json.loads(pairs.get("user", "{}"))
    except json.JSONDecodeError:
        return None

    if user.get("id") != ADMIN_ID:
        return None
    return user


def _auth_or_401(request: web.Request):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    if not verify_init_data(init_data):
        raise web.HTTPUnauthorized(text="Unauthorized")


async def handle_index(_request: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC_DIR / "index.html")


async def handle_screen(request: web.Request) -> web.Response:
    _auth_or_401(request)
    data = await asyncio.to_thread(kuzatuv.ekran_bayt)
    return web.Response(
        body=data,
        content_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


async def handle_status(request: web.Request) -> web.Response:
    _auth_or_401(request)
    faol = await asyncio.to_thread(kuzatuv.faol_ilova)
    royxat = await asyncio.to_thread(kuzatuv.ochiq_ilovalar)
    bat = psutil.sensors_battery()
    eni, boyi = pyautogui.size()
    stats = sorted(himoya.bugungi_faollik().items(), key=lambda x: x[1], reverse=True)[:10]

    return web.json_response(
        {
            "active": {"pid": faol[0], "name": faol[1], "title": faol[2]} if faol else None,
            "apps": [{"pid": p, "name": n, "title": t} for p, n, t in royxat[:15]],
            "blocked": himoya.bloklanganlar(),
            "stats": [{"name": n, "seconds": s, "label": himoya.format_vaqt(s)} for n, s in stats],
            "cpu": psutil.cpu_percent(interval=None),
            "ram": psutil.virtual_memory().percent,
            "battery": bat.percent if bat else None,
            "plugged": bat.power_plugged if bat else None,
            "screen": {"width": eni, "height": boyi},
        }
    )


async def handle_camera(request: web.Request) -> web.Response:
    _auth_or_401(request)
    data = await asyncio.to_thread(admin.kadr_ol)
    if not data:
        raise web.HTTPServiceUnavailable(text="Camera unavailable")
    return web.Response(
        body=data,
        content_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


async def handle_phone_screen(request: web.Request) -> web.Response:
    _auth_or_401(request)
    data = await telefon.agent_ekran_yoki_adb()
    if not data:
        raise web.HTTPServiceUnavailable(text="Phone not connected")
    return web.Response(
        body=data,
        content_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


async def handle_phone_action(request: web.Request) -> web.Response:
    _auth_or_401(request)
    body = await request.json()
    action = body.get("action")
    if action == "tap":
        rx = float(body.get("rx", 0))
        ry = float(body.get("ry", 0))
        await telefon.agent_yoki_adb_bos(rx, ry, bool(body.get("long", False)))
    elif action == "key":
        await telefon.agent_yoki_adb_tugma(int(body.get("keycode", 3)))
    elif action == "swipe":
        await telefon.agent_yoki_adb_sur(int(body.get("dy", -400)), str(body.get("dir", "")))
    elif action in {"volume", "media", "vibrate", "alarm", "toast", "say", "open_url"}:
        payload = dict(body)
        payload["cmd"] = action
        await telefon.agent_buyruq(payload)
    else:
        return web.json_response({"ok": False, "error": "Unknown phone action"}, status=400)
    return web.json_response({"ok": True})


async def handle_phone_ws(request: web.Request) -> web.WebSocketResponse:
    global _last_phone_notify
    pin = request.query.get("pin", "")
    if pin != BOT_PIN:
        raise web.HTTPUnauthorized(text="Bad PIN")
    ws = web.WebSocketResponse(max_msg_size=10 * 1024 * 1024, heartbeat=25)
    await ws.prepare(request)
    telefon.set_ws_agent(ws)
    logging.info("Android APK agent ulandi")
    now = asyncio.get_running_loop().time()
    if _bot is not None and (now - _last_phone_notify > 30):
        _last_phone_notify = now
        try:
            await _bot.send_message(ADMIN_ID, "📲 Telefon (Nazorat Agent) ulandi!")
        except Exception as e:
            logging.warning("Telefon ulanish xabari yuborilmadi: %s", e)
    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                telefon.handle_ws_reply(msg.data)
            elif msg.type == WSMsgType.ERROR:
                break
    finally:
        telefon.clear_ws_agent(ws)
        logging.info("Android APK agent uzildi")
    return ws


async def handle_mouse(request: web.Request) -> web.Response:
    _auth_or_401(request)
    try:
        body = await request.json()
        action = body.get("action")
        if action not in {"move", "click_at", "click", "double", "right", "scroll"}:
            return web.json_response({"ok": False, "error": "Unknown action"}, status=400)
        _tez_sichqoncha(action, body)
        return web.json_response({"ok": True})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


async def handle_key(request: web.Request) -> web.Response:
    _auth_or_401(request)
    body = await request.json()

    if "hotkey" in body:
        hk = str(body["hotkey"]).lower()
        if hk not in ALLOWED_HOTKEYS:
            raise web.HTTPBadRequest(text="Disallowed hotkey")
        await asyncio.to_thread(pyautogui.hotkey, *ALLOWED_HOTKEYS[hk])
    elif "text" in body:
        text = str(body["text"])
        if text:
            pyperclip.copy(text)
            await asyncio.to_thread(pyautogui.hotkey, "ctrl", "v")
            if body.get("enter"):
                await asyncio.sleep(0.1)
                await asyncio.to_thread(pyautogui.press, "enter")
    else:
        raise web.HTTPBadRequest(text="Missing key payload")

    return web.json_response({"ok": True})


async def handle_alert(request: web.Request) -> web.Response:
    _auth_or_401(request)
    body = await request.json()
    text = str(body.get("text", "")).strip()
    if not text:
        raise web.HTTPBadRequest(text="Empty text")
    asyncio.create_task(asyncio.to_thread(pyautogui.alert, text[:500], "Noutbuk egasidan xabar"))
    return web.json_response({"ok": True})


async def handle_kill(request: web.Request) -> web.Response:
    _auth_or_401(request)
    body = await request.json()
    pid = int(body.get("pid", 0))
    msg = await asyncio.to_thread(kuzatuv._jarayon_yop, pid)
    return web.json_response({"ok": True, "message": msg})


async def handle_say(request: web.Request) -> web.Response:
    _auth_or_401(request)
    body = await request.json()
    text = str(body.get("text", "")).strip()
    if not text:
        return web.json_response({"ok": False, "error": "Empty text"}, status=400)
    voice = str(body.get("voice", "uz-UZ-SardorNeural"))
    if voice not in {"uz-UZ-SardorNeural", "uz-UZ-MadinaNeural"}:
        voice = "uz-UZ-SardorNeural"
    asyncio.create_task(qoshimcha.ovoz_chiqar(text, voice))
    return web.json_response({"ok": True})


async def handle_block(request: web.Request) -> web.Response:
    _auth_or_401(request)
    body = await request.json()
    name = str(body.get("name", "")).strip()
    if not name:
        raise web.HTTPBadRequest(text="Empty name")
    return web.json_response({"ok": True, "blocked": himoya.blok_qosh(name)})


async def handle_unblock(request: web.Request) -> web.Response:
    _auth_or_401(request)
    body = await request.json()
    name = str(body.get("name", "")).strip()
    if not name:
        raise web.HTTPBadRequest(text="Empty name")
    return web.json_response({"ok": True, "blocked": himoya.blok_ochir(name)})


async def _start_tunnel(port: int):
    global TUNNEL_URL, _tunnel_proc
    if not CLOUDFLARED.exists():
        logging.warning("cloudflared.exe topilmadi: Mini App tunneli ishga tushmadi.")
        return

    pattern = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    if CF_TUNNEL_TOKEN and MINI_APP_URL:
        while True:
            TUNNEL_URL = MINI_APP_URL
            _tunnel_proc = await asyncio.create_subprocess_exec(
                str(CLOUDFLARED),
                "tunnel",
                "run",
                "--token",
                CF_TUNNEL_TOKEN,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
                creationflags=flags,
            )
            await _tunnel_proc.wait()
            await asyncio.sleep(3)

    while True:
        TUNNEL_URL = None
        pending_url = None
        _tunnel_proc = await asyncio.create_subprocess_exec(
            str(CLOUDFLARED),
            "tunnel",
            "--protocol",
            "http2",
            "--url",
            f"http://127.0.0.1:{port}",
            "--no-autoupdate",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
            creationflags=flags,
        )

        assert _tunnel_proc.stderr is not None
        while True:
            line = await _tunnel_proc.stderr.readline()
            if not line:
                break
            decoded = line.decode("utf-8", errors="ignore")
            match = pattern.search(decoded)
            if match:
                pending_url = match.group(0)
            if pending_url and "Registered tunnel connection" in decoded:
                TUNNEL_URL = pending_url
                logging.info("Mini App URL: %s", TUNNEL_URL)

        await _tunnel_proc.wait()
        TUNNEL_URL = None
        await asyncio.sleep(3)


async def _tunnel_tekshir(url: str) -> bool:
    try:
        async with ClientSession(timeout=ClientTimeout(total=6)) as s:
            async with s.get(url) as resp:
                return resp.status == 200
    except Exception:
        return False


async def _tunnel_watchdog():
    global TUNNEL_URL
    xato_soni = 0
    while True:
        await asyncio.sleep(45)
        if CF_TUNNEL_TOKEN and MINI_APP_URL:
            continue
        if _tunnel_proc is None or _tunnel_proc.returncode is not None:
            continue
        if not TUNNEL_URL:
            xato_soni += 1
        else:
            ok = await _tunnel_tekshir(TUNNEL_URL)
            xato_soni = 0 if ok else xato_soni + 1
        if xato_soni >= 2:
            xato_soni = 0
            logging.warning("Tunnel ishlamay qoldi, cloudflared qayta ishga tushirilmoqda...")
            TUNNEL_URL = None
            try:
                _tunnel_proc.terminate()
            except Exception:
                pass


async def start_webapp(port: int = 8765, bot=None):
    global _runner, _tunnel_task, _watchdog_task, _bot
    _bot = bot
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/screen", handle_screen)
    app.router.add_get("/api/camera", handle_camera)
    app.router.add_get("/api/phone/screen", handle_phone_screen)
    app.router.add_post("/api/phone/action", handle_phone_action)
    app.router.add_get("/ws/phone", handle_phone_ws)
    app.router.add_get("/api/status", handle_status)
    app.router.add_post("/api/mouse", handle_mouse)
    app.router.add_post("/api/key", handle_key)
    app.router.add_post("/api/alert", handle_alert)
    app.router.add_post("/api/say", handle_say)
    app.router.add_post("/api/kill", handle_kill)
    app.router.add_post("/api/block", handle_block)
    app.router.add_post("/api/unblock", handle_unblock)

    _runner = web.AppRunner(app)
    await _runner.setup()
    site = web.TCPSite(_runner, "127.0.0.1", port)
    await site.start()
    _tunnel_task = asyncio.create_task(_start_tunnel(port))
    _watchdog_task = asyncio.create_task(_tunnel_watchdog())


async def stop_webapp():
    if _watchdog_task:
        _watchdog_task.cancel()
    if _tunnel_task:
        _tunnel_task.cancel()
    if _tunnel_proc and _tunnel_proc.returncode is None:
        _tunnel_proc.terminate()
    if _runner:
        await _runner.cleanup()


@router.message(F.text == MINI_APP)
@router.message(F.text.lower() == "miniapp")
async def open_miniapp(message: Message):
    global TUNNEL_URL
    if TUNNEL_URL and not (CF_TUNNEL_TOKEN and MINI_APP_URL):
        if not await _tunnel_tekshir(TUNNEL_URL):
            TUNNEL_URL = None
            if _tunnel_proc and _tunnel_proc.returncode is None:
                try:
                    _tunnel_proc.terminate()
                except Exception:
                    pass
    if not TUNNEL_URL:
        await message.answer(
            "⏳ Mini App tunneli qayta ulanmoqda (5-10 soniyadan keyin qayta bosing)."
        )
        return
    await message.answer(
        "📱 Noutbukni jonli boshqarish uchun Mini App'ni oching:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🚀 Mini App'ni ochish", web_app=WebAppInfo(url=TUNNEL_URL))]
            ]
        ),
    )
