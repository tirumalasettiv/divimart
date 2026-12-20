"""What only a real Postgres can prove: migrations, the app role's limits, keys and jobs."""

import asyncio
import os
import sys
from uuid import uuid4

import psycopg
import pytest
from alembic import command
from alembic.util import CommandError
from httpx2 import AsyncClient
from pydantic import BaseModel
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import audit
from divimart.core.audit import AuditLog
from divimart.core.db import SessionFactory
from divimart.core.errors import IdempotencyKeyReused
from divimart.core.idempotency import StoredResponse, run_once
from divimart.core.jobs import defer, delete_expired_idempotency_keys
from tests.conftest import TestDatabase, alembic_config
from tests.shop import MOBILE, Customer


class Amount(BaseModel):
    amount_paise: int


def test_migrations_go_down_and_up_again_and_match_the_models(database: TestDatabase) -> None:
    config = alembic_config(database)

    command.downgrade(config, "base")
    command.upgrade(config, "head")

    try:
        command.check(config)
    except CommandError as exc:
        pytest.fail(f"the models and the migrations differ: {exc}")


async def test_the_api_is_ready_when_it_reaches_the_database(client: AsyncClient) -> None:
    assert (await client.get("/readyz")).status_code == 200


async def test_the_app_role_cannot_change_the_schema(session: AsyncSession) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text("CREATE TABLE sneaky (id int)"))


@pytest.mark.parametrize(
    "statement",
    [update(AuditLog).values(action="changed"), delete(AuditLog)],
    ids=["edit", "erase"],
)
async def test_audit_rows_are_permanent(session: AsyncSession, statement: object) -> None:
    audit.record(session, actor=None, action="slot.closed", entity="slot", entity_id=uuid4())
    await session.commit()

    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(statement)  # type: ignore[call-overload]


async def test_the_audit_log_hides_personal_data(session: AsyncSession) -> None:
    audit.record(
        session,
        actor=None,
        action="customer.updated",
        entity="customer",
        entity_id=uuid4(),
        after={"mobile": "9876543210", "address_line1": "1 Temple St", "language": "te"},
    )
    await session.commit()

    row = (await session.scalars(select(AuditLog))).one()
    assert row.after == {
        "mobile": "******3210",
        "address_line1": "[redacted]",
        "language": "te",
    }


class Till:
    """Stands in for a payment: counts how often the work really ran."""

    def __init__(self, sessions: SessionFactory) -> None:
        self._sessions = sessions
        self.charges = 0
        self.user_id = uuid4()

    async def charge(self, key: object, amount: int, *, fail: bool = False) -> Amount:
        async def work() -> Amount:
            await asyncio.sleep(0.05)
            if fail:
                raise RuntimeError("declined")
            self.charges += 1
            return Amount(amount_paise=amount)

        async with self._sessions() as session:
            result = await run_once(
                session,
                user_id=self.user_id,
                key=key,  # type: ignore[arg-type]
                operation="charge",
                request=Amount(amount_paise=amount),
                response_model=Amount,
                work=work,
            )
            await session.commit()
            return result


@pytest.fixture
def till(sessions: SessionFactory) -> Till:
    return Till(sessions)


async def test_a_repeated_write_returns_the_first_answer(till: Till) -> None:
    key = uuid4()

    first = await till.charge(key, 500)
    second = await till.charge(key, 500)

    assert first == second
    assert till.charges == 1


async def test_a_double_tap_runs_the_work_once(till: Till) -> None:
    key = uuid4()

    results = await asyncio.gather(*(till.charge(key, 500) for _ in range(4)))

    assert results == [Amount(amount_paise=500)] * 4
    assert till.charges == 1


async def test_a_key_cannot_be_reused_for_a_different_request(till: Till) -> None:
    key = uuid4()
    await till.charge(key, 500)

    with pytest.raises(IdempotencyKeyReused):
        await till.charge(key, 900)


async def test_a_failed_write_can_be_tried_again_with_the_same_key(till: Till) -> None:
    key = uuid4()
    with pytest.raises(RuntimeError, match="declined"):
        await till.charge(key, 500, fail=True)

    await till.charge(key, 500)

    assert till.charges == 1


async def test_two_customers_may_pick_the_same_key(till: Till) -> None:
    key = uuid4()
    await till.charge(key, 500)
    till.user_id = uuid4()

    await till.charge(key, 500)

    assert till.charges == 2


async def queued_jobs(sessions: SessionFactory) -> int:
    async with sessions() as session:
        return await session.scalar(text("SELECT count(*) FROM procrastinate_jobs")) or 0


async def test_a_job_is_queued_only_if_its_transaction_commits(sessions: SessionFactory) -> None:
    async with sessions() as session:
        await defer(session, "any.task", order_id="1")
        await session.rollback()
    assert await queued_jobs(sessions) == 0

    async with sessions() as session:
        await defer(session, "any.task", order_id="1")
        await session.commit()
    assert await queued_jobs(sessions) == 1


async def test_old_keys_are_cleared_out(till: Till, sessions: SessionFactory) -> None:
    old = uuid4()
    await till.charge(old, 500)
    await till.charge(uuid4(), 500)
    async with sessions() as session:
        await session.execute(
            update(StoredResponse).where(StoredResponse.key == old).values(expires_at=func.now())
        )
        await session.commit()

    context = type("Context", (), {"additional_context": {"sessions": sessions}})()
    await delete_expired_idempotency_keys(context, 0)

    async with sessions() as session:
        assert await session.scalar(select(func.count()).select_from(StoredResponse)) == 1


def test_the_database_test_role_is_not_a_superuser(database: TestDatabase) -> None:
    with psycopg.connect(database.url("divimart_app", driver="postgresql")) as db:
        row = db.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user").fetchone()
    assert row == (False,)


async def test_an_audited_change_names_its_request(
    admin: Customer, open_shop: None, sessions: SessionFactory
) -> None:
    """The same id is in the answer, the log line and the audit log."""
    slot = (await admin.get("/admin/slots/current/summary")).json()["slot_id"]

    closed = await admin.post(f"/admin/slots/{slot}/close", {"reason": "Test"})

    async with sessions() as session:
        query = select(AuditLog).where(AuditLog.action == "slot.closed")
        entry = (await session.scalars(query)).one()
    assert entry.request_id == closed.headers["x-request-id"]
    assert str(entry.ip) == "127.0.0.1"


async def test_migrations_go_down_with_a_cancelled_cash_order(
    customer: Customer, database: TestDatabase
) -> None:
    order_id = await customer.order(toor_dal_1kg=2)
    await customer.post(f"/orders/{order_id}/cancel")
    config = alembic_config(database)

    await asyncio.to_thread(command.downgrade, config, "0003_cod_flag_event")
    await asyncio.to_thread(command.upgrade, config, "head")

    order = (await customer.get(f"/orders/{order_id}")).json()
    assert (order["status"], order["cod_due_paise"]) == ("cancelled", 0)


async def run_script(database: TestDatabase, module: str, *arguments: str) -> tuple[int, str]:
    """In a process of its own, as `make` does, so it can only use what it imports itself."""
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        module,
        *arguments,
        env=os.environ
        | {"APP_ENV": "dev", "SMS_SINK": "log", "DATABASE_URL": database.url("divimart_app")},
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    output, _ = await process.communicate()
    return process.returncode or 0, output.decode()


async def test_the_sample_data_script_runs_by_itself_and_again(
    database: TestDatabase, client: AsyncClient
) -> None:
    for _ in range(2):
        code, output = await run_script(database, "divimart.seed")
        assert code == 0, output

    page = (await client.get("/catalog/products?limit=100")).json()
    assert len(page["items"]) == 10
    assert (await client.get("/slots/current")).status_code == 200


async def test_the_role_script_makes_a_rider_with_a_name(
    database: TestDatabase, customer: Customer, admin: Customer
) -> None:
    code, output = await run_script(database, "divimart.set_role", MOBILE, "delivery", "Ravi")
    assert code == 0, output

    assert [rider["name"] for rider in (await admin.get("/admin/riders")).json()] == ["Ravi"]
