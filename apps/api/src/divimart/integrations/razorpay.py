"""The online payment provider, behind an interface.

Only the simulated one exists: no account, no network and no money. It signs its webhooks the way
Razorpay does, so everything after the webhook arrives is the code real payments will use.
"""

import hashlib
import hmac
import json
from collections.abc import Mapping
from typing import Literal, Protocol
from uuid import uuid4

from divimart.core.config import Settings


def sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


class PaymentGateway(Protocol):
    key_id: str

    async def create_order(self, *, amount_paise: int, receipt: str) -> str:
        """Returns the provider's order id."""
        ...

    async def create_refund(
        self, *, razorpay_payment_id: str, amount_paise: int, refund_id: str, attempt: int
    ) -> str:
        """Returns the provider's refund id. Asking twice with the same `refund_id` and `attempt`
        refunds once. The webhook later says whether it went through, quoting our `refund_id`.
        """
        ...


class SimulatedRazorpay:
    key_id = "rzp_test_simulated"

    def __init__(self, webhook_secret: str) -> None:
        self._webhook_secret = webhook_secret

    async def create_order(self, *, amount_paise: int, receipt: str) -> str:
        return f"order_sim_{uuid4().hex[:16]}"

    async def create_refund(
        self, *, razorpay_payment_id: str, amount_paise: int, refund_id: str, attempt: int
    ) -> str:
        return f"rfnd_sim_{refund_id.replace('-', '')}_{attempt}"

    def refund_webhook(
        self, *, refund_id: str, amount_paise: int, outcome: Literal["processed", "failed"]
    ) -> tuple[bytes, str, str]:
        refund = {"amount": amount_paise, "status": outcome, "notes": {"refund_id": refund_id}}
        return self._signed(
            {"event": f"refund.{outcome}", "payload": {"refund": {"entity": refund}}}
        )

    def payment_webhook(
        self,
        *,
        razorpay_order_id: str,
        amount_paise: int,
        outcome: Literal["captured", "failed"],
    ) -> tuple[bytes, str, str]:
        """The body, signature and event id Razorpay would send after a payment."""
        payment = {
            "id": f"pay_sim_{uuid4().hex[:16]}",
            "order_id": razorpay_order_id,
            "amount": amount_paise,
            "currency": "INR",
            "status": outcome,
        }
        return self._signed(
            {"event": f"payment.{outcome}", "payload": {"payment": {"entity": payment}}}
        )

    def _signed(self, event: Mapping[str, object]) -> tuple[bytes, str, str]:
        body = json.dumps(event).encode()
        return body, sign(body, self._webhook_secret), f"evt_sim_{uuid4().hex[:16]}"


def create_payment_gateway(settings: Settings) -> SimulatedRazorpay:
    if settings.payment_provider == "simulated":
        return SimulatedRazorpay(settings.razorpay_webhook_secret.get_secret_value())
    raise NotImplementedError(
        "PAYMENT_PROVIDER=razorpay is not built yet; use PAYMENT_PROVIDER=simulated in dev"
    )
