"""Security regression tests: one or more per finding in SECURITY.md.

Each test names the finding it guards (S1, S2, ...). They all run against the
real API, so they break if a fix is ever reverted.
"""

import io
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
import requests

from .conftest import ACC, B, BASE, INFO, PASSWORD, Api, login_token

def _png() -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "#2563eb").save(buf, "PNG")
    return buf.getvalue()


PNG_1PX = _png()


def sql(statement: str, params=()) -> list:
    """Run one statement on the test DB copy and close the connection right away
    (an open SQLite cursor keeps a lock that blocks the server's writes)."""
    con = sqlite3.connect(INFO["db_path"], timeout=10)
    try:
        rows = con.execute(statement, params).fetchall()
        con.commit()
        return rows
    finally:
        con.close()


def next_weekday(weekday: int, weeks_ahead: int = 3) -> date:
    """A date `weeks_ahead` weeks out that falls on `weekday` (1=Mon..7=Sun)."""
    d = date.today() + timedelta(weeks=weeks_ahead)
    return d + timedelta(days=(weekday - d.isoweekday()) % 7)


# ============================================================ S1 login & tokens
class TestLogin:
    def test_wrong_password_is_401_not_500(self, anon):
        r = anon.post("auth/login/", json={"mobile_no": ACC["TEST_COOK"], "password": "wrong"})
        assert r.status_code == 401

    def test_unknown_and_wrong_password_look_identical(self, anon):
        a = anon.post("auth/login/", json={"mobile_no": "5559999999", "password": "x"})
        b = anon.post("auth/login/", json={"mobile_no": ACC["TEST_COOK"], "password": "x"})
        assert a.status_code == b.status_code == 401
        assert a.json() == b.json()

    def test_missing_fields_400(self, anon):
        assert anon.post("auth/login/", json={}).status_code == 400

    def test_brute_force_is_throttled_per_account(self, anon):
        target = f"555{time.time_ns() % 10**7:07d}"   # fresh account key every run
        codes = [anon.post("auth/login/", json={"mobile_no": target, "password": f"guess{i}"}).status_code
                 for i in range(12)]
        assert codes[0] == 401 and 429 in codes


class TestTokens:
    secret = INFO["jwt_secret"]

    def _forge(self, **claims):
        return jwt.encode(claims, self.secret, algorithm="HS256")

    def test_alg_none_rejected(self, anon):
        token = jwt.encode({"id": 1, "user_type": 1, "exp": 9999999999, "iat": 1}, None, algorithm="none")
        assert Api(token).get("auth/permissions/").status_code == 401

    def test_wrong_signature_rejected(self):
        token = jwt.encode({"id": 1, "user_type": 1, "exp": 9999999999, "iat": 1}, "not-the-secret", algorithm="HS256")
        assert Api(token).get("auth/permissions/").status_code == 401

    def test_token_without_expiry_rejected(self, owner):
        payload = jwt.decode(owner.token, options={"verify_signature": False})
        payload.pop("exp")
        assert Api(self._forge(**payload)).get("auth/permissions/").status_code == 401

    def test_expired_token_rejected(self, owner):
        payload = jwt.decode(owner.token, options={"verify_signature": False})
        payload["exp"] = int(time.time()) - 10
        assert Api(self._forge(**payload)).get("auth/permissions/").status_code == 401

    def test_legacy_token_without_password_fingerprint_rejected(self, owner):
        payload = jwt.decode(owner.token, options={"verify_signature": False})
        payload.pop("pv")
        assert Api(self._forge(**payload)).get("auth/permissions/").status_code == 401

    def test_lifetime_is_bounded(self, owner):
        payload = jwt.decode(owner.token, options={"verify_signature": False})
        assert payload["exp"] - payload["iat"] <= 24 * 3600

    def test_password_change_revokes_old_tokens(self):
        old = login_token(B["cook_mobile"])
        r = Api(old).patch("auth/change-password/", json={"current_password": PASSWORD,
                                                          "new_password": "An0ther-Strong-Pass"})
        assert r.status_code == 200
        new = r.json()["token"]
        assert Api(old).get("user/profile/").status_code == 401
        assert Api(new).get("user/profile/").status_code == 200
        # put it back for the other tests
        Api(new).patch("auth/change-password/", json={"current_password": "An0ther-Strong-Pass",
                                                      "new_password": PASSWORD})

    def test_weak_new_password_rejected(self, cook):
        r = cook.patch("auth/change-password/", json={"current_password": PASSWORD, "new_password": "123"})
        assert r.status_code == 400


# ======================================================= S2 owner ?branch= breakout
class TestBranchParameter:
    def test_owner_cannot_select_another_tenants_branch(self, owner):
        for path in ("inventory/raw-material/", "inventory/stock-list/", "restaurant/machine/",
                     "restaurant/shift/", "user/employee/", "user/availability/", "order/menu-item/",
                     f"schedule/branch-schedule/{date.today()}/", "restaurant/emp-pay/"):
            r = owner.get(path, params={"branch": B["branch"]})
            assert r.status_code == 404, f"{path} -> {r.status_code}"

    def test_employee_branch_parameter_is_ignored(self, manager):
        r = manager.get("inventory/raw-material/", params={"branch": B["branch"]})
        assert r.status_code == 200
        assert B["raw_material"] not in {m["id"] for m in r.json()}

    def test_non_numeric_branch_is_400(self, owner):
        assert owner.get("inventory/raw-material/", params={"branch": "1 OR 1=1"}).status_code == 400


# ============================================ S3 objects of other tenants by id
class TestCrossTenantObjects:
    def test_qr_code(self, manager, b_manager):
        assert manager.get(f"inventory/qrcode/{B['qr_code']}/").status_code == 404
        assert manager.patch(f"inventory/qrcode/{B['qr_code']}/", json={"location": "x"}).status_code == 404
        assert manager.delete(f"inventory/qrcode/{B['qr_code']}/").status_code == 404
        assert b_manager.get(f"inventory/qrcode/{B['qr_code']}/").json()["raw_material"]["id"] == B["raw_material"]

    def test_raw_material_delete(self, manager, b_manager):
        assert manager.delete(f"inventory/raw-material/{B['raw_material']}/").status_code == 404
        assert B["raw_material"] in {m["id"] for m in b_manager.get("inventory/raw-material/").json()}

    def test_machine_and_readings(self, manager):
        assert manager.delete(f"restaurant/machine/{B['machine']}/").status_code == 404
        assert manager.get(f"restaurant/machine-condition/chart/{B['machine']}/").status_code == 404
        assert manager.patch(f"restaurant/machine-condition/{B['machine']}/",
                             json={"when": "evening", "value": 1}).status_code == 404

    def test_abnormal_readings_only_own_tenant(self, owner, b_owner):
        mine = owner.get("restaurant/machine-condition/overall/abnormal/").json()
        theirs = b_owner.get("restaurant/machine-condition/overall/abnormal/").json()
        assert B["machine"] not in {r["machine"]["id"] for r in mine}
        assert B["machine"] in {r["machine"]["id"] for r in theirs}

    def test_pay_rates_and_requirements(self, manager):
        assert manager.patch(f"restaurant/emp-pay/{B['pay']}/", json={"pay_per_hour": 1}).status_code == 404
        assert manager.patch(f"restaurant/emp-requirement/{B['requirement']}/", json={"count": 9}).status_code == 404
        assert manager.get(f"restaurant/emp-requirement/{B['shift']}/").json() == []

    def test_shift_update_and_delete(self, manager, b_manager):
        assert manager.patch(f"restaurant/shift/{B['shift']}/", json={"name": "pwned"}).status_code == 404
        assert manager.delete(f"restaurant/shift/{B['shift']}/").status_code == 404
        assert any(s["id"] == B["shift"] and s["name"] == "Harbour lunch"
                   for s in b_manager.get("restaurant/shift/").json())

    def test_menu_item_delete_and_foreign_ingredients(self, manager):
        assert manager.delete(f"order/menu-item/{B['menu_item']}/").status_code == 404
        r = manager.post("order/menu-item/", json={"name": "Stolen", "price": 1,
                                                   "ingredients": [{"raw_material": B["raw_material"], "usage": 1}]})
        assert r.status_code == 404

    def test_order_cannot_consume_another_tenants_stock(self, cashier):
        before = sql("SELECT available_percent FROM inventory_qrcode WHERE id=?", (B["qr_code"],))
        r = cashier.post("order/customer-order/", json=[{"id": B["menu_item"], "quantity": 1, "excluded_ingredients": []}])
        assert r.status_code == 404
        after = sql("SELECT available_percent FROM inventory_qrcode WHERE id=?", (B["qr_code"],))
        assert before == after

    def test_schedules(self, manager):
        assert manager.delete(f"schedule/employee-schedule/{B['schedule']}/").status_code == 404
        # assigning tenant B's cook to one of our shifts
        shifts = manager.get("restaurant/shift/").json()
        r = manager.post(f"schedule/employee-schedule/{date.today()}/", json={"shift": shifts[0]["id"],
                                                                             "employee": B["cook_id"]})
        assert r.status_code == 404
        r = manager.post(f"schedule/employee-schedule/{date.today()}/", json={"shift": B["shift"],
                                                                             "employee": B["cook_id"]})
        assert r.status_code == 404

    def test_available_employees_and_punches(self, manager):
        r = manager.get(f"schedule/available-employees/{date.today()}/",
                        params={"shift": B["shift"], "employee_type": "cook"})
        assert r.status_code == 404
        r = manager.patch(f"schedule/punch-in-out/{date.today()}/",
                          json={"mobile_number": B["cook_mobile"], "shift": B["shift"], "punch_in": "10:00"})
        assert r.status_code == 404

    def test_cancel_and_open_shift_requests(self, manager, cook):
        assert manager.patch(f"schedule/cancel-request/{B['cancel_request']}/", json={"is_approved": True}).status_code == 404
        assert cook.post("schedule/cancel-request/", json={"schedule": B["schedule"], "reason": "x"}).status_code == 404
        assert cook.patch(f"schedule/schedule-request/{B['schedule_request']}/").status_code == 404
        assert manager.post("schedule/schedule-request/", json={"shift": B["shift"], "date": str(date.today()),
                                                                "employee_type": "cook"}).status_code == 404


# ===================================================== S4 the automatic scheduler
class TestScheduler:
    def test_generated_roster_only_uses_own_branch_staff(self, owner, b_owner, a_branch):
        shifts = owner.get("restaurant/shift/", params={"branch": a_branch}).json()
        day = next_weekday({"Monday": 1, "Tuesday": 2, "Wednesday": 3, "Thursday": 4, "Friday": 5,
                            "Saturday": 6, "Sunday": 7}[shifts[0]["day"]])
        # tenant B's cook is available all day on that weekday too
        sql("INSERT OR IGNORE INTO user_manager_employeeavailability (employee_id, day, start_time, end_time) "
            "VALUES (?, ?, '00:00', '23:59')", (B["cook_id"], day.isoweekday()))
        owner.delete(f"schedule/branch-schedule/{day}/", params={"branch": a_branch})  # re-runnable
        # tenant B builds its roster first: that must NOT block tenant A for the same date
        b_owner.post(f"schedule/branch-schedule/{day}/", params={"branch": B["branch"]})
        r = owner.post(f"schedule/branch-schedule/{day}/", params={"branch": a_branch})
        assert r.status_code == 201, r.text
        picked = {e["id"] for s in r.json() for group in s["scheduled_employees"].values() for e in group}
        assert B["cook_id"] not in picked
        rows = sql("SELECT DISTINCT e.branch_id FROM schedule_schedule s JOIN user_manager_employee e "
                           "ON e.baseuser_ptr_id = s.employee_id JOIN restaurant_shift sh ON sh.id = s.shift_id "
                           "WHERE s.assigned_on = ? AND sh.branch_id = ?", (str(day), a_branch))
        assert rows in ([], [(a_branch,)])
        owner.delete(f"schedule/branch-schedule/{day}/", params={"branch": a_branch})


# ================================================ S5 privilege escalation via profile
class TestProfileMassAssignment:
    def test_employee_cannot_change_own_role_or_branch(self, cook):
        manager_role = sql("SELECT id FROM authentication_role WHERE employee_type = 1")[0][0]
        cook.patch("user/profile/", json={"role": manager_role, "branch": B["branch"], "first_name": "Cook"})
        assert cook.get("auth/permissions/").json()["shift"]["can_create"] is False
        row = sql("SELECT r.employee_type, e.branch_id FROM user_manager_employee e JOIN authentication_role r "
                           "ON r.id = e.role_id JOIN user_manager_baseuser u ON u.id = e.baseuser_ptr_id "
                           "WHERE u.mobile_number = ?", (ACC["TEST_COOK"],))[0]
        assert row[0] == 3 and row[1] != B["branch"]

    def test_owner_cannot_switch_restaurant(self, owner):
        before = owner.get("user/profile/").json()["restaurant"]
        owner.patch("user/profile/", json={"restaurant": B["restaurant"]})
        assert owner.get("user/profile/").json()["restaurant"] == before


# ====================================================== S6 role checks (dynamic RBAC)
class TestRoleChecks:
    def test_excel_import_requires_permission(self, cook):
        """Was open to every signed-in user (`permissions_classed` typo)."""
        r = cook.post("order/menu-item-excel/", files={"file": ("menu.xlsx", b"PK\x03\x04junk")})
        assert r.status_code == 403

    def test_role_without_permission_gets_403(self, cook):
        assert cook.get("order/menu-item/").status_code == 403
        assert cook.post("restaurant/machine/", json={}).status_code == 403

    def test_manager_cannot_hire_managers(self, manager):
        r = manager.post("user/employee/", json={"first_name": "X", "last_name": "Y", "mobile_number": "5551231234",
                                                 "employee_id": "X1", "employee_type": "manager"})
        assert r.status_code == 403

    def test_cannot_cancel_someone_elses_shift(self, cook, manager):
        other = sql(
            "SELECT s.id FROM schedule_schedule s JOIN user_manager_baseuser u ON u.id = s.employee_id "
            "JOIN restaurant_shift sh ON sh.id = s.shift_id WHERE u.mobile_number != ? AND sh.branch_id != ? LIMIT 1",
            (ACC["TEST_COOK"], B["branch"]))
        if other:
            assert cook.post("schedule/cancel-request/", json={"schedule": other[0][0], "reason": "x"}).status_code == 404

    def test_rbac_is_live(self, supervisor):
        """Removing a permission from a role in the database takes effect on the next request."""
        perm = sql("SELECT id FROM authentication_permission WHERE functionality = 3 AND type = 1")[0][0]
        role = sql("SELECT id FROM authentication_role WHERE employee_type = 2")[0][0]
        assert supervisor.get("inventory/raw-material/").status_code == 200
        sql("DELETE FROM authentication_role_permissions WHERE role_id = ? AND permission_id = ?", (role, perm))
        try:
            assert supervisor.get("inventory/raw-material/").status_code == 403
            assert supervisor.get("auth/permissions/").json()["raw_material"]["can_read"] is False
        finally:
            sql("INSERT INTO authentication_role_permissions (role_id, permission_id) VALUES (?, ?)", (role, perm))
        assert supervisor.get("inventory/raw-material/").status_code == 200


# ============================================================ S7 uploads
class TestUploads:
    def test_html_disguised_as_png_rejected(self, owner):
        r = owner.post("restaurant/branch/", data={"location": "XSS test"},
                       files={"photo": ("evil.png", b"<script>alert(1)</script>", "image/png")})
        assert r.status_code == 400

    def test_svg_rejected(self, owner):
        r = owner.post("restaurant/branch/", data={"location": "SVG test"},
                       files={"photo": ("logo.svg", b"<svg onload=alert(1)>", "image/svg+xml")})
        assert r.status_code == 400

    def test_oversized_image_rejected(self, owner):
        big = PNG_1PX + b"\0" * (6 * 1024 * 1024)
        r = owner.post("restaurant/branch/", data={"location": "Big"}, files={"photo": ("big.png", big, "image/png")})
        assert r.status_code in (400, 413)

    def test_valid_branch_photo_accepted(self, owner):
        r = owner.post("restaurant/branch/", data={"location": f"Test {time.time_ns()}"},
                       files={"photo": ("ok.png", PNG_1PX, "image/png")})
        assert r.status_code == 201

    def test_spreadsheet_must_be_a_spreadsheet(self, manager):
        assert manager.post("order/menu-item-excel/", files={"file": ("menu.txt", b"a,b")}).status_code == 400
        assert manager.post("order/menu-item-excel/", files={"file": ("menu.xlsx", b"not a zip")}).status_code == 400

    def test_profile_photo_must_be_an_image(self, cook):
        r = cook.patch("user/profile/", files={"profile_photo": ("me.png", b"<html>", "image/png")})
        assert r.status_code == 400


# ========================================== S8 optional AI fails honestly (503)
class TestOptionalAI:
    flag = (INFO and __import__("pathlib").Path(__file__).resolve().parents[1] / "devtools" / ".ai_down")

    def test_assistant_answers_when_available(self, manager):
        r = manager.get("restaurant/chat/", params={"query": "What is running low?"})
        assert r.status_code == 200 and r.json()["Response"]

    def test_outage_is_503_not_400(self, manager):
        self.flag.write_text("down")
        try:
            r = manager.get("restaurant/chat/", params={"query": "What is running low?"})
            assert r.status_code == 503
            assert "key" not in r.text.lower()   # no upstream error details leak
        finally:
            self.flag.unlink()

    def test_assistant_requires_stock_permission(self, anon):
        assert anon.get("restaurant/chat/", params={"query": "x"}).status_code == 401


# ============================================================ S9 injection
class TestInjection:
    def test_stage_names_never_become_sql(self, manager, a_branch):
        sql("INSERT OR IGNORE INTO inventory_stage (stage, branch_id) VALUES (?, ?)",
            ('x" FROM inventory_qrcode; --', a_branch))
        r = manager.get("inventory/stock-stats/")
        assert r.status_code == 200


# ============================================================ S10 transport
class TestCors:
    def test_unknown_origin_gets_no_cors_headers(self):
        r = requests.options(BASE + "auth/login/", headers={"Origin": "https://evil.example",
                                                             "Access-Control-Request-Method": "POST"})
        assert "access-control-allow-origin" not in {k.lower() for k in r.headers}

    def test_web_app_origin_allowed(self):
        r = requests.options(BASE + "auth/login/", headers={"Origin": "http://localhost:5173",
                                                             "Access-Control-Request-Method": "POST"})
        assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


# ============================================================ protocol correctness
class TestHttpProtocol:
    def test_204_responses_have_no_body(self, manager):
        """A body on a 204 is left on the kept-alive connection and corrupts the NEXT
        response for pooled clients (found by the MCP server's httpx pool)."""
        import socket
        from urllib.parse import urlparse

        url = urlparse(BASE)
        token = manager.headers["Authorization"]
        with socket.create_connection((url.hostname, url.port), timeout=20) as s:
            s.sendall((f"DELETE {url.path}schedule/branch-schedule/2031-01-06/ HTTP/1.1\r\n"
                       f"Host: {url.hostname}\r\nAuthorization: {token}\r\nConnection: close\r\n\r\n").encode())
            raw = b""
            while chunk := s.recv(65536):
                raw += chunk
        head, _, body = raw.partition(b"\r\n\r\n")
        assert head.startswith(b"HTTP/1.1 204"), head[:80]
        assert body == b"", f"204 carried a body: {body!r}"
