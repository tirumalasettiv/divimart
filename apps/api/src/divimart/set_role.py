"""Gives an account a role: `python -m divimart.set_role 9876543210 admin`.

Only someone who can already reach the database can run this, which is how the first admin is made.
"""

import argparse
import asyncio

from pydantic import TypeAdapter, ValidationError

from divimart.core.config import get_settings
from divimart.core.db import create_engine, create_session_factory
from divimart.core.db_types import Role
from divimart.core.errors import NotFound
from divimart.core.types import MobileNumber
from divimart.modules.auth import service as auth


async def main(mobile: str, role: Role, staff_name: str | None) -> None:
    engine = create_engine(get_settings())
    try:
        async with create_session_factory(engine)() as session:
            await auth.set_role(session, mobile=mobile, role=role, staff_name=staff_name)
            await session.commit()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="divimart.set_role")
    parser.add_argument("mobile")
    parser.add_argument("role", type=Role, choices=list(Role))
    parser.add_argument("name", nargs="?", help="shown on manifests and to customers")
    arguments = parser.parse_args()
    try:
        number: str = TypeAdapter(MobileNumber).validate_python(arguments.mobile)
    except ValidationError:
        raise SystemExit("Give a 10-digit Indian mobile number.") from None
    try:
        asyncio.run(main(number, arguments.role, arguments.name))
    except NotFound:
        raise SystemExit("Nobody has signed up with that number yet.") from None
