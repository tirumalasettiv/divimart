"""The words of every text message, in both languages, and the queue that sends each one once.

Telugu wording is a draft until a native speaker reviews it. Once MSG91 is used, each text must
match its DLT-approved template exactly.
"""

from datetime import date, datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core.jobs import defer
from divimart.core.money import format_rupees
from divimart.core.time import format_day
from divimart.core.types import Language
from divimart.integrations.sms import SmsSender
from divimart.modules.notifications.models import Notification, OtpHour

log = structlog.stdlib.get_logger()

_BUDGET_WEEK = timedelta(days=7)
_BUDGET_TIMES_USUAL = 3
# So few codes an hour are never an attack, however quiet the week was.
_BUDGET_FLOOR = 20

TEMPLATES: dict[str, dict[Language, str]] = {
    "otp": {
        "en": "{otp} is your DiviMart code. It expires in {minutes} minutes. Do not share it.",
        "te": "మీ DiviMart కోడ్ {otp}. {minutes} నిమిషాల్లో గడువు ముగుస్తుంది. ఎవరికీ చెప్పకండి.",
    },
    "order_confirmed": {
        "en": "DiviMart order {order_number} is confirmed. Delivery {delivery_date}. "
        "Paid online: {online_paise}. Due on delivery: {cod_paise}.",
        "te": "DiviMart ఆర్డర్ {order_number} నిర్ధారించబడింది. డెలివరీ {delivery_date}. "
        "ఆన్‌లైన్‌లో చెల్లించింది: {online_paise}. డెలివరీలో చెల్లించాలి: {cod_paise}.",
    },
    "payment_failed": {
        "en": "The payment for DiviMart order {order_number} did not go through. "
        "Please open the order and try again.",
        "te": "DiviMart ఆర్డర్ {order_number} చెల్లింపు పూర్తి కాలేదు. ఆర్డర్ తెరిచి మళ్లీ ప్రయత్నించండి.",
    },
    "payment_expired": {
        "en": "DiviMart order {order_number} was not paid in time, so it was not placed. "
        "Nothing is due. Please order again.",
        "te": "DiviMart ఆర్డర్ {order_number}కు సమయానికి చెల్లించలేదు, కాబట్టి నమోదు కాలేదు. "
        "ఏమీ చెల్లించనక్కర్లేదు. మళ్లీ ఆర్డర్ చేయండి.",
    },
    "order_cancelled": {
        "en": "DiviMart order {order_number} is cancelled. Refund: {refund_paise}.",
        "te": "DiviMart ఆర్డర్ {order_number} రద్దయింది. తిరిగి వచ్చేది: {refund_paise}.",
    },
    "refund_processed": {
        "en": "DiviMart has refunded {amount_paise} for order {order_number} "
        "to the account you paid from.",
        "te": "DiviMart ఆర్డర్ {order_number}కు {amount_paise} మీరు చెల్లించిన ఖాతాకు తిరిగి పంపింది.",
    },
    "payment_link": {
        "en": "Your DiviMart order {order_number} is ready. Please pay {online_paise} here to "
        "confirm it: {link}",
        "te": "మీ DiviMart ఆర్డర్ {order_number} సిద్ధంగా ఉంది. నిర్ధారించడానికి {online_paise} "
        "ఇక్కడ చెల్లించండి: {link}",
    },
    "complaint_answered": {
        "en": "We have answered what you reported about DiviMart order {order_number}. "
        "Open the order to read it.",
        "te": "DiviMart ఆర్డర్ {order_number} గురించి మీరు చెప్పిన దానికి సమాధానం ఇచ్చాము. చదవడానికి ఆర్డర్ తెరవండి.",
    },
    "short_item": {
        "en": "Some items in DiviMart order {order_number} were not available. "
        "Refund: {refund_paise}. Due on delivery now: {cod_paise}.",
        "te": "DiviMart ఆర్డర్ {order_number}లో కొన్ని వస్తువులు దొరకలేదు. "
        "తిరిగి వచ్చేది: {refund_paise}. డెలివరీలో చెల్లించాల్సింది: {cod_paise}.",
    },
    "item_replaced": {
        "en": "Some items in DiviMart order {order_number} were not available, so we are sending "
        "something similar. Refund: {refund_paise}. Due on delivery now: {cod_paise}.",
        "te": "DiviMart ఆర్డర్ {order_number}లో కొన్ని వస్తువులు దొరకలేదు, కాబట్టి అలాంటివే పంపుతున్నాము. "
        "తిరిగి వచ్చేది: {refund_paise}. డెలివరీలో చెల్లించాల్సింది: {cod_paise}.",
    },
    "weekly_order_soon": {
        "en": "Your weekly DiviMart order of about {total_paise} will be placed on "
        "{order_date}, for {delivery_date}. Change or skip it: {link}",
        "te": "{delivery_date} కోసం మీ వారపు DiviMart ఆర్డర్ (సుమారు {total_paise}) {order_date}న "
        "నమోదవుతుంది. "
        "మార్చడానికి లేదా ఆపడానికి: {link}",
    },
    "weekly_order_short": {
        "en": "Some items of your weekly order were not available and were left out of DiviMart "
        "order {order_number}. See it here: {link}",
        "te": "మీ వారపు ఆర్డర్‌లో కొన్ని వస్తువులు దొరకలేదు, అవి లేకుండా DiviMart ఆర్డర్ {order_number} "
        "నమోదైంది. ఇక్కడ చూడండి: {link}",
    },
    "weekly_order_failed": {
        "en": "We could not place your weekly DiviMart order. Please order in the app before "
        "orders close on {cutoff_date}: {link}",
        "te": "మీ వారపు DiviMart ఆర్డర్ నమోదు చేయలేకపోయాము. {cutoff_date}న ఆర్డర్లు ముగిసేలోపు "
        "యాప్‌లో ఆర్డర్ చేయండి: {link}",
    },
    "weekly_order_closed": {
        "en": "Orders for {delivery_date} closed early, so your weekly DiviMart order was not "
        "placed. It starts again with the next delivery.",
        "te": "{delivery_date} డెలివరీకి ఆర్డర్లు ముందుగానే ముగిశాయి, కాబట్టి మీ వారపు DiviMart ఆర్డర్ "
        "నమోదు కాలేదు. తర్వాతి డెలివరీ నుంచి మళ్లీ మొదలవుతుంది.",
    },
    "out_for_delivery": {
        "en": "DiviMart order {order_number} is on its way today. Rider: {rider_mobile}. "
        "Due on delivery: {cod_paise}.",
        "te": "DiviMart ఆర్డర్ {order_number} ఈ రోజు బయలుదేరింది. రైడర్: {rider_mobile}. "
        "డెలివరీలో చెల్లించాలి: {cod_paise}.",
    },
    "delivered": {
        "en": "DiviMart order {order_number} is delivered. Collected: {collected_paise}. "
        "Something wrong? Tell us within 24 hours.",
        "te": "DiviMart ఆర్డర్ {order_number} డెలివరీ అయింది. తీసుకున్నది: {collected_paise}. "
        "ఏదైనా సమస్య ఉంటే 24 గంటల్లో చెప్పండి.",
    },
    "delivery_failed": {
        "en": "We could not deliver DiviMart order {order_number} today. Refund: {refund_paise}.",
        "te": "DiviMart ఆర్డర్ {order_number} ఈ రోజు డెలివరీ చేయలేకపోయాము. తిరిగి వచ్చేది: {refund_paise}.",
    },
    "cutoff_reminder": {
        "en": "Your DiviMart cart is waiting. Orders for {delivery_date} close tomorrow at 5 PM.",
        "te": "మీ DiviMart కార్ట్ వేచి ఉంది. {delivery_date} డెలివరీకి ఆర్డర్లు రేపు సాయంత్రం 5కి ముగుస్తాయి.",
    },
}


def render(template: str, language: Language, **values: object) -> str:
    """Fields ending in `_paise` are written as rupees, and those ending in `_date` as a day."""
    words = {}
    for name, value in values.items():
        if name.endswith("_paise"):
            value = format_rupees(int(str(value)))
        elif name.endswith("_date"):
            value = format_day(date.fromisoformat(str(value)), language)
        words[name] = value
    return TEMPLATES[template][language].format(**words)


async def send_sms(
    sms: SmsSender, *, mobile: str, language: Language, template: str, **values: object
) -> None:
    """At once, for codes: a queued message would store its text."""
    await sms.send(mobile=mobile, text=render(template, language, **values))


async def queue(
    session: AsyncSession, *, user_id: UUID, template: str, event: object, **values: int | str
) -> None:
    """Sent after this transaction commits, once per `event` however often it is asked for.

    `values` are stored: never a phone number, an address or a code. When the message is sent,
    `rider_id` becomes the rider's number, and `order_id` or `path` a link into the app.
    """
    stored = await session.scalar(
        insert(Notification)
        .values(dedupe_key=f"{template}:{event}", user_id=user_id, template=template, values=values)
        .on_conflict_do_nothing()
        .returning(Notification.id)
    )
    if stored:
        await defer(session, "notifications.send", notification_id=str(stored))


async def count_otp(session: AsyncSession, now: datetime) -> None:
    await session.execute(
        insert(OtpHour)
        .values(hour_at=_hour(now), sent_count=1)
        .on_conflict_do_update(
            index_elements=[OtpHour.hour_at], set_={"sent_count": OtpHour.sent_count + 1}
        )
    )


async def check_otp_budget(session: AsyncSession, now: datetime) -> None:
    """Alarms when far more codes go out than usual: someone may be making us text numbers that
    earn them money. Only codes are counted, because anybody can ask for one, and the texts about
    orders come in a rush every week.
    """
    this_hour = _hour(now)
    last_hour = this_hour - timedelta(hours=1)
    await session.execute(delete(OtpHour).where(OtpHour.hour_at < last_hour - _BUDGET_WEEK))
    # The last hour too, or a rush after its final check would never be seen.
    for hour in (last_hour, this_hour):
        sent = await session.scalar(select(OtpHour.sent_count).where(OtpHour.hour_at == hour))
        week = await session.scalar(
            select(func.sum(OtpHour.sent_count)).where(
                OtpHour.hour_at < hour, OtpHour.hour_at >= hour - _BUDGET_WEEK
            )
        )
        limit = max(_BUDGET_FLOOR, _BUDGET_TIMES_USUAL * int(week or 0) / (7 * 24))
        if sent and sent > limit:
            log.error(
                "divimart.notifications.otp_budget_exceeded", sent_count=sent, limit=int(limit)
            )


def _hour(at: datetime) -> datetime:
    return at.replace(minute=0, second=0, microsecond=0)
