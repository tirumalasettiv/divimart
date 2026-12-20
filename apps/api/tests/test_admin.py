"""The admin console: who may use it and what its dashboard says."""

import re
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient

from divimart.core.db import SessionFactory
from divimart.core.db_types import Role
from divimart.core.errors import NotFound
from divimart.core.security import Actor
from divimart.core.time import utc_now
from divimart.modules.auth import service as auth
from divimart.modules.slots import service as slots
from tests.shop import MOBILE, Customer, Phone, Worker, execute, sign_up
from tests.test_access_rules import api_routes

SUMMARY = "/admin/slots/current/summary"


@pytest.mark.parametrize("role", [Role.CUSTOMER, Role.DELIVERY])
async def test_every_admin_route_refuses_other_roles(
    app: FastAPI, client: AsyncClient, role: Role
) -> None:
    """TC-ADM-02"""
    token = app.state.access_tokens.issue(Actor(uuid4(), role), session_id=uuid4())
    routes = [route for route in api_routes(app.routes) if route.path.startswith("/admin")]
    assert routes

    for route in routes:
        path = re.sub(r"{\w+}", str(uuid4()), route.path)
        for method in route.methods or ():
            response = await client.request(
                method, path, headers={"Authorization": f"Bearer {token}"}
            )
            assert (response.status_code, response.json()["code"]) == (
                403,
                "insufficient_role",
            ), f"{method} {path}"


async def test_the_dashboard_adds_up_the_open_delivery(
    customer: Customer, admin: Customer, worker: Worker
) -> None:
    """TC-ADM-01. An order still waiting for its payment is not counted yet."""
    await customer.fill_cart(toor_dal_1kg=2)
    await customer.place_order(pay_all_online=False)
    await customer.fill_cart(toor_dal_1kg=2, tomato_1kg=1)
    paid = (await customer.place_order(pay_all_online=False)).json()
    await customer.pay(paid["id"])
    await worker.run_queued_jobs()
    await customer.fill_cart(tomato_1kg=3)
    await customer.place_order(pay_all_online=True)

    summary = (await admin.get(SUMMARY)).json()

    slot = (await admin.get("/slots/current")).json()
    assert summary == {
        "cutoff_at": slot["cutoff_at"],
        "delivery_date": slot["delivery_date"],
        "order_count": 2,
        "paid_online_paise": 3000,
        "cod_due_paise": 64000,
        "failed_refund_order_ids": [],
        "slot_id": summary["slot_id"],
    }


async def test_the_dashboard_starts_from_zero_when_the_next_week_opens(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    await customer.fill_cart(toor_dal_1kg=2)
    await customer.place_order(pay_all_online=False)
    before = (await admin.get(SUMMARY)).json()
    async with sessions() as session:
        await slots.close_due_slot(session, utc_now() + timedelta(days=7))
        await session.commit()

    after = (await admin.get(SUMMARY)).json()

    assert before["order_count"] == 1
    assert after["cutoff_at"] > before["cutoff_at"]
    assert (after["order_count"], after["paid_online_paise"], after["cod_due_paise"]) == (0, 0, 0)


async def test_a_role_change_is_audited(
    client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    """TC-AUD-01, role change."""
    await sign_up(client, phone)
    async with sessions() as session:
        await auth.set_role(session, mobile=f"+91{MOBILE}", role=Role.ADMIN)
        await session.commit()

    rows = await execute(
        sessions, "SELECT before, after FROM audit_log WHERE action = 'user.role_changed'"
    )

    assert [tuple(row) for row in rows] == [({"role": "customer"}, {"role": "admin"})]


async def test_a_role_needs_an_account(sessions: SessionFactory) -> None:
    async with sessions() as session:
        with pytest.raises(NotFound):
            await auth.set_role(session, mobile=f"+91{MOBILE}", role=Role.ADMIN)


async def test_the_sign_in_cookie_names_the_role_so_the_web_can_pick_a_screen(
    client: AsyncClient, admin: Customer
) -> None:
    assert client.cookies["divimart_signed_in"] == "admin"
