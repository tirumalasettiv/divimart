"""Helpers that act the way a customer's phone and the worker would."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import uuid4

from httpx2 import AsyncClient, Response
from sqlalchemy import text

from divimart.core.config import Settings
from divimart.core.db import SessionFactory
from divimart.core.db_types import Role
from divimart.core.jobs import job_app
from divimart.modules.auth import service as auth
from divimart.modules.notifications import tasks as notification_tasks
from divimart.modules.orders import tasks as order_tasks
from divimart.modules.payments import tasks as payment_tasks

TASKS = (notification_tasks, order_tasks, payment_tasks)
PASSWORD = "seven-Sundays"
MOBILE = "9876543210"


@dataclass
class Phone:
    """Receives every SMS the app sends."""

    messages: list[tuple[str, str]] = field(default_factory=list)

    async def send(self, *, mobile: str, text: str) -> None:
        self.messages.append((mobile, text))

    @property
    def last_code(self) -> str:
        found = re.search(r"\b\d{6}\b", self.messages[-1][1])
        assert found
        return found[0]


@dataclass
class PictureShelf:
    """Keeps uploaded pictures in memory."""

    files: dict[tuple[str, str], bytes] = field(default_factory=dict)

    async def put(self, area: str, key: str, body: bytes, content_type: str) -> None:
        self.files[area, key] = body

    async def delete(self, area: str, key: str) -> None:
        del self.files[area, key]

    def private_link(self, key: str, *, seconds: int) -> str:
        return f"https://pictures.test/{key}?expires={seconds}"


@dataclass
class Worker:
    sessions: SessionFactory
    settings: Settings

    @property
    def context(self) -> Any:
        values = {"sessions": self.sessions, "settings": self.settings}
        return type("Context", (), {"additional_context": values})()

    async def run_queued_jobs(self) -> list[str]:
        async with self.sessions() as session:
            jobs = (
                await session.execute(
                    text("DELETE FROM procrastinate_jobs RETURNING task_name, args")
                )
            ).all()
            await session.commit()
        for name, args in jobs:
            await job_app.tasks[name].func(self.context, **args)
        return [name for name, _ in jobs]

    async def run_until_idle(self) -> None:
        """Also runs the jobs that jobs queue."""
        while await self.run_queued_jobs():
            pass


@dataclass
class Customer:
    http: AsyncClient
    token: str
    address_id: str = ""

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    async def get(self, path: str) -> Response:
        return await self.http.get(path, headers=self.headers)

    async def post(self, path: str, body: object = None, *, key: object = None) -> Response:
        headers = self.headers | {"Idempotency-Key": str(key or uuid4())}
        return await self.http.post(path, json=body, headers=headers)

    async def patch(self, path: str, body: object) -> Response:
        return await self.http.patch(path, json=body, headers=self.headers)

    async def put(self, path: str, body: object) -> Response:
        return await self.http.put(path, json=body, headers=self.headers)

    async def user_id(self) -> str:
        return str((await self.get("/me")).json()["id"])

    async def order(self, *, pay_all_online: bool = False, **cart: int) -> str:
        """Places an order for `cart` and returns its id."""
        await self.fill_cart(**cart)
        response = await self.place_order(pay_all_online=pay_all_online)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    async def fill_cart(self, **quantities: int) -> Response:
        """`fill_cart(tomato_1kg=2)`: names are SKUs with "_" for "-"."""
        items = [
            {"variant_id": (await self.variant(sku.replace("_", "-"))), "qty": qty}
            for sku, qty in quantities.items()
        ]
        return await self.http.put("/cart", json={"items": items}, headers=self.headers)

    async def variant(self, sku: str) -> str:
        slug, _, pack = sku.rpartition("-")
        page = (await self.http.get("/catalog/products?limit=100")).json()
        [product] = [p for p in page["items"] if p["slug"] == slug]
        label = re.sub(r"(\d+)(\w+)", r"\1 \2", pack)
        [variant] = [v for v in product["variants"] if v["pack_label_en"].startswith(label)]
        return str(variant["id"])

    async def add_address(self, pincode: str = "522265") -> Response:
        [area] = (await self.http.get(f"/zones/check?pincode={pincode}")).json()["areas"]
        response = await self.post(
            "/me/addresses",
            {
                "service_area_id": area["id"],
                "recipient_name": "Lakshmi",
                "recipient_mobile": MOBILE,
                "line1": "1-2, Temple Street",
            },
        )
        self.address_id = response.json()["id"]
        return response

    async def place_order(self, *, pay_all_online: bool, key: object = None) -> Response:
        body = {"address_id": self.address_id, "pay_all_online": pay_all_online}
        return await self.post("/orders", body, key=key)

    async def start_payment(self, order_id: str) -> Response:
        return await self.post("/payments/razorpay/order", {"order_id": order_id})

    async def pay(self, order_id: str, outcome: str = "captured") -> Response:
        started = (await self.start_payment(order_id)).json()
        body = {"razorpay_order_id": started["razorpay_order_id"], "outcome": outcome}
        return await self.post("/dev/payments/simulate", body)


async def get_code(http: AsyncClient, purpose: str, mobile: str = MOBILE) -> Response:
    return await http.post("/auth/otp", json={"mobile": mobile, "purpose": purpose})


async def verify(http: AsyncClient, phone: Phone, purpose: str, mobile: str = MOBILE) -> str:
    challenge = (await get_code(http, purpose, mobile)).json()["challenge_id"]
    body = {"challenge_id": challenge, "otp": phone.last_code}
    return str((await http.post("/auth/otp/verify", json=body)).json()["verification_token"])


async def sign_up(http: AsyncClient, phone: Phone, mobile: str = MOBILE) -> Customer:
    response = await http.post(
        "/auth/signup",
        json={
            "verification_token": await verify(http, phone, "signup", mobile),
            "password": PASSWORD,
            "language": "en",
            "consent_version": "test",
        },
    )
    assert response.status_code == 201, response.text
    return Customer(http, response.json()["access_token"])


async def sign_up_as(
    role: Role, http: AsyncClient, phone: Phone, sessions: SessionFactory, mobile: str
) -> Customer:
    await sign_up(http, phone, mobile)
    async with sessions() as session:
        await auth.set_role(session, mobile=f"+91{mobile}", role=role)
        await session.commit()
    response = await http.post("/auth/login", json={"mobile": mobile, "password": PASSWORD})
    return Customer(http, response.json()["access_token"])


async def move_cutoff(sessions: SessionFactory, cutoff_at: datetime) -> None:
    async with sessions() as session:
        await session.execute(
            text("UPDATE delivery_slot SET cutoff_at = :at WHERE status = 'open'"),
            {"at": cutoff_at},
        )
        await session.commit()


async def execute(sessions: SessionFactory, statement: str, **values: object) -> Any:
    async with sessions() as session:
        result = await session.execute(text(statement), values)
        rows = result.all() if result.returns_rows else []  # type: ignore[attr-defined]
        await session.commit()
        return rows
