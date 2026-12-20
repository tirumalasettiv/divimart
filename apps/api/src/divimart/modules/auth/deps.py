"""For routes where a customer writes something."""

from fastapi import Depends

from divimart.core.deps import ActorDep, SessionDep
from divimart.modules.auth import service


async def _active_account(session: SessionDep, actor: ActorDep) -> None:
    """An access token outlives a deleted account by some minutes. Refuses it, and keeps the account
    from being deleted until this request is done.
    """
    await service.hold_account(session, actor.user_id)


ACTIVE_ACCOUNT = Depends(_active_account)
