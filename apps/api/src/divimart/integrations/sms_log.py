"""Dev stand-in for MSG91: messages go to a local file and are never sent.

The text is kept whole, because it is the only way to read a signup code on a laptop. That is why
this is its own file and not the application log, and why Settings refuses it outside dev.
"""

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

from divimart.core.config import REPO_ROOT
from divimart.core.logging import mask_mobile

SMS_LOG_FILE = REPO_ROOT / "temp" / "sms.log"


class SmsLogSink:
    def __init__(self, file: Path = SMS_LOG_FILE) -> None:
        self._file = file

    async def send(self, *, mobile: str, text: str) -> None:
        message = {
            "sent_at": datetime.now(UTC).isoformat(),
            "mobile": mask_mobile(mobile),
            "text": text,
        }
        await asyncio.to_thread(self._append, json.dumps(message, ensure_ascii=False))

    def _append(self, line: str) -> None:
        self._file.parent.mkdir(exist_ok=True)
        with self._file.open("a", encoding="utf-8") as file:
            file.write(f"{line}\n")
