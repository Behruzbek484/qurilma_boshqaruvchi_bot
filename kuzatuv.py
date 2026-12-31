import asyncio
import ctypes
import io
import os
from ctypes import wintypes

import psutil
import pyautogui
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)
from PIL import ImageGrab

import admin
from config import ADMIN_ID
from keyboards import BEKOR, EKRAN_XABAR, KUZATUV, bekor_kb, pc_menu

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID, lambda message: admin.OCHIQ)
router.callback_query.filter(F.from_user.id == ADMIN_ID, lambda call: admin.OCHIQ)

user32 = ctypes.windll.user32
TIZIM_JARAYONLARI = {
    "explorer.exe",
    "dwm.exe",
    "csrss.exe",
    "winlogon.exe",
    "svchost.exe",
    "lsass.exe",
    "services.exe",
    "smss.exe",
    "system",
    "applicationframehost.exe",
    "shellexperiencehost.exe",
    "searchhost.exe",
    "startmenuexperiencehost.exe",
    "textinputhost.exe",
}

kuzatuv_vazifalar: dict[str, asyncio.Task] = {}


class XabarHolati(StatesGroup):
    matn_kutish = State()


def _oyna_malumoti(hwnd: int) -> tuple[int, str, str] | None:
    if not hwnd or not user32.IsWindowVisible(hwnd):
        return None
    uzunlik = user32.GetWindowTextLengthW(hwnd)
    if uzunlik <= 0:
        return None
    buf = ctypes.create_unicode_buffer(uzunlik + 1)
    user32.GetWindowTextW(hwnd, buf, uzunlik + 1)
    sarlavha = buf.value.strip()
    if not sarlavha:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value or pid.value == os.getpid():
        return None
    try:
        nom = psutil.Process(pid.value).name()
    except psutil.Error:
        return None
    if nom.lower() in TIZIM_JARAYONLARI:
        return None
    return pid.value, nom, sarlavha


def faol_ilova() -> tuple[int, str, str] | None:
    return _oyna_malumoti(user32.GetForegroundWindow())


def ochiq_ilovalar() -> list[tuple[int, str, str]]:
    topilgan: dict[int, tuple[int, str, str]] = {}
    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _tekshir(hwnd, _lparam):
        malumot = _oyna_malumoti(hwnd)
        if malumot and malumot[0] not in topilgan:
            topilgan[malumot[0]] = malumot
        return True

    user32.EnumWindows(EnumWindowsProc(_tekshir), 0)
    return list(topilgan.values())


def ekran_bayt() -> bytes:
    bufer = io.BytesIO()
    ImageGrab.grab().convert("RGB").save(bufer, "JPEG", quality=65, optimize=True)
    return bufer.getvalue()


def _kuzatuv_klaviatura(faol: tuple[int, str, str] | None, live: bool = False) -> InlineKeyboardMarkup:
    qatorlar = []
    if faol:
        pid, nom, _ = faol
        qatorlar.append([
            InlineKeyboardButton(text=f"❌ Yopish: {nom}", callback_data=f"kz_kill_{pid}")
        ])
    qatorlar.append([
        InlineKeyboardButton(
            text="⏹ Live to'xtatish" if live else "🔴 Live ekran (5s)",
            callback_data="kz_live_stop" if live else "kz_live_start",
        ),
        InlineKeyboardButton(
            text="⏹ Kuzatuvni to'xtatish" if "watch" in kuzatuv_vazifalar else "👀 Ilova o'zgarsa xabar",
            callback_data="kz_watch_stop" if "watch" in kuzatuv_vazifalar else "kz_watch_start",
        ),
    ])
    qatorlar.append([
        InlineKeyboardButton(text="📋 Ochiq ilovalar", callback_data="kz_apps"),
        InlineKeyboardButton(text="🔄 Yangilash", callback_data="kz_refresh"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=qatorlar)


def _holat_matni(faol: tuple[int, str, str] | None, royxat: list[tuple[int, str, str]]) -> str:
    if faol:
        _, nom, sarlavha = faol
        qator = f"🟢 Hozir ochiq: {nom}\n🪟 Oyna: {sarlavha[:120]}"
    else:
        qator = "⚪️ Hozir faol ilova aniqlanmadi"

    boshqalar = [f"• {nom} — {sarlavha[:45]}" for _, nom, sarlavha in royxat[:8]]
    ilovalar_matn = "\n".join(boshqalar) if boshqalar else "Ochiq ilovalar yo'q."
    return f"{qator}\n\n📋 Ochiq ilovalar:\n{ilovalar_matn}"[:1000]


def _jarayon_yop(pid: int) -> str:
    if pid == os.getpid():
        return "⛔ Botning o'zini yopib bo'lmaydi."
    try:
        jarayon = psutil.Process(pid)
        nom = jarayon.name()
        if nom.lower() in TIZIM_JARAYONLARI:
            return f"⛔ Tizim jarayonini yopib bo'lmaydi: {nom}"
        jarayon.terminate()
        return f"✅ Yopildi: {nom}"
    except psutil.NoSuchProcess:
        return "ℹ️ Bu ilova allaqachon yopilgan."
    except psutil.Error:
        return "❌ Ilovani yopib bo'lmadi (ruxsat yetarli emas)."


@router.message(F.text == KUZATUV)
@router.message(F.text.lower() == "live")
async def jonli_nazorat(message: Message):
    faol = faol_ilova()
    royxat = ochiq_ilovalar()
    await message.answer_photo(
        photo=BufferedInputFile(ekran_bayt(), filename="live.jpg"),
        caption=_holat_matni(faol, royxat),
        reply_markup=_kuzatuv_klaviatura(faol, live="live" in kuzatuv_vazifalar),
    )


@router.callback_query(F.data == "kz_refresh")
async def yangilash(call: CallbackQuery):
    faol = faol_ilova()
    royxat = ochiq_ilovalar()
    try:
        await call.message.edit_media(
            media=InputMediaPhoto(
                media=BufferedInputFile(ekran_bayt(), filename="live.jpg"),
                caption=_holat_matni(faol, royxat),
            ),
            reply_markup=_kuzatuv_klaviatura(faol, live="live" in kuzatuv_vazifalar),
        )
    except Exception:
        pass
    await call.answer("🔄 Yangilandi")


@router.callback_query(F.data == "kz_apps")
async def ilovalar_menyu(call: CallbackQuery):
    royxat = ochiq_ilovalar()
    if not royxat:
        await call.answer("Ochiq ilova topilmadi", show_alert=True)
        return
    tugmalar = [
        [InlineKeyboardButton(text=f"❌ {nom} — {sarlavha[:28]}", callback_data=f"kz_kill_{pid}")]
        for pid, nom, sarlavha in royxat[:12]
    ]
    tugmalar.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="kz_refresh")])
    await call.message.answer(
        "📋 Yopish uchun ilovani bosing:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=tugmalar),
    )
    await call.answer()


@router.callback_query(F.data.startswith("kz_kill_"))
async def ilovani_yop(call: CallbackQuery):
    pid = int(call.data.removeprefix("kz_kill_"))
    natija = _jarayon_yop(pid)
    try:
        await call.answer(natija, show_alert=True)
    except Exception:
        pass
    await asyncio.sleep(0.5)
    faol = faol_ilova()
    royxat = ochiq_ilovalar()
    if call.message.photo:
        try:
            await call.message.edit_media(
                media=InputMediaPhoto(
                    media=BufferedInputFile(ekran_bayt(), filename="live.jpg"),
                    caption=_holat_matni(faol, royxat),
                ),
                reply_markup=_kuzatuv_klaviatura(faol, live="live" in kuzatuv_vazifalar),
            )
        except Exception:
            pass


async def _live_oqim(message: Message):
    try:
        for _ in range(120):
            if not admin.OCHIQ:
                break
            await asyncio.sleep(5)
            if not admin.OCHIQ:
                break
            faol = faol_ilova()
            royxat = ochiq_ilovalar()
            try:
                await message.edit_media(
                    media=InputMediaPhoto(
                        media=BufferedInputFile(ekran_bayt(), filename="live.jpg"),
                        caption=f"🔴 LIVE\n{_holat_matni(faol, royxat)}"[:1000],
                    ),
                    reply_markup=_kuzatuv_klaviatura(faol, live=True),
                )
            except Exception:
                pass
    finally:
        kuzatuv_vazifalar.pop("live", None)


@router.callback_query(F.data == "kz_live_start")
async def live_boshla(call: CallbackQuery):
    if "live" in kuzatuv_vazifalar:
        kuzatuv_vazifalar["live"].cancel()
    kuzatuv_vazifalar["live"] = asyncio.create_task(_live_oqim(call.message))
    await call.answer("🔴 Live kuzatuv yoqildi (har 5 soniyada)")
    faol = faol_ilova()
    try:
        await call.message.edit_reply_markup(reply_markup=_kuzatuv_klaviatura(faol, live=True))
    except Exception:
        pass


@router.callback_query(F.data == "kz_live_stop")
async def live_toxtat(call: CallbackQuery):
    vazifa = kuzatuv_vazifalar.pop("live", None)
    if vazifa:
        vazifa.cancel()
    await call.answer("⏹ Live kuzatuv to'xtatildi")
    faol = faol_ilova()
    try:
        await call.message.edit_reply_markup(reply_markup=_kuzatuv_klaviatura(faol, live=False))
    except Exception:
        pass


async def _ilova_kuzat(message: Message):
    oxirgi = None
    try:
        while admin.OCHIQ:
            faol = faol_ilova()
            if faol and (faol[0], faol[2]) != oxirgi:
                oxirgi = (faol[0], faol[2])
                pid, nom, sarlavha = faol
                await message.answer_photo(
                    photo=BufferedInputFile(ekran_bayt(), filename="watch.jpg"),
                    caption=f"👀 Yangi faol ilova:\n🟢 {nom}\n🪟 {sarlavha[:200]}",
                    reply_markup=InlineKeyboardMarkup(
                        inline_keyboard=[
                            [InlineKeyboardButton(text=f"❌ Yopish: {nom}", callback_data=f"kz_kill_{pid}")],
                            [InlineKeyboardButton(text="⏹ Kuzatuvni to'xtatish", callback_data="kz_watch_stop")],
                        ]
                    ),
                )
            await asyncio.sleep(3)
    finally:
        kuzatuv_vazifalar.pop("watch", None)


@router.callback_query(F.data == "kz_watch_start")
async def watch_boshla(call: CallbackQuery):
    if "watch" in kuzatuv_vazifalar:
        kuzatuv_vazifalar["watch"].cancel()
    kuzatuv_vazifalar["watch"] = asyncio.create_task(_ilova_kuzat(call.message))
    await call.answer("👀 Ilova almashsa xabar beraman")
    faol = faol_ilova()
    try:
        await call.message.edit_reply_markup(
            reply_markup=_kuzatuv_klaviatura(faol, live="live" in kuzatuv_vazifalar)
        )
    except Exception:
        pass


@router.callback_query(F.data == "kz_watch_stop")
async def watch_toxtat(call: CallbackQuery):
    vazifa = kuzatuv_vazifalar.pop("watch", None)
    if vazifa:
        vazifa.cancel()
    await call.answer("⏹ Kuzatuv to'xtatildi")
    faol = faol_ilova()
    if call.message.photo:
        try:
            await call.message.edit_reply_markup(
                reply_markup=_kuzatuv_klaviatura(faol, live="live" in kuzatuv_vazifalar)
            )
        except Exception:
            pass


@router.message(F.text == EKRAN_XABAR)
async def ekran_xabar_sorash(message: Message, state: FSMContext):
    await state.set_state(XabarHolati.matn_kutish)
    await message.answer("💬 Ekranga chiqariladigan xabar matnini yozing:", reply_markup=bekor_kb)


@router.message(XabarHolati.matn_kutish, F.text == BEKOR)
async def ekran_xabar_bekor(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Bekor qilindi.", reply_markup=pc_menu)


@router.message(XabarHolati.matn_kutish)
async def ekran_xabar_yubor(message: Message, state: FSMContext):
    matn = (message.text or "").strip()
    if not matn:
        await message.answer("⚠️ Iltimos, matn yozing:")
        return
    await state.clear()
    asyncio.create_task(asyncio.to_thread(pyautogui.alert, matn, "Noutbuk egasidan xabar"))
    await message.answer("✅ Xabar ekranga chiqarildi.", reply_markup=pc_menu)
