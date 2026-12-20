"""The shop after its cutoff, as its admin and one rider see it."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any
from uuid import uuid4

from httpx2 import Response
from PIL import Image, ImageDraw

from divimart.core.db import SessionFactory
from tests.shop import Customer, Worker

type Order = Callable[..., Awaitable[str]]

NOW = "2026-12-27T06:00:00Z"


def photo(shade: int = 0, *, gps: bool = False) -> bytes:
    image = Image.new("RGB", (900, 600), (shade, 120, 200))
    buffer = BytesIO()
    exif = Image.Exif()
    if gps:
        exif.get_ifd(0x8825)[2] = (16.0, 1.0, 12.0)
        exif[0x010E] = "near the temple"
    image.save(buffer, "JPEG", exif=exif)
    return buffer.getvalue()


def signature(*, is_blank: bool = False) -> bytes:
    image = Image.new("RGB", (400, 200), "white")
    if is_blank:
        ImageDraw.Draw(image).ellipse((10, 10, 14, 14), fill="black")
    else:
        ImageDraw.Draw(image).line([(20, 150), (120, 30), (220, 160), (380, 40)], "black", width=4)
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


@dataclass
class Van:
    """The shop after the cutoff, seen by its admin and one rider."""

    admin: Customer
    rider: Customer
    rider_id: str
    worker: Worker
    sessions: SessionFactory
    slot_id: str = ""
    shades: list[int] = field(default_factory=lambda: list(range(200)))

    async def close_orders(self) -> None:
        self.slot_id = (await self.admin.get("/admin/slots/current/summary")).json()["slot_id"]
        path = f"/admin/slots/{self.slot_id}/close"
        assert (await self.admin.post(path, {"reason": "Test"})).status_code == 204

    async def pack(self) -> None:
        assert (await self.admin.post(f"/admin/slots/{self.slot_id}/pack")).status_code == 200

    async def build(self) -> list[dict[str, Any]]:
        response = await self.admin.post(f"/admin/slots/{self.slot_id}/batches")
        assert response.status_code == 204, response.text
        return await self.batches()

    async def status(self) -> dict[str, Any]:
        response = await self.admin.get(f"/admin/slots/{self.slot_id}/fulfilment")
        return dict(response.json())

    async def batches(self) -> list[dict[str, Any]]:
        return list((await self.status())["batches"])

    async def leave(self) -> None:
        """Closes, packs and sends every round out with the same rider."""
        await self.close_orders()
        await self.pack()
        for batch in await self.build():
            path = f"/admin/batches/{batch['id']}"
            assert (await self.admin.patch(path, {"rider_id": self.rider_id})).status_code == 204
            assert (await self.admin.post(f"{path}/dispatch")).status_code == 204

    async def stop_of(self, order_id: str) -> dict[str, Any]:
        for batch in await self.batches():
            sheet = (await self.admin.post(f"/admin/batches/{batch['id']}/manifest")).json()
            for stop in sheet["stops"]:
                if stop["order_id"] == order_id:
                    return dict(stop)
        raise AssertionError("no stop for this order")

    async def upload(self, kind: str, raw: bytes, *, asset_id: object = None) -> Response:
        return await self.rider.http.put(
            f"/media/uploads/{asset_id or uuid4()}?kind={kind}",
            content=raw,
            headers=self.rider.headers,
        )

    async def outcome(self, **changes: Any) -> dict[str, Any]:
        """Signed, photographed, nothing to collect."""
        signed = await self.upload("signature", signature())
        taken = await self.upload("delivery_photo", photo(self.shades.pop()))
        return {
            "result": "delivered",
            "signer_name": "Lakshmi",
            "signature_id": signed.json()["id"],
            "photo_id": taken.json()["id"],
            "gps": {"lat": "16.02", "lng": "80.85", "accuracy_m": 12},
            "recorded_at": NOW,
        } | changes

    async def record(
        self, order_id: str, body: dict[str, Any], *, key: object = None, by: Customer | None = None
    ) -> Response:
        stop = await self.stop_of(order_id)
        return await (by or self.rider).post(f"/rider/stops/{stop['id']}/outcome", body, key=key)


async def detail(van: Van, order_id: str) -> dict[str, Any]:
    return dict((await van.admin.get(f"/admin/orders/{order_id}")).json())


async def item_id(van: Van, order_id: str, name: str) -> str:
    items = (await detail(van, order_id))["order"]["items"]
    [found] = [item["id"] for item in items if item["name_en"] == name]
    return str(found)
