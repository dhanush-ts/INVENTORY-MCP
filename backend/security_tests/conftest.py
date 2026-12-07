"""Fixtures for the security regression tests.

They run against the REAL API over HTTP, using a throwaway copy of the database:

    python devtools/run_test_backend.py            # terminal 1, leave running
    python -m pytest security_tests -q             # terminal 2

Tenant A = the restaurant in your local database (accounts from
devtools/test_accounts.env). Tenant B = the synthetic "Harbour Bistro" that the
harness seeds. Most tests sign in as tenant A and attack tenant B's ids.
"""

import json
import os
import sys
from pathlib import Path

import pytest
import requests

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR / "devtools"))
from test_accounts import load as _load_accounts  # noqa: E402

BASE = os.environ.get("SECURITY_TEST_URL", "http://127.0.0.1:8765") + "/api/"
ACC = _load_accounts()
PASSWORD = ACC["TEST_PASSWORD"]


def harness_info() -> dict:
    path = BACKEND_DIR / "devtools" / ".test_backend.json"
    if not path.exists():
        pytest.exit("Start the test backend first: python devtools/run_test_backend.py")
    return json.loads(path.read_text(encoding="utf-8"))


INFO = harness_info()
B = INFO["tenant_b"]


class Api:
    def __init__(self, token=None):
        self.token = token
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}

    def __getattr__(self, method):
        def call(path, **kw):
            headers = {**self.headers, **kw.pop("headers", {})}
            return requests.request(method.upper(), BASE + path, headers=headers, timeout=60, **kw)
        return call


def login_token(mobile, password=PASSWORD):
    r = requests.post(BASE + "auth/login/", json={"mobile_no": mobile, "password": password}, timeout=20)
    assert r.status_code == 200, f"login {mobile[-3:]} -> {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="session", autouse=True)
def backend_running():
    try:
        requests.post(BASE + "auth/login/", json={}, timeout=3)
    except requests.RequestException:
        pytest.exit(f"Backend not running at {BASE}. Start: python devtools/run_test_backend.py")


@pytest.fixture(scope="session")
def anon():
    return Api()


@pytest.fixture(scope="session")
def owner():
    return Api(login_token(ACC["TEST_OWNER"]))


@pytest.fixture(scope="session")
def manager():
    return Api(login_token(ACC["TEST_MANAGER"]))


@pytest.fixture(scope="session")
def supervisor():
    return Api(login_token(ACC["TEST_SUPERVISOR"]))


@pytest.fixture(scope="session")
def cashier():
    return Api(login_token(ACC["TEST_CASHIER"]))


@pytest.fixture(scope="session")
def cook():
    return Api(login_token(ACC["TEST_COOK"]))


@pytest.fixture(scope="session")
def b_owner():
    return Api(login_token(B["owner_mobile"]))


@pytest.fixture(scope="session")
def b_manager():
    return Api(login_token(B["manager_mobile"]))


@pytest.fixture(scope="session")
def a_branch(owner):
    """Tenant A's busiest branch (where the test employees work)."""
    return owner.get("restaurant/branch/").json()["branches"][0]["id"]
