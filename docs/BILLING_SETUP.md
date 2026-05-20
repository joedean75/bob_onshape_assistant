# Billing & Hosted SaaS Setup Guide

This document explains how to run the Onshape AI Agent as a monetized, hosted MCP endpoint.

## Architecture

```
┌─────────────────┐      X-API-Key       ┌──────────────────────────────┐
│  MCP Client     │ ───────────────────> │  Onshape AI Agent (SSE)      │
│  (Claude, etc.) │                      │  • Auth middleware           │
└─────────────────┘                      │  • Rate limiting             │
                                         │  • Usage metering            │
                                         │  • Stripe billing            │
                                         └──────────────────────────────┘
```

**`stdio` mode remains free.** Only the `sse` transport requires an API key.

---

## Prerequisites

- Stripe account (test or live)
- Stripe Price IDs for Pro and Team tiers
- Webhook endpoint secret (for production)

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `STRIPE_SECRET_KEY` | Yes | `sk_test_...` or `sk_live_...` |
| `STRIPE_WEBHOOK_SECRET` | For webhooks | Endpoint secret from Stripe Dashboard |
| `STRIPE_PRICE_PRO` | Yes | Price ID for `$29/mo` Pro tier |
| `STRIPE_PRICE_TEAM` | Yes | Price ID for `$79/mo` Team tier |
| `STRIPE_SUCCESS_URL` | No | Redirect after checkout (default: `http://localhost:3000/success`) |
| `STRIPE_CANCEL_URL` | No | Redirect on cancel (default: `http://localhost:3000/cancel`) |
| `OSA_AUTH_DB` | No | Path to SQLite auth DB (default: `/tmp/onshape_ai_agent_auth.db`) |
| `ONSHAPE_ACCESS_KEY` | Yes | Your Onshape API access key |
| `ONSHAPE_SECRET_KEY` | Yes | Your Onshape API secret key |

---

## 1. Create Stripe Products & Prices

In your Stripe Dashboard:

1. **Products → Add product**
   - Name: `Onshape AI Agent - Pro`
   - Price: `$29.00` / month
   - Save and copy the **Price ID** → `STRIPE_PRICE_PRO`

2. **Products → Add product**
   - Name: `Onshape AI Agent - Team`
   - Price: `$79.00` / month
   - Save and copy the **Price ID** → `STRIPE_PRICE_TEAM`

---

## 2. Configure Webhooks (Production)

In Stripe Dashboard → Developers → Webhooks:

- Endpoint URL: `https://your-domain.com/v1/billing/webhook`
- Events to send:
  - `checkout.session.completed`
  - `customer.subscription.deleted`
  - `invoice.payment_failed`

Copy the **Webhook signing secret** → `STRIPE_WEBHOOK_SECRET`

---

## 3. Generate API Keys

For beta users, early adopters, or manual enterprise accounts:

```bash
# Generate a free-tier key (e.g. for a demo)
onshape-mcp-admin generate user@example.com --tier free

# Generate a team key for an enterprise pilot
onshape-mcp-admin generate team@company.com --tier team

# List all keys
onshape-mcp-admin list

# Revoke a key
onshape-mcp-admin revoke <key_id>

# Check usage
onshape-mcp-admin usage <key_id>
```

Keys are stored in SQLite (default: `/tmp/onshape_ai_agent_auth.db`). In production,
mount this on a persistent volume or replace the `_get_db()` function in
`onshape_mcp/auth.py` with PostgreSQL.

---

## 4. Run the Hosted Server

```bash
# Export Stripe credentials
export STRIPE_SECRET_KEY=sk_test_...
export STRIPE_PRICE_PRO=price_...
export STRIPE_PRICE_TEAM=price_...

# Run SSE mode
onshape-ai-agent --sse --port 3000
```

Or with auto-reload during development:

```bash
MCP_TRANSPORT=sse MCP_PORT=3000 onshape-ai-agent --reload
```

---

## 5. Client Configuration

Users connect with their API key in the `X-API-Key` header:

### Claude Desktop

```json
{
  "mcpServers": {
    "onshape-hosted": {
      "url": "http://localhost:3000/sse",
      "headers": {
        "X-API-Key": "osa_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
      }
    }
  }
}
```

### Cursor

Add to `~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "onshape-hosted": {
      "url": "http://localhost:3000/sse",
      "headers": {
        "X-API-Key": "osa_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
      }
    }
  }
}
```

---

## 6. Checkout Flow (Web Integration)

To let users subscribe via a web page:

```bash
curl -X POST http://localhost:3000/v1/billing/checkout \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","tier":"pro"}'
```

Response:

```json
{"checkout_url": "https://checkout.stripe.com/..."}
```

Redirect the user to `checkout_url`. After payment, Stripe webhooks automatically
activate the key (if `api_key_id` was provided in the checkout request) or you
match by customer email manually.

---

## 7. Customer Portal

Let existing subscribers manage/cancel their subscription:

```bash
curl -X POST http://localhost:3000/v1/billing/portal \
  -H "Content-Type: application/json" \
  -d '{"stripe_customer_id":"cus_..."}'
```

Response:

```json
{"portal_url": "https://billing.stripe.com/..."}
```

---

## 8. Health Check

```bash
curl http://localhost:3000/health
```

Response:

```json
{"status": "ok", "version": "0.4.0"}
```

---

## 9. Rate Limits

| Tier | Daily Calls | Price |
|------|-------------|-------|
| free | 100 | $0 |
| pro | 10,000 | $29/mo |
| team | 50,000 | $79/mo |
| enterprise | Unlimited | Custom |

When the limit is exceeded, the server returns HTTP `429` with:

```json
{"error": "Rate limit exceeded for tier 'pro': 10000/10000 calls today. Upgrade at https://onshape-ai-agent.com/pricing"}
```

---

## 10. Production Checklist

- [ ] Use `sk_live_...` instead of `sk_test_...`
- [ ] Set `STRIPE_WEBHOOK_SECRET` and configure live webhook endpoint
- [ ] Move SQLite DB to persistent storage (or switch to PostgreSQL)
- [ ] Run behind HTTPS (Cloudflare, AWS ALB, Caddy, etc.)
- [ ] Set up monitoring (health endpoint + Stripe dashboard)
- [ ] Configure backup for auth DB
- [ ] Add DDoS protection / WAF rules on `/v1/billing/*`
