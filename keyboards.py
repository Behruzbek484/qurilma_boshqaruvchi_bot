from aiogram.types import (
    InlineKeyboardButton as IB,
    InlineKeyboardMarkup as IM,
    KeyboardButton as KB,
    ReplyKeyboardMarkup as RM,
)

HOLAT = "📊 Tizim holati"
EKRAN = "📸 Skrinshot"
BRAUZER = "🌐 Brauzer"
QULFLASH = "🔒 Qulflash"
YORDAM = "ℹ️ Yordam"
BEKOR = "❌ Bekor qilish"
VSCODE = "💻 VS Code"
KAMERA = "📷 Kamera"
BATAREYA = "🔋 Batareya"
BUFER = "📋 Bufer"
MEDIA = "🎵 Media"
QUVVAT = "⚡ Quvvat"
SICHQONCHA = "🖱 Sichqoncha"
KLAVISH = "⌨️ Klavishlar"
DASTUR = "🚀 Dasturlar"
FAYLLAR = "📁 Fayllar"
KUZATUV = "👁 Jonli nazorat"
EKRAN_XABAR = "💬 Ekranga xabar"
MINI_APP = "📱 Mini App"
TELEFON = "📲 Telefon"

pc_menu = RM(
    keyboard=[
        [KB(text=HOLAT), KB(text=EKRAN)],
        [KB(text=KUZATUV), KB(text=MINI_APP)],
        [KB(text=TELEFON), KB(text=EKRAN_XABAR)],
        [KB(text=BRAUZER), KB(text=VSCODE)],
        [KB(text=KAMERA), KB(text=BATAREYA)],
        [KB(text=MEDIA), KB(text=BUFER)],
        [KB(text=SICHQONCHA), KB(text=KLAVISH)],
        [KB(text=DASTUR), KB(text=FAYLLAR)],
        [KB(text=QUVVAT), KB(text="➕ Yana")],
        [KB(text=QULFLASH), KB(text=YORDAM)],
    ],
    resize_keyboard=True,
)

bekor_kb = RM(
    keyboard=[[KB(text=BEKOR)]],
    resize_keyboard=True,
)

brauzer_pult = IM(
    inline_keyboard=[
        [
            IB(text="⬇️ Pastga", callback_data="br_down"),
            IB(text="⬆️ Tepaga", callback_data="br_up"),
        ],
        [
            IB(text="🔙 Orqaga", callback_data="br_back"),
            IB(text="❌ Tabni yopish", callback_data="br_close"),
        ],
    ]
)

media_pult = IM(
    inline_keyboard=[
        [
            IB(text="🔉 Pasaytirish", callback_data="md_volumedown"),
            IB(text="🔇 Ovozsiz", callback_data="md_volumemute"),
            IB(text="🔊 Ko'tarish", callback_data="md_volumeup"),
        ],
        [
            IB(text="⏮ Oldingi", callback_data="md_prevtrack"),
            IB(text="⏯ Play/Pauza", callback_data="md_playpause"),
            IB(text="⏭ Keyingi", callback_data="md_nexttrack"),
        ],
    ]
)

quvvat_pult = IM(
    inline_keyboard=[
        [IB(text="🔐 Windowsni qulflash", callback_data="pw_lock")],
        [IB(text="⏻ O'chirish (60 soniyada)", callback_data="pw_off")],
        [IB(text="🔁 Qayta yoqish (60 soniyada)", callback_data="pw_restart")],
        [IB(text="✋ Bekor qilish", callback_data="pw_cancel")],
    ]
)

sichqoncha_pult = IM(
    inline_keyboard=[
        [IB(text="⬆️", callback_data="ms_up")],
        [
            IB(text="⬅️", callback_data="ms_left"),
            IB(text="🖱 Bosish", callback_data="ms_click"),
            IB(text="➡️", callback_data="ms_right"),
        ],
        [IB(text="⬇️", callback_data="ms_down")],
        [
            IB(text="2️⃣ Ikki marta", callback_data="ms_double"),
            IB(text="📋 O'ng tugma", callback_data="ms_context"),
        ],
    ]
)

klavish_pult = IM(
    inline_keyboard=[
        [
            IB(text="Enter", callback_data="kl_enter"),
            IB(text="Esc", callback_data="kl_esc"),
            IB(text="Probel", callback_data="kl_space"),
        ],
        [
            IB(text="Alt+Tab", callback_data="kl_alt+tab"),
            IB(text="Ish stoli", callback_data="kl_win+d"),
            IB(text="Fullscreen", callback_data="kl_f11"),
        ],
    ]
)

dastur_pult = IM(
    inline_keyboard=[
        [
            IB(text="📝 Bloknot", callback_data="ap_notepad"),
            IB(text="🧮 Kalkulyator", callback_data="ap_calc"),
        ],
        [
            IB(text="📂 Explorer", callback_data="ap_explorer"),
            IB(text="📊 Task Manager", callback_data="ap_taskmgr"),
        ],
    ]
)
