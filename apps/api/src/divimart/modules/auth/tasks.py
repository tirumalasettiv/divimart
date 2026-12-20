from procrastinate import JobContext

from divimart.core.jobs import job_app, sessions_of
from divimart.modules.auth import service


@job_app.periodic(cron="27 * * * *")
@job_app.task(pass_context=True, queueing_lock="delete_old_sign_in_attempts")
async def delete_old_sign_in_attempts(context: JobContext, timestamp: int) -> None:
    async with sessions_of(context)() as session:
        await service.delete_old_attempts(session)
        await session.commit()
