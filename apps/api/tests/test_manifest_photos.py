"""P1-DEL-03. The signed paper sheet is kept as a photo, as private as any other proof."""

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from divimart.core.db import SessionFactory
from divimart.core.time import utc_now
from divimart.modules.delivery import service as delivery
from tests.shop import Customer, PictureShelf, execute
from tests.van import Van, photo


async def upload(van: Van) -> str:
    response = await van.admin.http.put(
        f"/media/uploads/{uuid4()}?kind=manifest_photo",
        content=photo(gps=True),
        headers=van.admin.headers,
    )
    assert response.status_code == 200, response.text
    return str(response.json()["id"])


async def add(van: Van, batch_id: str, photo_id: str) -> Any:
    return await van.admin.post(
        f"/admin/batches/{batch_id}/manifest-photos", {"photo_id": photo_id}
    )


async def test_the_signed_sheet_is_kept_and_every_look_is_recorded(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    await customer.order(toor_dal_1kg=2)
    await van.leave()
    [batch] = await van.batches()
    picture = await upload(van)

    sent = [(await add(van, batch["id"], picture)).status_code for _ in range(2)]
    links = (await van.admin.post(f"/admin/batches/{batch['id']}/view-manifest-photos")).json()

    assert sent == [204, 204]
    assert [batch["manifest_photo_count"] for batch in await van.batches()] == [1]
    assert [link["url"] for link in links] == [f"https://pictures.test/{picture}.webp?expires=300"]
    looks = "SELECT count(*) FROM audit_log WHERE action = 'batch.manifest_photos_viewed'"
    assert [tuple(row) for row in await execute(sessions, looks)] == [(1,)]


async def test_a_round_that_has_not_left_has_no_signed_sheet(customer: Customer, van: Van) -> None:
    await customer.order(toor_dal_1kg=2)
    await van.close_orders()
    await van.pack()
    [batch] = await van.build()

    assert (await add(van, batch["id"], await upload(van))).status_code == 409


async def test_riders_cannot_upload_or_see_the_sheet(customer: Customer, van: Van) -> None:
    await customer.order(toor_dal_1kg=2)
    await van.leave()
    [batch] = await van.batches()

    sent = await van.upload("manifest_photo", photo())
    seen = await van.rider.post(f"/admin/batches/{batch['id']}/view-manifest-photos")

    assert (sent.status_code, seen.status_code) == (403, 403)


async def test_the_sheet_is_deleted_in_time_unless_a_complaint_is_open(
    customer: Customer, van: Van, shelf: PictureShelf, sessions: SessionFactory
) -> None:
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    [batch] = await van.batches()
    await add(van, batch["id"], await upload(van))

    async def clean(days: int, *disputed: UUID) -> bool:
        async with sessions() as session:
            found = await delivery.delete_old_manifest_photo(
                session, shelf, utc_now() + timedelta(days=days), in_dispute=disputed
            )
            await session.commit()
            return found

    assert await clean(359) is False
    assert await clean(361, UUID(order_id)) is False
    assert len(shelf.files) == 1
    assert await clean(361) is True
    assert shelf.files == {}
    assert [batch["manifest_photo_count"] for batch in await van.batches()] == [0]


async def test_a_picture_nothing_uses_is_deleted_after_a_week(
    customer: Customer, van: Van, shelf: PictureShelf, sessions: SessionFactory
) -> None:
    """The phone lost its connection between sending the picture and saying what it is for."""
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    [batch] = await van.batches()
    kept = await upload(van)
    await add(van, batch["id"], kept)
    body = await van.outcome(cod_collected_paise=32000, cod_mode="cash")
    assert (await van.record(order_id, body)).status_code == 200
    unused = await upload(van)
    assert len(shelf.files) == 4

    async def clean(days: int) -> int:
        count = 0
        async with sessions() as session:
            while await delivery.delete_unused_picture(
                session, shelf, utc_now() + timedelta(days=days)
            ):
                count += 1
            await session.commit()
        return count

    assert (await clean(6), await clean(8)) == (0, 1)
    assert len(shelf.files) == 3
    assert ("private", f"{unused}.webp") not in shelf.files
