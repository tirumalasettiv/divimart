"""Signatures and photos: what is accepted, who sees them and when they go."""

from datetime import timedelta
from io import BytesIO
from typing import Any
from uuid import uuid4

import pytest
from PIL import Image

from divimart.core.db import SessionFactory
from divimart.core.time import utc_now
from divimart.modules.delivery import service as delivery
from divimart.modules.delivery.domain import distance_m
from tests.shop import Customer, PictureShelf, execute
from tests.van import Van, photo, signature


async def test_pictures_lose_their_hidden_data_and_every_look_is_recorded(
    customer: Customer, van: Van, shelf: PictureShelf, sessions: SessionFactory
) -> None:
    """TC-DLV-21, TC-DLV-26, TC-DLV-37"""
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    taken = await van.upload("delivery_photo", photo(1, gps=True))
    body = await van.outcome(
        photo_id=taken.json()["id"], cod_collected_paise=32000, cod_mode="cash"
    )
    assert (await van.record(order_id, body)).status_code == 200

    proof = (await van.admin.post(f"/admin/orders/{order_id}/view-proof")).json()
    refused = [
        await reader.post(f"/admin/orders/{order_id}/view-proof")
        for reader in (customer, van.rider)
    ]

    stored = shelf.files["private", f"{taken.json()['id']}.webp"]
    with Image.open(BytesIO(stored)) as picture:
        assert dict(picture.getexif()) == {}
    assert b"temple" not in stored
    assert proof["signer_name"] == "Lakshmi"
    assert proof["rider_name"] == "Ravi"
    assert proof["photo_url"].endswith("expires=300")
    assert [r.status_code for r in refused] == [403, 403]
    rows = await execute(
        sessions, "SELECT entity_id::text FROM audit_log WHERE action = 'proof.viewed'"
    )
    assert [row[0] for row in rows] == [order_id]


async def test_a_photo_cannot_prove_two_deliveries(customer: Customer, van: Van) -> None:
    """TC-DLV-32"""
    first = await customer.order(toor_dal_1kg=2)
    second = await customer.order(toor_dal_1kg=2)
    await van.leave()
    cash = {"cod_collected_paise": 32000, "cod_mode": "cash"}
    for order_id, expected in ((first, 200), (second, 422)):
        again = await van.upload("delivery_photo", photo(7))
        body = await van.outcome(photo_id=again.json()["id"], **cash)
        response = await van.record(order_id, body)
        assert response.status_code == expected
    assert response.json()["code"] == "photo_reused"


@pytest.mark.parametrize("raw", [signature(is_blank=True), b"not a picture"])
async def test_a_dot_is_not_a_signature(van: Van, raw: bytes) -> None:
    """TC-DLV-25"""
    assert (await van.upload("signature", raw)).status_code == 422


async def test_sending_a_picture_again_stores_it_once(van: Van, shelf: PictureShelf) -> None:
    asset_id = uuid4()
    sent = [await van.upload("delivery_photo", photo(shade), asset_id=asset_id) for shade in (1, 2)]

    assert [r.status_code for r in sent] == [200, 200]
    assert len(shelf.files) == 1
    theirs = await van.admin.http.put(
        f"/media/uploads/{asset_id}?kind=product", content=photo(), headers=van.admin.headers
    )
    assert theirs.status_code == 404


async def test_only_the_right_role_uploads_each_kind(customer: Customer, van: Van) -> None:
    for kind in ("signature", "delivery_photo", "product"):
        response = await customer.http.put(
            f"/media/uploads/{uuid4()}?kind={kind}", content=photo(), headers=customer.headers
        )
        assert response.status_code == 403


@pytest.mark.parametrize(
    ("village", "limit", "gps", "needs_review"),
    [
        ("16.02", 200, {"lat": "16.0217", "lng": "80.85", "accuracy_m": 5}, False),
        ("16.02", 200, {"lat": "16.0219", "lng": "80.85", "accuracy_m": 5}, True),
        ("16.02", 500, {"lat": "16.0219", "lng": "80.85", "accuracy_m": 5}, False),
        (None, 200, {"lat": "16.5", "lng": "80.85", "accuracy_m": 5}, False),
        ("16.02", 200, None, True),
    ],
    ids=["189 m", "211 m", "211 m with a wider limit", "village unknown", "no position"],
)
async def test_a_photo_taken_far_away_is_marked_for_review(
    customer: Customer,
    van: Van,
    sessions: SessionFactory,
    village: str | None,
    limit: int,
    gps: dict[str, Any] | None,
    needs_review: bool,
) -> None:
    """TC-DLV-33, TC-DLV-34"""
    await execute(sessions, "UPDATE app_setting SET location_mismatch_metres = :m", m=limit)
    if village:
        await execute(
            sessions, "UPDATE service_area SET geo_lat = :lat, geo_lng = 80.85", lat=float(village)
        )
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    body = await van.outcome(gps=gps, cod_collected_paise=32000, cod_mode="cash")
    assert (await van.record(order_id, body)).status_code == 200

    proof = (await van.admin.post(f"/admin/orders/{order_id}/view-proof")).json()

    assert proof["needs_review"] is needs_review


async def test_proof_is_deleted_when_its_time_is_up(
    customer: Customer, van: Van, shelf: PictureShelf, sessions: SessionFactory
) -> None:
    """TC-DLV-29"""
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    await van.record(order_id, await van.outcome(cod_collected_paise=32000, cod_mode="cash"))

    async def clean(days: int) -> int:
        async with sessions() as session:
            count = await delivery.delete_old_proofs(
                session, shelf, utc_now() + timedelta(days=days)
            )
            await session.commit()
            return count

    assert (await clean(359), len(shelf.files)) == (0, 2)
    assert (await clean(361), len(shelf.files)) == (1, 0)
    proof = (await van.admin.post(f"/admin/orders/{order_id}/view-proof")).json()
    assert (proof["status"], proof["signer_name"], proof["photo_url"]) == (
        "delivered",
        None,
        None,
    )


async def test_the_distance_between_two_points_is_measured_over_the_ground() -> None:
    avanigadda, repalle = (16.0215, 80.9180), (16.0184, 80.8296)
    assert distance_m(avanigadda, avanigadda) == 0
    assert 9_300 < distance_m(avanigadda, repalle) < 9_600


async def test_a_signature_cannot_prove_two_deliveries(customer: Customer, van: Van) -> None:
    first = await customer.order(toor_dal_1kg=2)
    second = await customer.order(toor_dal_1kg=2)
    await van.leave()
    cash = {"cod_collected_paise": 32000, "cod_mode": "cash"}
    one = await van.outcome(**cash)
    two = await van.outcome(**cash) | {"signature_id": one["signature_id"]}

    assert (await van.record(first, one)).status_code == 200
    assert (await van.record(second, two)).json()["code"] == "signature_reused"
