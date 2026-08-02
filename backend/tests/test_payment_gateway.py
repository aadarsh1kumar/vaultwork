import hashlib
import hmac
from decimal import Decimal

from app.services.payment_gateway import (
    MockPaymentGateway,
    RazorpayGateway,
    compute_mock_signature,
)


def test_mock_gateway_creates_order_with_expected_shape():
    gateway = MockPaymentGateway()
    order = gateway.create_order(Decimal("100.00"), "INR", receipt="r1")
    assert order.order_id.startswith("order_mock_")
    assert order.amount == Decimal("100.00")
    assert order.currency == "INR"
    assert order.key_id == "mock_key_id"


def test_mock_gateway_verifies_valid_signature():
    gateway = MockPaymentGateway()
    signature = compute_mock_signature("order_abc", "pay_xyz")
    assert gateway.verify_signature("order_abc", "pay_xyz", signature) is True


def test_mock_gateway_rejects_invalid_signature():
    gateway = MockPaymentGateway()
    assert gateway.verify_signature("order_abc", "pay_xyz", "totally-wrong") is False


def test_mock_gateway_rejects_signature_for_different_payment_id():
    gateway = MockPaymentGateway()
    signature = compute_mock_signature("order_abc", "pay_xyz")
    assert gateway.verify_signature("order_abc", "pay_different", signature) is False


def test_razorpay_gateway_signature_matches_documented_formula():
    """Verifies our implementation matches Razorpay's documented formula:
    HMAC-SHA256(order_id + "|" + payment_id, key_secret)."""
    gateway = RazorpayGateway(key_id="rzp_test_key", key_secret="rzp_test_secret")
    expected = hmac.new(b"rzp_test_secret", b"order_123|pay_456", hashlib.sha256).hexdigest()

    assert gateway.verify_signature("order_123", "pay_456", expected) is True
    assert gateway.verify_signature("order_123", "pay_456", "bad-signature") is False


def test_razorpay_gateway_uses_its_own_secret_not_mock_secret():
    gateway = RazorpayGateway(key_id="rzp_test_key", key_secret="a-real-secret")
    mock_style_signature = compute_mock_signature("order_1", "pay_1")
    # A signature valid for the mock gateway must NOT validate against a
    # real gateway configured with a different secret.
    assert gateway.verify_signature("order_1", "pay_1", mock_style_signature) is False
