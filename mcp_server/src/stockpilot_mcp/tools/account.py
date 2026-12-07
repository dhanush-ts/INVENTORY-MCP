"""Who am I, what may I do, which branch am I working on."""

from __future__ import annotations

from typing import Annotated, Any

from fastmcp.exceptions import ToolError
from pydantic import Field

from ..session import OWNER, SIGNED_IN, Api, Services, can, current_user
from ._common import IDEMPOTENT, READ, WRITE
from ._files import IMAGES, Base64Content, FileName, FilePath, read_upload

FEATURE_LABELS = {
    "qr_code": "scan & update stock labels", "raw_material": "raw materials", "stock": "stock levels",
    "branch": "branches", "shift": "shifts", "emp_requirement": "shift staffing",
    "branch_schedule": "branch roster (auto-scheduler)", "employee_schedule": "individual shifts",
    "available_employees": "available staff", "punch_in_out": "punch in/out", "employee": "staff",
    "availability": "availability", "cancel_request": "shift cancellations",
    "cancel_request_receive": "cancellation inbox", "schedule_request": "open shifts",
    "employee_pay": "pay rates", "machine": "machines", "machine_condition": "machine readings",
    "menu_item": "menu", "customer_order": "take orders", "prediction": "forecasts",
    "order_history": "order history", "employee_earning": "own earnings", "menu_item_excel": "menu import",
    "profile": "own profile",
}


def _branches(raw: dict) -> list[dict]:
    return [{"id": b["id"], "location": b["location"], "address": b.get("address"),
             "contact_number": b.get("contact_number"), "photo": b.get("photo")}
            for b in raw.get("branches") or []]


def register(mcp, svc: Services, api: Api) -> None:
    @mcp.tool(auth=SIGNED_IN, annotations=READ, tags={"account"})
    async def whoami() -> Any:
        """The signed-in StockPilot user: name, role (owner/manager/supervisor/cashier/cook),
        restaurant, the branch being worked on, and what this role is allowed to do.
        Call this first."""
        user = current_user()
        profile = await api.get("user/profile/")
        info: dict[str, Any] = {
            "name": user.name, "role": user.role,
            "profile": {k: profile.get(k) for k in ("first_name", "last_name", "email", "employee_type",
                                                    "employee_id", "profile_photo") if k in profile},
            "can": {FEATURE_LABELS.get(f, f): a for f, a in sorted(user.permissions.items())},
        }
        if user.can("branch", "read"):
            raw = await svc.backend.request("GET", "restaurant/branch/", await api._jwt())
            info["restaurant"] = (raw.get("restaurant") or {}).get("name")
            branches = _branches(raw)
            if user.is_owner:
                grant = await svc.store.get_grant(user.grant_id)
                active = next((b for b in branches if b["id"] == (grant.active_branch if grant else None)), None)
                info["active_branch"] = active and {"id": active["id"], "location": active["location"]}
                info["branches"] = [{"id": b["id"], "location": b["location"]} for b in branches]
            else:
                info["branch"] = branches[0]["location"] if branches else None
        return info

    @mcp.tool(auth=SIGNED_IN, annotations=READ, tags={"account"})
    async def my_permissions() -> Any:
        """The full permission matrix of the user's role, feature by feature
        (create/read/update/delete). Roles are configured by the business, so use this
        to explain why something is or isn't possible."""
        user = current_user()
        return {"role": user.role, "permissions": user.permissions}

    @mcp.tool(auth=can("profile", "update"), annotations=IDEMPOTENT, tags={"account"})
    async def update_my_profile(
        first_name: str | None = None, last_name: str | None = None, email: str | None = None,
    ) -> Any:
        """Change the user's own name or email. (Passwords are changed only in the web
        app, never through an AI.)"""
        changes = {k: v for k, v in {"first_name": first_name, "last_name": last_name, "email": email}.items() if v}
        if not changes:
            raise ToolError("Nothing to change.")
        return await api.patch("user/profile/", changes)

    @mcp.tool(auth=can("profile", "update"), annotations=IDEMPOTENT, tags={"account", "files"})
    async def upload_profile_photo(
        file_path: FilePath = None, content_base64: Base64Content = None, filename: FileName = None,
    ) -> Any:
        """Set the user's profile photo (JPEG/PNG/WebP, max 5 MB)."""
        up = read_upload(local=svc.local, allowed=IMAGES, file_path=file_path,
                         content_base64=content_base64, filename=filename)
        result = await api.patch("user/profile/", files=up.as_httpx("profile_photo"))
        return {"uploaded": up.summary(), "profile_photo": result.get("profile_photo")}

    @mcp.tool(auth=SIGNED_IN, annotations=WRITE, tags={"account"})
    async def sign_out() -> Any:
        """Revoke this AI app's access to the StockPilot account. The user will have to
        sign in again in the browser before any other tool works."""
        user = current_user()
        await svc.store.revoke_grant(user.grant_id)
        svc.permissions.forget(user.grant_id)
        return {"detail": "Signed out of StockPilot."}

    # ------------------------------------------------------------ branches
    @mcp.tool(auth=can("branch", "read"), annotations=READ, tags={"branches"})
    async def list_branches() -> Any:
        """The restaurant's branches (owners see all of them, staff see their own)."""
        raw = await svc.backend.request("GET", "restaurant/branch/", await api._jwt())
        return {"restaurant": (raw.get("restaurant") or {}).get("name"), "branches": _branches(raw)}

    @mcp.tool(auth=[can("branch", "read"), OWNER], annotations=IDEMPOTENT, tags={"branches"})
    async def use_branch(branch_id: Annotated[int, Field(description="id from list_branches")]) -> Any:
        """Owners: choose which branch the other tools work on (inventory, shifts,
        roster, machines, orders...). Stays selected for this session."""
        user = current_user()
        raw = await svc.backend.request("GET", "restaurant/branch/", await api._jwt())
        branch = next((b for b in _branches(raw) if b["id"] == branch_id), None)
        if branch is None:
            raise ToolError(f"Branch {branch_id} isn't one of your branches. Call list_branches.")
        await svc.store.set_active_branch(user.grant_id, branch_id)
        return {"active_branch": {"id": branch_id, "location": branch["location"]}}

    @mcp.tool(auth=can("branch", "create"), annotations=WRITE, tags={"branches", "files"})
    async def add_branch(
        location: Annotated[str, Field(description="Short name, e.g. the neighbourhood")],
        address: str | None = None,
        contact_number: str | None = None,
        photo_path: FilePath = None,
        photo_base64: Base64Content = None,
        photo_filename: FileName = None,
    ) -> Any:
        """Open a new branch (owners). Pay rates for every role are created at 0, so set
        them with set_pay_rate afterwards. Optional storefront photo."""
        data = {k: v for k, v in {"location": location, "address": address,
                                   "contact_number": contact_number}.items() if v}
        files = None
        if photo_path or photo_base64:
            files = read_upload(local=svc.local, allowed=IMAGES, file_path=photo_path,
                                content_base64=photo_base64, filename=photo_filename).as_httpx("photo")
        return await svc.backend.request("POST", "restaurant/branch/", await api._jwt(), data=data, files=files)
