"""Postgres enum types, each declared once so a migration creates it once."""

from enum import StrEnum

from sqlalchemy import Enum as SAEnum


def _pg_enum(enum: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum, name=name, values_callable=lambda members: [m.value for m in members])


class Role(StrEnum):
    CUSTOMER = "customer"
    ADMIN = "admin"
    DELIVERY = "delivery"


RoleType = _pg_enum(Role, "user_role")


class OrderStatus(StrEnum):
    PENDING_PAYMENT = "pending_payment"
    CONFIRMED = "confirmed"
    PAYMENT_EXPIRED = "payment_expired"
    CANCELLED = "cancelled"
    LOCKED = "locked"
    PACKED = "packed"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    PARTIALLY_DELIVERED = "partially_delivered"
    FAILED = "failed"


class PaymentMethod(StrEnum):
    RAZORPAY = "razorpay"
    COD = "cod"


OrderStatusType = _pg_enum(OrderStatus, "order_status")
PaymentMethodType = _pg_enum(PaymentMethod, "payment_method")
