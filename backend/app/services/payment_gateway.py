"""Payment gateway.

Razorpay's actual flow is two-step and client-involved, not a single
server-side "charge" call: (1) the backend creates an Order, (2) the
frontend collects payment via Razorpay Checkout against that order and
gets back a payment_id + signature, which (3) the backend verifies before
trusting that money moved. This module implements exactly that shape for
both the mock backend (used in tests/dev) and the real Razorpay backend,
so the verification logic that actually matters gets exercised by tests
either way — only order creation differs (a mock ID vs. a real API call).
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

import httpx

from app.core.config import settings

RAZORPAY_ORDERS_URL = "https://api.razorpay.com/v1/orders"

# Fixed dev-only secret so the mock gateway's signature verification exercises
# the same HMAC comparison code real Razorpay verification uses. Never used
# when real RAZORPAY_KEY_SECRET is configured.
MOCK_GATEWAY_SECRET = "mock-dev-secret-not-for-production-use"


@dataclass
class OrderResult:
    order_id: str
    amount: Decimal
    currency: str
    key_id: str  # public key the frontend needs to open Razorpay Checkout


class PaymentGatewayError(Exception):
    """Raised when order creation fails (network error, bad API response)."""


class PaymentGateway(Protocol):
    def create_order(self, amount: Decimal, currency: str, receipt: str) -> OrderResult: ...

    def verify_signature(self, order_id: str, payment_id: str, signature: str) -> bool: ...


def _sign(order_id: str, payment_id: str, secret: str) -> str:
    """Razorpay's documented signature formula: HMAC-SHA256 of
    "{order_id}|{payment_id}" using the account's key secret."""
    message = f"{order_id}|{payment_id}".encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def compute_mock_signature(order_id: str, payment_id: str) -> str:
    """Exposed for tests: lets test code simulate a successful Razorpay
    Checkout callback without a live gateway."""
    return _sign(order_id, payment_id, MOCK_GATEWAY_SECRET)


class MockPaymentGateway:
    key_id = "mock_key_id"

    def create_order(self, amount: Decimal, currency: str, receipt: str) -> OrderResult:
        order_id = f"order_mock_{uuid.uuid4().hex[:16]}"
        return OrderResult(order_id=order_id, amount=amount, currency=currency, key_id=self.key_id)

    def verify_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        expected = _sign(order_id, payment_id, MOCK_GATEWAY_SECRET)
        return hmac.compare_digest(expected, signature)


class RazorpayGateway:
    def __init__(self, key_id: str, key_secret: str) -> None:
        self.key_id = key_id
        self.key_secret = key_secret

    def create_order(self, amount: Decimal, currency: str, receipt: str) -> OrderResult:
        # Razorpay amounts are in the smallest currency unit (e.g. paise for INR).
        amount_subunits = int((amount * 100).to_integral_value())
        try:
            response = httpx.post(
                RAZORPAY_ORDERS_URL,
                auth=(self.key_id, self.key_secret),
                json={"amount": amount_subunits, "currency": currency, "receipt": receipt},
                timeout=15.0,
            )
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise PaymentGatewayError(f"Razorpay order creation failed: {exc}") from exc

        return OrderResult(
            order_id=data["id"], amount=amount, currency=currency, key_id=self.key_id
        )

    def verify_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        expected = _sign(order_id, payment_id, self.key_secret)
        return hmac.compare_digest(expected, signature)


def get_payment_gateway() -> PaymentGateway:
    if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET:
        return RazorpayGateway(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
    return MockPaymentGateway()


def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
    """Verifies Razorpay's X-Razorpay-Signature header on incoming webhooks:
    HMAC-SHA256 of the raw request body using the webhook secret (a
    different secret than the API key secret, configured separately in the
    Razorpay dashboard)."""
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        return False
    expected = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode(), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
