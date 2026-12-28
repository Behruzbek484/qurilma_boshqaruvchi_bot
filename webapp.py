import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import parse_qsl

import psutil
import pyautogui
import pyperclip
from aiohttp import web
from aiogram import F, Router
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

import admin
import himoya
import kuzatuv
from config import ADMIN_ID, BOT_TOKEN, CF_TUNNEL_TOKEN, MINI_APP_URL
from keyboards import MINI_APP

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)

STATIC_DIR = Path(__file__).resolve().parent / "static"
CLOUDFLARED = Path(__file__).resolve().parent / "cloudflared.exe"
TUNNEL_URL: str | None = None
_tunnel_proc: asyncio.subprocess.Process | None = None
_tunnel_task: asyncio.Task | None = None
_runner: web.AppRunner | None = None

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


async def handle_mouse(request: web.Request) -> web.Response:
    _auth_or_401(request)
    body = await request.json()
    action = body.get("action")

    if action == "move":
        dx = max(-200, min(200, int(body.get("dx", 0))))
        dy = max(-200, min(200, int(body.get("dy", 0))))
        await asyncio.to_thread(pyautogui.moveRel, dx, dy)
    elif action == "click_at":
        rx = float(body.get("rx", 0))
        ry = float(body.get("ry", 0))
        if 0.0 <= rx <= 1.0 and 0.0 <= ry <= 1.0:
            eni, boyi = pyautogui.size()
            x = max(0, min(eni - 1, int(rx * eni)))
            y = max(0, min(boyi - 1, int(ry * boyi)))
            await asyncio.to_thread(pyautogui.click, x, y)
    elif action == "click":
        await asyncio.to_thread(pyautogui.click)
    elif action == "double":
        await asyncio.to_thread(pyautogui.doubleClick)
    elif action == "right":
        await asyncio.to_thread(pyautogui.rightClick)
    elif action == "scroll":
        delta = max(-1000, min(1000, int(body.get("delta", 0))))
        await asyncio.to_thread(pyautogui.scroll, delta)
    else:
        raise web.HTTPBadRequest(text="Unknown action")

    return web.json_response({"ok": True})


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
        raise web.HTTPBadRequest(text="Empty text")
    skript = (
        "Add-Type -AssemblyName System.Speech; "
        "(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak($env:MATN)"
    )
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        ["powershell", "-NoProfile", "-Command", skript],
        env={**os.environ, "MATN": text[:300]},
        creationflags=flags,
    )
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


async def start_webapp(port: int = 8765):
    global _runner, _tunnel_task
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/screen", handle_screen)
    app.router.add_get("/api/camera", handle_camera)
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


async def stop_webapp():
    if _tunnel_task:
        _tunnel_task.cancel()
    if _tunnel_proc and _tunnel_proc.returncode is None:
        _tunnel_proc.terminate()
    if _runner:
        await _runner.cleanup()


@router.message(F.text == MINI_APP)
@router.message(F.text.lower() == "miniapp")
async def open_miniapp(message: Message):
    if not TUNNEL_URL:
        await message.answer(
            "⏳ Mini App tunneli hali tayyorlanmoqda (5-10 soniyadan keyin qayta bosing)."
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
