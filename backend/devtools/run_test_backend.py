"""Run the real backend for automated tests, demos and screenshots.

    python devtools/run_test_backend.py [port]            (default 8765)
    DEMO_DATA=1 python devtools/run_test_backend.py 8776  (anonymised demo data)

What it does, and why it is safe:
* copies db.sqlite3 to a temp folder and serves THAT copy (your real data is never
  modified); uploads go to a temp media folder too
* no push notification can reach a real phone (no Firebase credentials are loaded)
* Gemini is replaced by a stub, so no paid API is called; creating devtools/.ai_down
  simulates an outage (tests check the API answers 503, not 400)
* fresh random SECRET_KEY / JWT secret on every run
* sets TEST_PASSWORD on the accounts from devtools/test_accounts.env (git-ignored)
* seeds a second, fully synthetic tenant ("Harbour Bistro") so tests can prove that
  one restaurant group can never see or touch another's data
"""

import json
import os
import secrets
import shutil
import sys
import tempfile
import types
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
DEVTOOLS = Path(__file__).resolve().parent
PORT = sys.argv[1] if len(sys.argv) > 1 else "8765"
DEMO = os.environ.get("DEMO_DATA") == "1"
sys.path.insert(0, str(DEVTOOLS))
from test_accounts import load as _load_accounts  # noqa: E402

ACC = _load_accounts()
TMP = Path(tempfile.mkdtemp(prefix="stockpilot-test-"))
DB_COPY = TMP / "db.sqlite3"
shutil.copy(BACKEND / "db.sqlite3", DB_COPY)
MEDIA = TMP / "media"
shutil.copytree(BACKEND / "media", MEDIA, ignore=shutil.ignore_patterns("qr_codes"))

if DEMO:
    from demo_data import anonymise

    MAPPING = anonymise(DB_COPY, MEDIA, [ACC[k] for k in ("TEST_OWNER", "TEST_MANAGER", "TEST_SUPERVISOR",
                                                          "TEST_CASHIER", "TEST_COOK")])
    ACC = {k: MAPPING.get(v, v) if k != "TEST_PASSWORD" else v for k, v in ACC.items()}

# ---- environment for settings.py (set before Django reads it)
os.environ.update({
    "SECRET_KEY": secrets.token_urlsafe(48),
    "JWT_ACCESS_SECRET": secrets.token_urlsafe(48),
    "DEBUG": "True",                       # serves /media/ for download tests
    "ALLOWED_HOSTS": "localhost,127.0.0.1",
    "CORS_ALLOWED_ORIGINS": ",".join(filter(None, [
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
        os.environ.get("EXTRA_CORS_ORIGINS", ""),   # e.g. a demo frontend on another port
    ])),
    "FCM_CREDENTIALS_FILE": str(TMP / "no-firebase.json"),
    "GEMINI_API_KEY": "stub",
    "LOGIN_RATE_LIMIT": os.environ.get("LOGIN_RATE_LIMIT", "10/minute"),
    # many suites log in from 127.0.0.1 within a minute; per-account limit stays strict
    "LOGIN_IP_RATE_LIMIT": os.environ.get("LOGIN_IP_RATE_LIMIT", "1000/minute"),
})

# ---- Gemini stub
AI_DOWN_FLAG = DEVTOOLS / ".ai_down"


class _GeminiModel:
    def __init__(self, *a, **k):
        pass

    def generate_content(self, prompt, *a, **k):
        if AI_DOWN_FLAG.exists():
            raise PermissionError("403 API key revoked (simulated outage)")
        return types.SimpleNamespace(text=(
            "Paneer and fresh cream are the items closest to running out in this branch. "
            "Two boxes of tomatoes expire this week, so use them first."))


google = sys.modules.get("google") or types.ModuleType("google")
genai = types.ModuleType("google.generativeai")
genai.configure = lambda **k: None
genai.GenerativeModel = _GeminiModel
google.generativeai = genai
sys.modules["google"] = google
sys.modules["google.generativeai"] = genai

# ---- Django, pointed at the copy
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)
settings_module = types.ModuleType("test_backend_settings")
exec(
    "from InventoryCore.settings import *\n"
    f"DATABASES['default']['NAME'] = r'{DB_COPY}'\n"
    f"MEDIA_ROOT = r'{MEDIA}'\n",
    settings_module.__dict__,
)
sys.modules["test_backend_settings"] = settings_module
os.environ["DJANGO_SETTINGS_MODULE"] = "test_backend_settings"

import django  # noqa: E402

django.setup()

from user_manager.models import BaseUser  # noqa: E402

for key in ("TEST_OWNER", "TEST_MANAGER", "TEST_SUPERVISOR", "TEST_CASHIER", "TEST_COOK"):
    user = BaseUser.objects.get(mobile_number=ACC[key])
    user.password = ACC["TEST_PASSWORD"]  # BaseUser.save() hashes it
    user.save()

from seed_tenant_b import seed  # noqa: E402

tenant_b = seed(ACC["TEST_PASSWORD"])

info = {
    "port": int(PORT),
    "db_path": str(DB_COPY),
    "demo": DEMO,
    "media_root": str(MEDIA),
    # random per run, test-only: lets the security tests forge expired/legacy tokens
    "jwt_secret": os.environ["JWT_ACCESS_SECRET"],
    "tenant_b": tenant_b,
}
(DEVTOOLS / ".test_backend.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
if DEMO:
    (DEVTOOLS / ".demo_accounts.json").write_text(json.dumps(
        {k.removeprefix("TEST_").lower(): v for k, v in ACC.items()}, indent=2), encoding="utf-8")

print(f"StockPilot test backend on http://127.0.0.1:{PORT}  (db copy: {DB_COPY}, demo={DEMO})", flush=True)

from django.core.management import call_command  # noqa: E402

call_command("runserver", f"127.0.0.1:{PORT}", use_reloader=False, use_threading=True)
