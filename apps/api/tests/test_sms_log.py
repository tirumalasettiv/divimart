import json
from pathlib import Path

from divimart.integrations.sms_log import SmsLogSink


async def test_each_message_is_appended_with_the_number_masked(tmp_path: Path) -> None:
    file = tmp_path / "temp" / "sms.log"
    sink = SmsLogSink(file)

    await sink.send(mobile="+919848000001", text="Your DiviMart code is 123456")
    await sink.send(mobile="+919848000002", text="మీ ఆర్డర్ వచ్చింది")

    first, second = [json.loads(line) for line in file.read_text("utf-8").splitlines()]
    assert (first["mobile"], first["text"]) == ("******0001", "Your DiviMart code is 123456")
    assert first["sent_at"].endswith("+00:00")
    assert (second["mobile"], second["text"]) == ("******0002", "మీ ఆర్డర్ వచ్చింది")
