import os
from pathlib import Path


def _load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file(Path(__file__).resolve().parent / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
_admin_raw = os.getenv("ADMIN_ID", "").strip()
BOT_PIN = os.getenv("BOT_PIN", "").strip()

if not BOT_TOKEN or not _admin_raw.isdigit() or not BOT_PIN:
    raise RuntimeError(
        "BOT_TOKEN, ADMIN_ID va BOT_PIN ni .env faylida to'ldiring."
    )

ADMIN_ID = int(_admin_raw)
CF_TUNNEL_TOKEN = os.getenv("CF_TUNNEL_TOKEN", "").strip()
MINI_APP_URL = os.getenv("MINI_APP_URL", "").strip()
