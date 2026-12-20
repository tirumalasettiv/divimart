"""Signing up, logging in and staying signed in."""

import asyncio
from datetime import timedelta

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient

from divimart.core.db import SessionFactory
from divimart.core.time import utc_now
from divimart.modules.auth import service
from divimart.modules.auth.tasks import delete_old_sign_in_attempts
from tests.shop import MOBILE, PASSWORD, Phone, Worker, execute, get_code, sign_up, verify

REFRESH = "divimart_refresh"


async def log_in(client: AsyncClient, password: str = PASSWORD, mobile: str = MOBILE) -> int:
    response = await client.post("/auth/login", json={"mobile": mobile, "password": password})
    return response.status_code


async def test_a_new_customer_signs_up_and_is_logged_in(client: AsyncClient, phone: Phone) -> None:
    customer = await sign_up(client, phone)

    me = (await customer.get("/me")).json()

    assert (me["mobile"], me["language"]) == ("+919876543210", "en")


async def test_the_code_is_never_in_the_reply_or_stored(
    client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    response = await get_code(client, "signup")

    assert response.status_code == 202
    assert phone.last_code not in response.text
    [(row,)] = await execute(sessions, "SELECT otp_challenge::text FROM otp_challenge")
    assert phone.last_code not in row
    assert await execute(sessions, "SELECT 1 FROM procrastinate_jobs") == []


async def test_the_reply_does_not_reveal_who_has_an_account(
    client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    await sign_up(client, phone)
    await execute(sessions, "DELETE FROM otp_challenge")
    phone.messages.clear()

    known = await get_code(client, "signup")
    unknown = await get_code(client, "reset", "9123456789")

    assert known.status_code == unknown.status_code == 202
    assert known.json().keys() == unknown.json().keys()
    assert phone.messages == []


async def test_a_wrong_code_is_counted_and_the_sixth_try_is_refused(
    client: AsyncClient, phone: Phone
) -> None:
    challenge = (await get_code(client, "signup")).json()["challenge_id"]
    wrong = "000000" if phone.last_code != "000000" else "111111"

    tries = [
        (await client.post("/auth/otp/verify", json={"challenge_id": challenge, "otp": wrong}))
        for _ in range(5)
    ]
    right = await client.post(
        "/auth/otp/verify", json={"challenge_id": challenge, "otp": phone.last_code}
    )

    assert [t.json()["attempts_left"] for t in tries] == [4, 3, 2, 1, 0]
    assert (right.status_code, right.json()["code"]) == (400, "otp_expired")


async def test_an_old_code_is_refused(
    client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    challenge = (await get_code(client, "signup")).json()["challenge_id"]
    await execute(sessions, "UPDATE otp_challenge SET expires_at = now()")

    response = await client.post(
        "/auth/otp/verify", json={"challenge_id": challenge, "otp": phone.last_code}
    )

    assert response.json()["code"] == "otp_expired"


async def test_codes_cannot_be_requested_back_to_back(client: AsyncClient, phone: Phone) -> None:
    responses = await asyncio.gather(*(get_code(client, "signup") for _ in range(3)))

    assert sorted(r.status_code for r in responses) == [202, 429, 429]
    [refused, _] = [r for r in responses if r.status_code == 429]
    assert 0 < refused.json()["retry_after_seconds"] <= 45


async def test_a_number_gets_at_most_five_codes_an_hour(
    client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    statuses = []
    for _ in range(6):
        statuses.append((await get_code(client, "signup")).status_code)
        await execute(
            sessions, "UPDATE otp_challenge SET created_at = created_at - interval '1 minute'"
        )

    assert statuses == [202] * 5 + [429]


async def test_a_verified_number_is_good_for_one_signup(client: AsyncClient, phone: Phone) -> None:
    token = await verify(client, phone, "signup")
    body = {
        "verification_token": token,
        "password": PASSWORD,
        "language": "en",
        "consent_version": "test",
    }

    first = await client.post("/auth/signup", json=body)
    second = await client.post("/auth/signup", json=body)

    assert first.status_code == 201
    assert (second.status_code, second.json()["code"]) == (400, "verification_expired")


async def test_a_signup_check_cannot_reset_a_password(client: AsyncClient, phone: Phone) -> None:
    token = await verify(client, phone, "signup")

    response = await client.post(
        "/auth/password/reset", json={"verification_token": token, "new_password": PASSWORD}
    )

    assert response.json()["code"] == "verification_expired"


@pytest.mark.parametrize("password", ["password123", "Football1", "9876543210", "aaaaaaaa"])
async def test_an_obvious_password_is_refused(
    client: AsyncClient, phone: Phone, password: str
) -> None:
    response = await client.post(
        "/auth/signup",
        json={
            "verification_token": await verify(client, phone, "signup"),
            "password": password,
            "language": "en",
            "consent_version": "test",
        },
    )

    assert response.json()["code"] == "weak_password"


async def test_five_wrong_passwords_lock_the_number_and_are_audited(
    client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    await sign_up(client, phone)

    statuses = [await log_in(client, "wrong-password") for _ in range(5)]

    assert statuses == [401] * 5
    assert await log_in(client) == 429
    assert await execute(sessions, "SELECT action FROM audit_log") == [("user.login_locked",)]


async def test_an_unknown_number_gets_the_same_answer_as_a_wrong_password(
    client: AsyncClient,
) -> None:
    assert await log_in(client, mobile="9123456789") == 401


async def test_resetting_the_password_ends_every_session_and_unlocks(
    client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    await sign_up(client, phone)
    await execute(sessions, "DELETE FROM otp_challenge")
    for _ in range(5):
        await log_in(client, "wrong-password")

    reset = await client.post(
        "/auth/password/reset",
        json={
            "verification_token": await verify(client, phone, "reset"),
            "new_password": "eight-Mondays",
        },
    )

    assert reset.status_code == 204
    assert (await client.post("/auth/refresh")).status_code == 401
    assert await log_in(client) == 401
    assert await log_in(client, "eight-Mondays") == 200


async def test_the_refresh_cookie_is_out_of_reach_of_scripts_and_other_sites(
    client: AsyncClient, phone: Phone
) -> None:
    await sign_up(client, phone)

    response = await client.post("/auth/refresh")

    [cookie] = [c for c in response.headers.get_list("set-cookie") if c.startswith(REFRESH)]
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie
    assert "Path=/api/v1/auth" in cookie


async def test_a_copied_refresh_token_ends_the_whole_session(
    client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    await sign_up(client, phone)
    stolen = client.cookies[REFRESH]
    assert (await client.post("/auth/refresh")).status_code == 200
    current = client.cookies[REFRESH]
    await execute(
        sessions,
        "UPDATE refresh_token SET rotated_at = :at WHERE rotated_at IS NOT NULL",
        at=utc_now() - timedelta(seconds=11),
    )

    client.cookies.clear()
    reused = await client.post("/auth/refresh", headers={"Cookie": f"{REFRESH}={stolen}"})
    after = await client.post("/auth/refresh", headers={"Cookie": f"{REFRESH}={current}"})

    assert (reused.status_code, after.status_code) == (401, 401)


async def test_two_tabs_refreshing_at_once_both_stay_signed_in(
    client: AsyncClient, phone: Phone
) -> None:
    await sign_up(client, phone)
    cookie = {"Cookie": f"{REFRESH}={client.cookies[REFRESH]}"}
    client.cookies.clear()

    both = await asyncio.gather(*(client.post("/auth/refresh", headers=cookie) for _ in range(2)))

    assert [r.status_code for r in both] == [200, 200]


async def test_logging_out_ends_the_session(client: AsyncClient, phone: Phone) -> None:
    await sign_up(client, phone)
    cookie = {"Cookie": f"{REFRESH}={client.cookies[REFRESH]}"}

    assert (await client.post("/auth/logout")).status_code == 204

    client.cookies.clear()
    assert (await client.post("/auth/refresh", headers=cookie)).status_code == 401


async def test_the_callers_address_comes_from_the_nearest_trusted_proxy(
    app: FastAPI, client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    app.state.settings.trusted_proxy_hops = 2
    headers = {"X-Forwarded-For": "6.6.6.6, 203.0.113.9, 10.0.0.1"}

    await client.post("/auth/otp", json={"mobile": MOBILE, "purpose": "signup"}, headers=headers)

    [(ip,)] = await execute(sessions, "SELECT host(requester_ip) FROM otp_challenge")
    assert ip == "203.0.113.9"


async def test_phone_numbers_in_old_attempts_are_deleted_after_a_day(
    client: AsyncClient, phone: Phone, sessions: SessionFactory, worker: Worker
) -> None:
    await get_code(client, "signup")
    await log_in(client)
    for table in ("otp_challenge", "login_attempt"):
        await execute(sessions, f"UPDATE {table} SET created_at = now() - interval '25 hours'")  # noqa: S608
    await get_code(client, "signup", "9123456789")

    await delete_old_sign_in_attempts.func(worker.context, 0)

    assert await execute(sessions, "SELECT mobile_e164 FROM otp_challenge") == [("+919123456789",)]
    assert await execute(sessions, "SELECT 1 FROM login_attempt") == []


def test_passwords_are_hashed_with_the_full_cost() -> None:
    """Other tests use a lighter hash, so this one holds the real settings in place."""
    assert (service._hasher.time_cost, service._hasher.memory_cost) == (3, 64 * 1024)
    assert service._UNKNOWN_USER_HASH.startswith("$argon2id$v=19$m=65536,t=3,p=1$")
