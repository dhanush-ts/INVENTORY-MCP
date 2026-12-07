"""Tenant isolation: one place that answers "which branches may this user touch?".

StockPilot is multi-tenant: a Restaurant (tenant) owns many Branches, and every
piece of operational data (stock, machines, shifts, schedules, orders, staff)
hangs off a Branch.

    Owner     -> every branch of *their* restaurant
    Employee  -> only the branch they work at

Every view resolves objects through these helpers, so an id that belongs to
another tenant behaves exactly like an id that does not exist (404). We answer
404 rather than 403 on purpose: a 403 would confirm the object exists.
"""

from __future__ import annotations

from django.db.models import QuerySet
from rest_framework import exceptions


def allowed_branch_ids(user) -> list[int]:
    from restaurant.models import Branch

    if getattr(user, "is_owner", False):
        if user.restaurant_id is None:
            return []
        return list(Branch.objects.filter(restaurant_id=user.restaurant_id).values_list("id", flat=True))
    return [user.branch_id]


def resolve_branch_id(request) -> int:
    """The branch a request operates on.

    Employees are pinned to their own branch (any ?branch= is ignored).
    Owners choose with ?branch=<id>, which must belong to their restaurant.
    """
    user = request.user
    if not getattr(user, "is_owner", False):
        return user.branch_id

    raw = request.query_params.get("branch")
    if not raw:
        raise exceptions.ValidationError("Branch details needed")
    try:
        branch_id = int(raw)
    except (TypeError, ValueError):
        raise exceptions.ValidationError("branch must be a number")
    if branch_id not in allowed_branch_ids(user):
        raise exceptions.NotFound("Branch not found")
    return branch_id


def scope(queryset: QuerySet, request, branch_path: str = "branch", *, current_branch: bool = False) -> QuerySet:
    """Restrict `queryset` to the caller's tenant.

    branch_path      ORM path from the model to its Branch, e.g. "machine__branch".
    current_branch   True  -> only the branch this request operates on
                     False -> any branch the caller may access
    """
    if current_branch:
        return queryset.filter(**{f"{branch_path}_id": resolve_branch_id(request)})
    return queryset.filter(**{f"{branch_path}_id__in": allowed_branch_ids(request.user)})


def get_scoped(queryset: QuerySet, request, branch_path: str = "branch", **lookup):
    """get_object_or_404, but objects of other tenants are also 'not found'."""
    obj = scope(queryset, request, branch_path).filter(**lookup).first()
    if obj is None:
        raise exceptions.NotFound(f"{queryset.model.__name__} not found")
    return obj
