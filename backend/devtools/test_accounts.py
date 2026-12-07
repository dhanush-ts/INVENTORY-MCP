"""Loads devtools/test_accounts.env (git-ignored). See test_accounts.example.env."""

from pathlib import Path

PATH = Path(__file__).with_name("test_accounts.env")
KEYS = ("TEST_PASSWORD", "TEST_OWNER", "TEST_MANAGER", "TEST_SUPERVISOR", "TEST_CASHIER", "TEST_COOK")


def load() -> dict:
    if not PATH.exists():
        raise SystemExit(f"Missing {PATH}. Copy test_accounts.example.env to test_accounts.env and fill it in.")
    pairs = (line.partition("=") for line in PATH.read_text(encoding="utf-8").splitlines())
    values = {k.strip(): v.strip() for k, sep, v in pairs if sep and not k.strip().startswith("#")}
    missing = [k for k in KEYS if not values.get(k)]
    if missing:
        raise SystemExit(f"{PATH.name} is missing: {', '.join(missing)}")
    return values
