"""A throwaway Postgres per test run, and a fresh copy of the migrated database per test."""

import asyncio
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher
from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession
from testcontainers.community.postgres import PostgresContainer

from divimart.core.config import REPO_ROOT, Settings
from divimart.core.db import SessionFactory, create_engine, create_session_factory
from divimart.core.db_types import Role
from divimart.core.time import utc_now
from divimart.main import create_app
from divimart.modules.auth import service as auth
from divimart.modules.notifications import tasks as notification_tasks
from divimart.modules.slots import service as slots
from divimart.seed import add_sample_products
from tests.shop import Customer, Phone, PictureShelf, Worker, execute, sign_up, sign_up_as
from tests.van import Order, Van

ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"
INIT_SQL = REPO_ROOT / "infra" / "docker" / "postgres-init.sql"


class TestDatabase:
    __test__ = False

    def __init__(self, server: str, name: str) -> None:
        self._server = server
        self.name = name

    def url(self, role: str, *, driver: str = "postgresql+psycopg") -> str:
        return f"{driver}://{role}@{self._server}/{self.name}"


def alembic_config(database: TestDatabase) -> Config:
    config = Config(ALEMBIC_INI)
    config.attributes["url"] = database.url("divimart_owner")
    return config


@pytest.fixture(scope="session")
def migrated_database() -> Iterator[TestDatabase]:
    container = (
        PostgresContainer("postgres:18", username="postgres", password="", dbname="divimart")
        .with_env("POSTGRES_HOST_AUTH_METHOD", "trust")
        .with_command("postgres -c fsync=off -c full_page_writes=off")
        .with_tmpfs_mount("/var/lib/postgresql")
    )
    with container:
        server = f"{container.get_container_host_ip()}:{container.get_exposed_port(5432)}"
        database = TestDatabase(server, "divimart")
        with psycopg.connect(database.url("postgres", driver="postgresql"), autocommit=True) as db:
            db.execute(INIT_SQL.read_bytes())
        command.upgrade(alembic_config(database), "head")
        yield database


@pytest.fixture
def database(migrated_database: TestDatabase) -> Iterator[TestDatabase]:
    copy = TestDatabase(migrated_database._server, f"test_{uuid4().hex}")
    admin = TestDatabase(migrated_database._server, "postgres").url("postgres", driver="postgresql")
    with psycopg.connect(admin, autocommit=True) as db:
        db.execute(f"CREATE DATABASE {copy.name} TEMPLATE divimart OWNER divimart_owner".encode())
        yield copy
        db.execute(f"DROP DATABASE {copy.name} WITH (FORCE)".encode())


@pytest.fixture(autouse=True)
def quick_passwords(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Hashing is slow on purpose, and most tests only need somebody signed in. The tests of signing
    in itself keep the real thing.
    """
    if request.path.name == "test_auth.py":
        return
    light = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    monkeypatch.setattr(auth, "_hasher", light)
    monkeypatch.setattr(auth, "_UNKNOWN_USER_HASH", light.hash("nobody"))


@pytest.fixture
def settings(database: TestDatabase) -> Settings:
    return Settings(
        _env_file=None,
        app_env="dev",
        sms_sink="log",
        database_url=SecretStr(database.url("divimart_app")),
        database_migration_url=SecretStr(database.url("divimart_owner")),
    )


@pytest.fixture
async def sessions(settings: Settings) -> AsyncIterator[SessionFactory]:
    engine = create_engine(settings)
    yield create_session_factory(engine)
    await engine.dispose()


@pytest.fixture
async def session(sessions: SessionFactory) -> AsyncIterator[AsyncSession]:
    async with sessions() as session:
        yield session


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://test/api/v1") as client:
            yield client
    await asyncio.sleep(0)


@pytest.fixture
def phone(app: FastAPI) -> Phone:
    phone = Phone()
    app.state.sms = phone
    return phone


@pytest.fixture
def shelf(app: FastAPI) -> PictureShelf:
    shelf = PictureShelf()
    app.state.storage = shelf
    return shelf


@pytest.fixture
def worker(sessions: SessionFactory, settings: Settings) -> Worker:
    return Worker(sessions, settings)


@pytest.fixture
async def open_shop(sessions: SessionFactory) -> None:
    """Sample products on the shelves and a delivery open for orders."""
    async with sessions() as session:
        await add_sample_products(session)
        await slots.close_due_slot(session, utc_now())
        await session.commit()


@pytest.fixture
async def customer(client: AsyncClient, phone: Phone, open_shop: None) -> Customer:
    customer = await sign_up(client, phone)
    await customer.add_address()
    phone.messages.clear()
    return customer


@pytest.fixture
async def admin(client: AsyncClient, phone: Phone, sessions: SessionFactory) -> Customer:
    return await sign_up_as(Role.ADMIN, client, phone, sessions, "9876500000")


@pytest.fixture
async def van(
    client: AsyncClient,
    phone: Phone,
    sessions: SessionFactory,
    customer: Customer,
    admin: Customer,
    worker: Worker,
    shelf: PictureShelf,
    monkeypatch: pytest.MonkeyPatch,
) -> Van:
    monkeypatch.setattr(notification_tasks, "create_sms_sender", lambda _settings: phone)
    rider = await sign_up_as(Role.DELIVERY, client, phone, sessions, "9000000001")
    await execute(sessions, "UPDATE app_user SET staff_name = 'Ravi' WHERE role = 'delivery'")
    [found] = (await admin.get("/admin/riders")).json()
    assert (found["name"], found["mobile_masked"]) == ("Ravi", "******0001")
    phone.messages.clear()
    return Van(admin, rider, found["id"], worker, sessions)


@pytest.fixture
def paid_order(customer: Customer, worker: Worker) -> Order:
    async def place(*, pay_all_online: bool = False, **cart: int) -> str:
        order_id = await customer.order(pay_all_online=pay_all_online, **cart)
        await customer.pay(order_id)
        await worker.run_until_idle()
        return order_id

    return place
