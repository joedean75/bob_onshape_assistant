"""Stripe billing integration for Onshape AI Agent.

Provides:
- Checkout session creation for new subscriptions
- Customer Portal session creation for existing subscribers
- Webhook handler for Stripe events

Environment variables required:
  STRIPE_SECRET_KEY         — Stripe secret key (sk_test_... or sk_live_...)
  STRIPE_WEBHOOK_SECRET     — Endpoint secret for webhook verification
  STRIPE_PRICE_PRO          — Price ID for Pro tier ($29/mo)
  STRIPE_PRICE_TEAM         — Price ID for Team tier ($79/mo for 5)
  STRIPE_SUCCESS_URL        — Redirect after successful checkout
  STRIPE_CANCEL_URL         — Redirect if checkout is abandoned

License: Commercial use requires a valid subscription.
"""

from __future__ import annotations

import os
from typing import Any, Optional

from loguru import logger

# Stripe is an optional dependency; gracefully degrade if missing.
try:
    import stripe
except ModuleNotFoundError:  # pragma: no cover
    stripe = None  # type: ignore[assignment]

# ─── Configuration ───────────────────────────────────────────────────────────

STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
STRIPE_PRICE_PRO = os.getenv("STRIPE_PRICE_PRO", "")
STRIPE_PRICE_TEAM = os.getenv("STRIPE_PRICE_TEAM", "")
STRIPE_SUCCESS_URL = os.getenv("STRIPE_SUCCESS_URL", "http://localhost:3000/success")
STRIPE_CANCEL_URL = os.getenv("STRIPE_CANCEL_URL", "http://localhost:3000/cancel")

# Map Stripe Price IDs to internal tier names
PRICE_TO_TIER: dict[str, str] = {}
if STRIPE_PRICE_PRO:
    PRICE_TO_TIER[STRIPE_PRICE_PRO] = "pro"
if STRIPE_PRICE_TEAM:
    PRICE_TO_TIER[STRIPE_PRICE_TEAM] = "team"


# ─── Stripe client init ──────────────────────────────────────────────────────


def _init_stripe() -> None:
    if stripe is None:
        raise RuntimeError("Stripe library not installed. Run: pip install stripe")
    if not STRIPE_SECRET_KEY:
        raise RuntimeError("STRIPE_SECRET_KEY not set. Add it to your environment.")
    stripe.api_key = STRIPE_SECRET_KEY
    if "localhost" in STRIPE_SUCCESS_URL or "localhost" in STRIPE_CANCEL_URL:
        logger.warning(
            "Stripe checkout URLs point to localhost. Set STRIPE_SUCCESS_URL and "
            "STRIPE_CANCEL_URL to your production domain before accepting real payments."
        )


# ─── Public API ──────────────────────────────────────────────────────────────


def create_checkout_session(
    email: str,
    tier: str = "pro",
    api_key_id: Optional[str] = None,
) -> Any:
    """Create a Stripe Checkout session for a new subscriber.

    Returns the session dict from Stripe (contains `url` for redirect).
    """
    _init_stripe()

    price_id = _tier_to_price_id(tier)
    if not price_id:
        raise ValueError(f"No Stripe Price ID configured for tier '{tier}'")

    metadata = {"tier": tier}
    if api_key_id:
        metadata["api_key_id"] = api_key_id

    session = stripe.checkout.Session.create(  # type: ignore[attr-defined]
        customer_email=email,
        payment_method_types=["card"],
        line_items=[
            {
                "price": price_id,
                "quantity": 1,
            }
        ],
        mode="subscription",
        success_url=STRIPE_SUCCESS_URL,
        cancel_url=STRIPE_CANCEL_URL,
        subscription_data={
            "metadata": metadata,
        },
        metadata=metadata,
    )
    logger.info(f"Created checkout session {session.id} for {email} ({tier})")
    return session


def create_portal_session(stripe_customer_id: str) -> Any:
    """Create a Stripe Customer Portal session.

    Returns the session dict (contains `url` for redirect).
    """
    _init_stripe()
    session = stripe.billing_portal.Session.create(  # type: ignore[attr-defined]
        customer=stripe_customer_id,
        return_url=STRIPE_SUCCESS_URL,
    )
    logger.info(f"Created portal session {session.id} for customer {stripe_customer_id}")
    return session


def handle_webhook(payload: bytes, sig_header: str) -> dict:
    """Process a Stripe webhook payload.

    Returns a dict describing what action was taken.
    """
    _init_stripe()

    if not STRIPE_WEBHOOK_SECRET:
        raise RuntimeError("STRIPE_WEBHOOK_SECRET not set")

    event = stripe.Webhook.construct_event(  # type: ignore[attr-defined]
        payload, sig_header, STRIPE_WEBHOOK_SECRET
    )

    event_type = event["type"]
    data_object = event["data"]["object"]
    logger.info(f"Stripe webhook: {event_type}")

    result = {"event": event_type, "action": "none"}

    if event_type == "checkout.session.completed":
        result = _handle_checkout_completed(data_object)
    elif event_type == "customer.subscription.deleted":
        result = _handle_subscription_deleted(data_object)
    elif event_type == "invoice.payment_failed":
        result = _handle_payment_failed(data_object)

    return result


# ─── Internal handlers ───────────────────────────────────────────────────────


def _tier_to_price_id(tier: str) -> Optional[str]:
    mapping = {"pro": STRIPE_PRICE_PRO, "team": STRIPE_PRICE_TEAM}
    return mapping.get(tier)


def _handle_checkout_completed(session: dict) -> dict:
    """Activate the user's API key when checkout succeeds."""
    from .auth import update_key_tier, _get_db

    subscription_id = session.get("subscription")
    customer_id = session.get("customer")
    metadata = session.get("metadata", {})
    tier = metadata.get("tier", "pro")
    api_key_id = metadata.get("api_key_id")

    # If we have an api_key_id in metadata, update it directly
    if api_key_id:
        update_key_tier(api_key_id, tier)
        # Also record Stripe IDs
        conn = _get_db()
        with conn:
            conn.execute(
                """
                UPDATE api_keys
                SET stripe_customer_id = ?, stripe_subscription_id = ?
                WHERE key_id = ?
                """,
                (customer_id, subscription_id, api_key_id),
            )
        conn.close()
        logger.info(f"Activated key {api_key_id} to tier={tier}")
        return {
            "event": "checkout.session.completed",
            "action": "activated",
            "key_id": api_key_id,
            "tier": tier,
        }

    # Otherwise we may need to match by customer email later
    logger.warning(
        f"Checkout completed but no api_key_id in metadata. customer={customer_id} tier={tier}"
    )
    return {
        "event": "checkout.session.completed",
        "action": "pending",
        "customer_id": customer_id,
        "tier": tier,
    }


def _handle_subscription_deleted(subscription: dict) -> dict:
    """Downgrade the user to free when subscription ends."""
    from .auth import update_key_tier, _get_db

    subscription_id = subscription.get("id")
    conn = _get_db()
    row = conn.execute(
        "SELECT key_id FROM api_keys WHERE stripe_subscription_id = ?",
        (subscription_id,),
    ).fetchone()
    conn.close()

    if row:
        key_id = row["key_id"]
        update_key_tier(key_id, "free")
        logger.info(f"Downgraded key {key_id} to free (subscription deleted)")
        return {
            "event": "customer.subscription.deleted",
            "action": "downgraded",
            "key_id": key_id,
        }

    logger.warning(f"Subscription deleted but no matching key: {subscription_id}")
    return {
        "event": "customer.subscription.deleted",
        "action": "no_match",
        "subscription_id": subscription_id,
    }


def _handle_payment_failed(invoice: dict) -> dict:
    """Log payment failure — Stripe will retry automatically."""
    customer_id = invoice.get("customer")
    subscription_id = invoice.get("subscription")
    logger.warning(f"Payment failed for customer={customer_id} subscription={subscription_id}")
    return {
        "event": "invoice.payment_failed",
        "action": "logged",
        "customer_id": customer_id,
        "subscription_id": subscription_id,
    }
