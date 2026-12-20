"""The admin's customers page and the COD defaulter flag."""

import re
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient

import divimart
from divimart.core.db import SessionFactory
from tests.shop import MOBILE, Customer, Phone, execute, sign_up

CUSTOMERS = "/admin/customers"


async def flag(admin: Customer, user_id: str, *, flagged: bool, reason: str = "Refused") -> int:
    body = {"is_cod_defaulter": flagged, "reason": reason}
    return (await admin.patch(f"{CUSTOMERS}/{user_id}", body)).status_code


async def test_a_flagged_customer_must_pay_online_until_the_flag_is_cleared(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    """TC-COD-08 to 12, TC-AUD-06"""
    user_id = await customer.user_id()
    await customer.fill_cart(toor_dal_1kg=2)

    async def choices() -> list[bool]:
        quote = (await customer.post("/checkout/quote")).json()
        return [option["pay_all_online"] for option in quote["options"]]

    assert await choices() == [True, False]
    assert await flag(admin, user_id, flagged=True, reason="Refused twice") == 204
    assert await choices() == [True]
    assert await flag(admin, user_id, flagged=False, reason="Paid the dues") == 204
    assert await choices() == [True, False]

    detail = (await admin.get(f"{CUSTOMERS}/{user_id}")).json()
    assert detail["is_cod_defaulter"] is False
    assert [(e["is_flagged"], e["reason"]) for e in detail["flag_events"]] == [
        (False, "Paid the dues"),
        (True, "Refused twice"),
    ]
    rows = await execute(
        sessions,
        "SELECT action, actor_role, after->>'reason' FROM audit_log "
        "WHERE entity = 'customer' ORDER BY id",
    )
    assert [tuple(row) for row in rows] == [
        ("customer.cod_defaulter_flagged", "admin", "Refused twice"),
        ("customer.cod_defaulter_cleared", "admin", "Paid the dues"),
    ]


@pytest.mark.parametrize("reason", ["", "   "])
async def test_a_flag_needs_a_reason(customer: Customer, admin: Customer, reason: str) -> None:
    user_id = await customer.user_id()
    assert await flag(admin, user_id, flagged=True, reason=reason) == 422
    assert (await admin.get(f"{CUSTOMERS}/{user_id}")).json()["is_cod_defaulter"] is False


async def test_flagging_twice_is_refused(customer: Customer, admin: Customer) -> None:
    user_id = await customer.user_id()
    assert await flag(admin, user_id, flagged=True) == 204
    assert await flag(admin, user_id, flagged=True) == 409


async def test_the_flag_history_cannot_be_rewritten(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    await flag(admin, await customer.user_id(), flagged=True)
    for statement in ("DELETE FROM cod_flag_event", "UPDATE cod_flag_event SET reason = 'x'"):
        with pytest.raises(Exception, match="permission denied"):
            await execute(sessions, statement)


async def test_a_customer_is_found_by_last_digits_or_name(
    customer: Customer, admin: Customer, client: AsyncClient, phone: Phone
) -> None:
    """TC-ADM-09"""
    user_id = await customer.user_id()
    newcomer = await (await sign_up(client, phone, "9123456789")).user_id()

    async def found(query: str) -> list[str]:
        return [row["id"] for row in (await admin.get(f"{CUSTOMERS}?{query}")).json()["items"]]

    assert await found(f"mobile_last4={MOBILE[-4:]}") == [user_id]
    assert await found("name=laksh") == [user_id]
    assert await found("name=%25%25") == []
    assert await found("mobile_last4=6789") == [newcomer]
    assert {user_id, newcomer} <= set(await found(""))


async def test_a_customer_shows_addresses_and_orders_with_the_number_masked(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    """TC-ADM-09, TC-ADM-10"""
    user_id = await customer.user_id()
    order_id = await customer.order(toor_dal_1kg=2)

    response = await admin.get(f"{CUSTOMERS}/{user_id}")
    orders = (await admin.get(f"/admin/orders?customer_id={user_id}")).json()["items"]
    revealed = (await admin.post(f"{CUSTOMERS}/{user_id}/reveal-mobile")).json()

    assert MOBILE not in response.text
    assert response.json()["mobile_masked"] == f"******{MOBILE[-4:]}"
    assert [a["recipient_name"] for a in response.json()["addresses"]] == ["Lakshmi"]
    assert response.json()["cod_failures"] == []
    assert [row["id"] for row in orders] == [order_id]
    assert revealed == {"mobile": f"+91{MOBILE}"}
    rows = await execute(
        sessions, "SELECT entity_id::text FROM audit_log WHERE action = 'customer.mobile_revealed'"
    )
    assert [row[0] for row in rows] == [user_id]


def test_no_customer_facing_answer_mentions_the_flag(app: FastAPI) -> None:
    """TC-COD-12. Follows every schema a route outside /admin and /rider can return."""
    contract = app.openapi()
    schemas = contract["components"]["schemas"]

    def names(node: Any, seen: set[str]) -> set[str]:
        if isinstance(node, list):
            return set().union(*(names(item, seen) for item in node))
        if not isinstance(node, dict):
            return set()
        found = set(node.get("properties", {}))
        for key, value in node.items():
            if key == "$ref" and value not in seen:
                seen.add(value)
                found |= names(schemas[value.rsplit("/", 1)[1]], seen)
            elif key != "$ref":
                found |= names(value, seen)
        return found

    for path, operations in contract["paths"].items():
        if not path.startswith(("/api/v1/admin", "/api/v1/rider")):
            assert not {n for n in names(operations, set()) if "defaulter" in n}, path
    assert "is_cod_defaulter" in names(contract["paths"]["/api/v1/admin/customers"], set())


def test_only_the_admin_endpoint_can_set_the_flag() -> None:
    """P2-REC-02"""
    source = Path(divimart.__file__).parent
    writes = re.compile(r"cod_defaulter\s*=(?!=)|cod_defaulter[\"']?\s*:\s*(True|False)")
    found = [
        path.relative_to(source).as_posix()
        for path in source.rglob("*.py")
        for line in path.read_text().splitlines()
        if writes.search(line) and "is_cod_defaulter" not in line
    ]
    assert found == ["modules/customers/service.py"]

    callers = [
        path.relative_to(source).as_posix()
        for path in source.rglob("*.py")
        if ".set_cod_flag(" in path.read_text()
    ]
    assert callers == ["modules/admin/customers.py"]
