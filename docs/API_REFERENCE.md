# API Reference

HTTP endpoints exposed by the Onshape AI Agent SSE server.

All endpoints except `/health`, `/`, and `/landing/index.html` require authentication.

---

## Authentication

Include your API key in the `X-API-Key` header:

```bash
curl -H "X-API-Key: osa_your_key_here" https://your-domain.com/health
```

---

## Health

### `GET /health`

Check server status. No auth required.

**Response:**
```json
{"status": "ok", "version": "0.4.0"}
```

---

## Billing

### `POST /v1/billing/checkout`

Create a Stripe Checkout session for a new subscription.

**Headers:** None (public endpoint)

**Body:**
```json
{
  "email": "user@example.com",
  "tier": "pro",
  "api_key_id": "optional_existing_key_id"
}
```

**Response:**
```json
{"checkout_url": "https://checkout.stripe.com/..."}
```

---

### `POST /v1/billing/portal`

Create a Stripe Customer Portal session.

**Headers:** None (public endpoint, but customer_id is required)

**Body:**
```json
{"stripe_customer_id": "cus_..."}
```

**Response:**
```json
{"portal_url": "https://billing.stripe.com/..."}
```

---

### `POST /v1/billing/webhook`

Receive Stripe webhooks.

**Headers:**
- `Stripe-Signature`: Webhook signing secret

**Body:** Raw Stripe webhook payload

**Response:**
```json
{"event": "checkout.session.completed", "action": "activated", "key_id": "..."}
```

---

## MCP SSE

### `GET /sse`

Connect to the MCP server via Server-Sent Events.

**Headers:**
- `X-API-Key`: Your API key

**Response:** SSE stream

---

### `POST /messages`

Send messages to the MCP server.

**Headers:**
- `Content-Type: application/json`

**Body:** MCP JSON-RPC message

---

## Dashboard

### `GET /dashboard`

User-facing usage dashboard (HTML page).

**Headers:**
- `X-API-Key`: Your API key

**Response:** HTML page with usage stats, subscription info, and workspace members.

---

## Workspaces

### `POST /v1/workspaces`

Create a new workspace.

**Headers:**
- `X-API-Key`: Owner's API key (must be Team tier or higher)

**Body:**
```json
{"name": "Engineering Team"}
```

**Response:**
```json
{
  "workspace_id": "ws_...",
  "name": "Engineering Team",
  "tier": "team"
}
```

---

### `GET /v1/workspaces`

List workspaces where the authenticated key is a member.

**Headers:**
- `X-API-Key`: Your API key

**Response:**
```json
{
  "workspaces": [
    {
      "workspace_id": "ws_...",
      "name": "Engineering Team",
      "owner_key_id": "...",
      "tier": "team",
      "created_at": 1779224498,
      "my_role": "owner"
    }
  ]
}
```

---

### `POST /v1/workspaces/:id/members`

Add a member to a workspace.

**Headers:**
- `X-API-Key`: Inviter's key (must be owner or admin)

**Body:**
```json
{
  "key_id": "key_id_of_member",
  "role": "member"
}
```

**Response:**
```json
{"status": "added"}
```

---

### `DELETE /v1/workspaces/:id/members/:key_id`

Remove a member from a workspace.

**Headers:**
- `X-API-Key`: Remover's key (must be owner or admin)

**Response:**
```json
{"status": "removed"}
```

---

### `GET /v1/workspaces/:id/members`

List all members of a workspace.

**Headers:**
- `X-API-Key`: Any workspace member's key

**Response:**
```json
{
  "members": [
    {
      "key_id": "...",
      "role": "owner",
      "joined_at": 1779224498,
      "email": "owner@example.com"
    }
  ]
}
```

---

## Landing Page

### `GET /`

Serves the landing page (`landing/index.html`). No auth required.

---

## Error Responses

| Status | Meaning |
|--------|---------|
| `400` | Bad request (missing field, invalid JSON) |
| `401` | Unauthorized (missing or invalid API key) |
| `403` | Forbidden (insufficient permissions) |
| `429` | Rate limit exceeded |
| `500` | Server error |

**Example error response:**
```json
{"error": "Rate limit exceeded for tier 'pro': 10000/10000 calls today."}
```

---

## Rate Limits

| Tier | Daily Calls |
|------|-------------|
| free | 100 |
| pro | 10,000 |
| team | 50,000 |
| enterprise | Unlimited |

Rate limits are enforced per API key. Team workspace members inherit the workspace's tier for limit calculations.
