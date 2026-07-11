"""Tests for onshape_mcp.billing module."""

from __future__ import annotations

import importlib
import pytest
from unittest.mock import MagicMock, patch

from onshape_mcp import auth
from onshape_mcp import billing as bill


@pytest.fixture(autouse=True)
def temp_auth_db(tmp_path, monkeypatch):
    """Use a temporary SQLite DB for each test."""
    db_path = tmp_path / "test_billing.db"
    monkeypatch.setenv("OSA_AUTH_DB", str(db_path))
    auth.DB_PATH = db_path
    auth.init_db()
    yield
    if db_path.exists():
        db_path.unlink()


@pytest.fixture(autouse=True)
def stripe_env(monkeypatch):
    """Set Stripe environment variables for testing."""
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_12345")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_12345")
    monkeypatch.setenv("STRIPE_PRICE_PRO", "price_pro_123")
    monkeypatch.setenv("STRIPE_PRICE_TEAM", "price_team_456")
    monkeypatch.setenv("STRIPE_SUCCESS_URL", "http://localhost:3000/success")
    monkeypatch.setenv("STRIPE_CANCEL_URL", "http://localhost:3000/cancel")
    # Reload module constants
    bill.STRIPE_SECRET_KEY = "sk_test_12345"
    bill.STRIPE_WEBHOOK_SECRET = "whsec_12345"
    bill.STRIPE_PRICE_PRO = "price_pro_123"
    bill.STRIPE_PRICE_TEAM = "price_team_456"
    bill.STRIPE_SUCCESS_URL = "http://localhost:3000/success"
    bill.STRIPE_CANCEL_URL = "http://localhost:3000/cancel"
    bill.PRICE_TO_TIER = {"price_pro_123": "pro", "price_team_456": "team"}


class TestModuleReload:
    def test_price_to_tier_populated_on_reload(self, monkeypatch):
        """Test that PRICE_TO_TIER is populated when env vars are set."""
        monkeypatch.setenv("STRIPE_PRICE_PRO", "price_pro_test")
        monkeypatch.setenv("STRIPE_PRICE_TEAM", "price_team_test")
        importlib.reload(bill)
        assert bill.PRICE_TO_TIER.get("price_pro_test") == "pro"
        assert bill.PRICE_TO_TIER.get("price_team_test") == "team"


class TestTierToPriceId:
    def test_pro_tier(self):
        assert bill._tier_to_price_id("pro") == "price_pro_123"

    def test_team_tier(self):
        assert bill._tier_to_price_id("team") == "price_team_456"

    def test_unknown_tier(self):
        assert bill._tier_to_price_id("enterprise") is None


class TestInitStripe:
    def test_missing_stripe_library(self):
        with patch.object(bill, "stripe", None):
            with pytest.raises(RuntimeError, match="Stripe library not installed"):
                bill._init_stripe()

    def test_missing_secret_key(self, monkeypatch):
        monkeypatch.setenv("STRIPE_SECRET_KEY", "")
        bill.STRIPE_SECRET_KEY = ""
        with pytest.raises(RuntimeError, match="STRIPE_SECRET_KEY not set"):
            bill._init_stripe()


class TestCreateCheckoutSession:
    def test_success(self):
        mock_session = MagicMock()
        mock_session.id = "cs_test_123"
        mock_session.url = "https://checkout.stripe.com/pay/cs_test_123"

        with patch.object(bill.stripe.checkout.Session, "create", return_value=mock_session):
            result = bill.create_checkout_session("user@example.com", tier="pro")

        assert result.id == "cs_test_123"

    def test_no_price_id(self):
        with patch.object(bill, "STRIPE_PRICE_PRO", ""):
            with patch.object(bill, "PRICE_TO_TIER", {}):
                with pytest.raises(ValueError, match="No Stripe Price ID configured"):
                    bill.create_checkout_session("user@example.com", tier="pro")

    def test_with_api_key_id(self):
        mock_session = MagicMock()
        mock_session.id = "cs_test_456"

        with patch.object(bill.stripe.checkout.Session, "create", return_value=mock_session):
            result = bill.create_checkout_session("user@example.com", tier="team", api_key_id="key_123")

        assert result.id == "cs_test_456"


class TestCreatePortalSession:
    def test_success(self):
        mock_session = MagicMock()
        mock_session.id = "bps_test_123"
        mock_session.url = "https://billing.stripe.com/session/bps_test_123"

        with patch.object(bill.stripe.billing_portal.Session, "create", return_value=mock_session):
            result = bill.create_portal_session("cus_123")

        assert result.id == "bps_test_123"


class TestHandleWebhook:
    def test_checkout_completed_with_api_key(self):
        key = auth.generate_api_key("webhook@example.com", tier="free")
        obj = auth.get_key_by_hash(key)

        mock_event = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "subscription": "sub_123",
                    "customer": "cus_123",
                    "metadata": {"tier": "pro", "api_key_id": obj.key_id},
                }
            },
        }

        with patch.object(bill.stripe.Webhook, "construct_event", return_value=mock_event):
            result = bill.handle_webhook(b"payload", "sig_header")

        assert result["action"] == "activated"
        assert result["key_id"] == obj.key_id
        assert result["tier"] == "pro"

        # Verify tier was updated in DB
        updated = auth.get_key_by_hash(key)
        assert updated.tier == "pro"
        assert updated.stripe_customer_id == "cus_123"
        assert updated.stripe_subscription_id == "sub_123"

    def test_checkout_completed_without_api_key(self):
        mock_event = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "subscription": "sub_123",
                    "customer": "cus_123",
                    "metadata": {"tier": "pro"},
                }
            },
        }

        with patch.object(bill.stripe.Webhook, "construct_event", return_value=mock_event):
            result = bill.handle_webhook(b"payload", "sig_header")

        assert result["action"] == "pending"
        assert result["customer_id"] == "cus_123"

    def test_subscription_deleted(self):
        key = auth.generate_api_key("cancel@example.com", tier="pro")
        obj = auth.get_key_by_hash(key)
        # Simulate a prior activation
        conn = auth._get_db()
        conn.execute(
            "UPDATE api_keys SET stripe_subscription_id = ? WHERE key_id = ?",
            ("sub_999", obj.key_id),
        )
        conn.commit()
        conn.close()

        mock_event = {
            "type": "customer.subscription.deleted",
            "data": {"object": {"id": "sub_999"}},
        }

        with patch.object(bill.stripe.Webhook, "construct_event", return_value=mock_event):
            result = bill.handle_webhook(b"payload", "sig_header")

        assert result["action"] == "downgraded"
        assert result["key_id"] == obj.key_id

        updated = auth.get_key_by_hash(key)
        assert updated.tier == "free"

    def test_subscription_deleted_no_match(self):
        mock_event = {
            "type": "customer.subscription.deleted",
            "data": {"object": {"id": "sub_unknown"}},
        }

        with patch.object(bill.stripe.Webhook, "construct_event", return_value=mock_event):
            result = bill.handle_webhook(b"payload", "sig_header")

        assert result["action"] == "no_match"
        assert result["subscription_id"] == "sub_unknown"

    def test_payment_failed(self):
        mock_event = {
            "type": "invoice.payment_failed",
            "data": {"object": {"customer": "cus_123", "subscription": "sub_456"}},
        }

        with patch.object(bill.stripe.Webhook, "construct_event", return_value=mock_event):
            result = bill.handle_webhook(b"payload", "sig_header")

        assert result["action"] == "logged"
        assert result["customer_id"] == "cus_123"

    def test_unhandled_event(self):
        mock_event = {
            "type": "invoice.created",
            "data": {"object": {"id": "inv_123"}},
        }

        with patch.object(bill.stripe.Webhook, "construct_event", return_value=mock_event):
            result = bill.handle_webhook(b"payload", "sig_header")

        assert result["event"] == "invoice.created"
        assert result["action"] == "none"

    def test_missing_webhook_secret(self, monkeypatch):
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "")
        bill.STRIPE_WEBHOOK_SECRET = ""
        with pytest.raises(RuntimeError, match="STRIPE_WEBHOOK_SECRET not set"):
            bill.handle_webhook(b"payload", "sig_header")


class TestHandleCheckoutCompleted:
    def test_direct_call(self):
        key = auth.generate_api_key("direct@example.com", tier="free")
        obj = auth.get_key_by_hash(key)

        session = {
            "subscription": "sub_123",
            "customer": "cus_123",
            "metadata": {"tier": "team", "api_key_id": obj.key_id},
        }

        result = bill._handle_checkout_completed(session)
        assert result["action"] == "activated"

        updated = auth.get_key_by_hash(key)
        assert updated.tier == "team"

    def test_direct_call_no_key_id(self):
        session = {
            "subscription": "sub_123",
            "customer": "cus_123",
            "metadata": {"tier": "pro"},
        }

        result = bill._handle_checkout_completed(session)
        assert result["action"] == "pending"
