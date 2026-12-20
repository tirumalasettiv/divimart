"""Sending a text message, whoever carries it."""

from typing import Protocol

from divimart.core.config import Settings
from divimart.integrations.sms_log import SmsLogSink


class SmsSender(Protocol):
    async def send(self, *, mobile: str, text: str) -> None: ...


def create_sms_sender(settings: Settings) -> SmsSender:
    if settings.sms_sink == "log":
        return SmsLogSink()
    raise NotImplementedError("SMS_SINK=msg91 comes with P0-AUTH-06; use SMS_SINK=log in dev")
