"""Search, the product page, and the admin changing what is on the shelf."""

from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient

from divimart.core.db import SessionFactory
from divimart.modules.catalog.domain import COLUMNS, price_per_measure
from tests.shop import Customer, PictureShelf, execute
from tests.van import photo

HEADER = ",".join(COLUMNS)
DAL = "toor-dal-1kg,pulses,toor-dal,Toor Dal,కందిపప్పు,1 kg,1 కేజీ,kg,1,170,165.50,40"
JAGGERY = "jaggery-500g,pulses,jaggery,Jaggery,బెల్లం,500 g,500 గ్రా,g,500,60,55,12"


async def slugs(client: AsyncClient, q: str) -> list[str]:
    page = (await client.get("/catalog/products", params={"q": q})).json()
    return [product["slug"] for product in page["items"]]


async def find(admin: Customer, q: str) -> dict[str, Any]:
    [found] = (await admin.get(f"/admin/products?q={q}")).json()["items"]
    return dict(found)


@pytest.mark.usefixtures("open_shop")
@pytest.mark.parametrize(
    "q", ["toor dal", "kandi pappu", "కందిపప్పు", "KANDIPAPPU", "tor dal", "arhar"]
)
async def test_a_product_is_found_by_any_of_its_names(client: AsyncClient, q: str) -> None:
    """P1-CAT-02"""
    assert (await slugs(client, q))[0] == "toor-dal"


@pytest.mark.usefixtures("open_shop")
@pytest.mark.parametrize("q", ["%%", "__", "washing powder", "'; drop table product; --"])
async def test_a_search_for_something_else_finds_nothing(client: AsyncClient, q: str) -> None:
    """TC-SEC-05"""
    assert await slugs(client, q) == []


@pytest.mark.usefixtures("open_shop")
async def test_a_product_has_its_own_page(client: AsyncClient) -> None:
    product = (await client.get("/catalog/products/brinjal")).json()

    assert product["name_te"]
    assert [(v["price_per_measure_paise"], v["measure"]) for v in product["variants"]] == [
        (5000, "kg")
    ]
    assert (await client.get("/catalog/products/unknown")).status_code == 404


@pytest.mark.parametrize(
    ("paise", "unit", "qty", "expected"),
    [
        (34000, "kg", "5", (6800, "kg")),
        (1500, "g", "250", (6000, "kg")),
        (1000, "g", "300", (3333, "kg")),
        (9000, "ml", "500", (18000, "l")),
        (9000, "dozen", "1", (750, "piece")),
        (9000, "dozen", "2", (375, "piece")),
    ],
)
def test_prices_are_compared_per_kilo_litre_or_piece(
    paise: int, unit: str, qty: str, expected: tuple[int, str]
) -> None:
    from decimal import Decimal

    assert price_per_measure(paise, unit, Decimal(qty)) == expected


async def test_a_new_product_goes_on_sale_with_its_photo(
    customer: Customer, admin: Customer, shelf: PictureShelf
) -> None:
    """P1-CAT-03, P1-CAT-04"""
    [pulses] = [c for c in (await admin.get("/admin/categories")).json() if c["slug"] == "pulses"]
    image_id = str(uuid4())
    uploaded = await admin.http.put(
        f"/media/uploads/{image_id}?kind=product", content=photo(gps=True), headers=admin.headers
    )
    assert uploaded.status_code == 200
    body = {
        "category_id": pulses["id"],
        "slug": "jaggery",
        "name_en": "Jaggery",
        "name_te": "బెల్లం",
        "active": True,
        "image_id": image_id,
        "aliases": ["Bellam", "gur "],
    }

    product = (await admin.post("/admin/products", body)).json()
    again = await admin.post("/admin/products", body)
    pack = {
        "sku": "jaggery-500g",
        "pack_label_en": "500 g",
        "pack_label_te": "500 గ్రా",
        "unit": "g",
        "pack_qty": "500",
        "mrp_paise": 6000,
        "price_paise": 5500,
        "stock_qty": 10,
    }
    path = f"/admin/products/{product['id']}/variants"
    assert (await admin.post(path, pack | {"price_paise": 6001})).json()["code"] == (
        "price_above_mrp"
    )
    assert (await admin.post(path, pack)).status_code == 201

    assert again.json()["code"] == "name_taken"
    assert product["aliases"] == ["bellam", "gur"]
    assert await slugs(customer.http, "bellam") == ["jaggery"]
    seen = (await customer.get("/catalog/products/jaggery")).json()
    assert (seen["image_id"], seen["cod_eligible"]) == (image_id, True)
    assert sorted(shelf.files) == [
        ("public", f"products/{image_id}-{width}.webp") for width in (1080, 320, 640)
    ]


async def test_a_price_change_is_audited_with_what_it_was(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    """TC-AUD-02, TC-PAY-19"""
    order_id = await customer.order(toor_dal_1kg=2)
    [variant] = (await find(admin, "toor"))["variants"]
    path = f"/admin/variants/{variant['id']}"

    assert (await admin.patch(path, {"price_paise": 15000, "stock_qty": 50})).status_code == 204
    assert (await admin.patch(path, {"stock_qty": 1})).json()["code"] == "stock_below_reserved"
    assert (await admin.patch(path, {"price_paise": 16001})).json()["code"] == "price_above_mrp"

    rows = await execute(
        sessions, "SELECT before, after FROM audit_log WHERE action = 'product_variant.changed'"
    )
    assert [tuple(row) for row in rows] == [({"price_paise": 16000}, {"price_paise": 15000})]
    order = (await customer.get(f"/orders/{order_id}")).json()
    assert order["items"][0]["unit_price_paise"] == 16000


async def test_a_category_stops_cash_for_new_orders_only(
    customer: Customer, admin: Customer
) -> None:
    order_id = await customer.order(toor_dal_1kg=2)
    for category in (await admin.get("/admin/categories")).json():
        path = f"/admin/categories/{category['id']}"
        assert (await admin.patch(path, {"cod_eligible": False})).status_code == 204

    await customer.fill_cart(toor_dal_1kg=2)
    quote = (await customer.post("/checkout/quote")).json()

    assert [option["pay_all_online"] for option in quote["options"]] == [True]
    assert (await customer.get(f"/orders/{order_id}")).json()["cod_due_paise"] == 32000


async def test_a_product_taken_off_sale_leaves_the_shop_and_the_cart(
    customer: Customer, admin: Customer
) -> None:
    await customer.fill_cart(toor_dal_1kg=2, tomato_1kg=1)
    product = await find(admin, "toor")

    assert (
        await admin.patch(f"/admin/products/{product['id']}", {"active": False})
    ).status_code == 204

    assert await slugs(customer.http, "toor dal") == []
    assert [line["name_en"] for line in (await customer.get("/cart")).json()["lines"]] == ["Tomato"]


async def load(admin: Customer, *rows: str, dry: bool) -> dict[str, Any]:
    body = {"csv": "\n".join([HEADER, *rows]), "is_dry_run": dry}
    response = await admin.post("/admin/products/import", body)
    assert response.status_code == 200, response.text
    return dict(response.json())


async def test_a_price_list_is_tried_first_and_then_saved(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    """P1-CAT-04"""
    tried = await load(admin, DAL, JAGGERY, dry=True)
    assert await slugs(customer.http, "jaggery") == []
    saved = await load(admin, DAL, JAGGERY, dry=False)
    repeated = await load(admin, DAL, JAGGERY, dry=False)

    assert (tried["is_saved"], saved["is_saved"]) == (False, True)
    assert tried["changes"] == saved["changes"]
    [dal, jaggery] = saved["changes"]
    assert (dal["is_new"], dal["price_before_paise"], dal["price_after_paise"]) == (
        False,
        16000,
        16550,
    )
    assert (dal["stock_before_qty"], dal["stock_after_qty"]) == (50, 40)
    assert (jaggery["is_new"], jaggery["price_after_paise"]) == (True, 5500)
    assert (repeated["changes"], repeated["unchanged_count"]) == ([], 2)
    assert await slugs(customer.http, "jaggery") == ["jaggery"]
    actions = await execute(
        sessions, "SELECT action FROM audit_log WHERE entity LIKE 'product%' ORDER BY id"
    )
    assert [row[0] for row in actions] == [
        "product_variant.changed",
        "product.created",
        "product_variant.created",
    ]


async def test_a_price_list_with_mistakes_names_them_all_and_changes_nothing(
    customer: Customer, admin: Customer
) -> None:
    await customer.order(tomato_1kg=3, pay_all_online=True)
    result = await load(
        admin,
        DAL,
        "a-1,snacks,a,A,ఎ,1 kg,1,kg,1,10,10,1",
        "a-2,pulses,a,A,ఎ,1 kg,1,bag,zero,10,12,-1",
        "a-3,pulses,a,A,ఎ,1 kg,1,kg,1,10.005,10,1",
        "a-4,pulses,,A,ఎ,1 kg,1,kg,1,10,10,1",
        DAL,
        dry=False,
    )

    assert result["is_saved"] is False
    assert [(e["line"], e["problem"].split(":")[0]) for e in result["errors"]] == [
        (3, "category"),
        (4, "pack_qty"),
        (4, "price_rupees"),
        (4, "stock"),
        (4, "unit"),
        (5, "mrp_rupees"),
        (6, "product"),
        (7, "sku"),
    ]
    reserved = await load(
        admin, "tomato-1kg,vegetables,tomato,Tomato,టమాటా,1 kg,1 కేజీ,kg,1,30,30,2", dry=False
    )
    assert reserved["errors"] == [{"line": 2, "problem": "stock: 3 are already ordered"}]
    assert (await find(admin, "toor"))["variants"][0]["price_paise"] == 16000


async def test_a_file_without_the_right_columns_is_refused(admin: Customer) -> None:
    body = {"csv": "sku,price\na,1", "is_dry_run": True}
    result = (await admin.post("/admin/products/import", body)).json()
    assert result["errors"][0]["problem"].startswith("missing columns: category")
