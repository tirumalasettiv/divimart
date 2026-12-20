import structlog
from procrastinate import JobContext

from divimart.core.jobs import job_app, sessions_of, settings_of
from divimart.core.time import utc_now
from divimart.integrations.storage import create_storage
from divimart.modules.complaints import service as complaints
from divimart.modules.delivery import service

log = structlog.stdlib.get_logger()


@job_app.periodic(cron="40 20 * * *")
@job_app.task(pass_context=True, queueing_lock="delete_old_proofs")
async def delete_old_proofs(context: JobContext, timestamp: int) -> None:
    storage = create_storage(settings_of(context))
    proofs = photos = sheets = unused = 0
    async with sessions_of(context)() as session:
        in_dispute = await complaints.orders_in_dispute(session)
        while await service.delete_old_proofs(session, storage, utc_now(), in_dispute=in_dispute):
            await session.commit()
            proofs += 1
        while await complaints.delete_old_photo(session, storage, utc_now()):
            await session.commit()
            photos += 1
        while await service.delete_old_manifest_photo(
            session, storage, utc_now(), in_dispute=in_dispute
        ):
            await session.commit()
            sheets += 1
        for delete_unused in (service.delete_unused_picture, complaints.delete_unused_photo):
            while await delete_unused(session, storage, utc_now()):
                await session.commit()
                unused += 1
    if proofs or photos or sheets or unused:
        log.info(
            "divimart.delivery.pictures_deleted",
            proofs=proofs,
            complaint_photos=photos,
            manifest_photos=sheets,
            unused=unused,
        )
