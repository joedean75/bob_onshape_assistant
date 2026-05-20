# Deployment Guide

Deploy the Onshape AI Agent anywhere: Docker, Fly.io, AWS, GCP, or bare metal.

---

## Quick Start (Docker Compose)

```bash
git clone <repo-url> && cd onshape-ai-agent

# Create .env
cat > .env << 'EOF'
ONSHAPE_ACCESS_KEY=your_access_key
ONSHAPE_SECRET_KEY=your_secret_key
STRIPE_SECRET_KEY=sk_live_...
STRIPE_PRICE_PRO=price_...
STRIPE_PRICE_TEAM=price_...
STRIPE_SUCCESS_URL=https://your-domain.com/success
STRIPE_CANCEL_URL=https://your-domain.com/cancel
EOF

mkdir -p data
docker compose up -d

curl http://localhost:3000/health
```

---

## Docker

```bash
docker build -t onshape-ai-agent:latest .

docker run -d \
  --name onshape-ai-agent \
  -p 3000:8080 \
  -e ONSHAPE_ACCESS_KEY=... \
  -e ONSHAPE_SECRET_KEY=... \
  -e STRIPE_SECRET_KEY=... \
  -v $(pwd)/data:/data \
  --restart unless-stopped \
  onshape-ai-agent:latest
```

Mount `/data` to persist the SQLite auth database.

---

## Fly.io (Recommended)

```bash
# Install flyctl
curl -L https://fly.io/install.sh | sh

# Launch
fly launch --name onshape-ai-agent --region iad

# Create persistent volume
fly volumes create onshape_data --size 1 --region iad

# Set secrets
fly secrets set ONSHAPE_ACCESS_KEY=...
fly secrets set ONSHAPE_SECRET_KEY=...
fly secrets set STRIPE_SECRET_KEY=...
fly secrets set STRIPE_PRICE_PRO=...
fly secrets set STRIPE_PRICE_TEAM=...

# Deploy
fly deploy
```

---

## AWS (ECS / Fargate)

1. Build and push to ECR
2. Create ECS task definition with Fargate
3. Mount an EFS volume at `/data`
4. Use an Application Load Balancer with HTTPS

See the full AWS example in the repo wiki.

---

## GCP (Cloud Run)

```bash
gcloud builds submit --tag gcr.io/PROJECT_ID/onshape-ai-agent

gcloud run deploy onshape-ai-agent \
  --image gcr.io/PROJECT_ID/onshape-ai-agent \
  --port 8080 \
  --set-env-vars MCP_TRANSPORT=sse,MCP_PORT=8080 \
  --allow-unauthenticated
```

Note: Cloud Run's ephemeral filesystem means SQLite resets on cold starts. Use Cloud SQL (PostgreSQL) for production.

---

## Bare Metal / VPS

1. Install Python 3.13+ and uv
2. `uv pip install -e ".[dev]"`
3. Create a systemd service
4. Put Caddy or nginx in front for HTTPS

See the full bare-metal example in the repo wiki.

---

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ONSHAPE_ACCESS_KEY` | Yes | - | Onshape API access key |
| `ONSHAPE_SECRET_KEY` | Yes | - | Onshape API secret key |
| `STRIPE_SECRET_KEY` | For billing | - | Stripe secret key |
| `STRIPE_WEBHOOK_SECRET` | For webhooks | - | Stripe webhook signing secret |
| `STRIPE_PRICE_PRO` | For billing | - | Stripe Price ID for Pro tier |
| `STRIPE_PRICE_TEAM` | For billing | - | Stripe Price ID for Team tier |
| `MCP_TRANSPORT` | No | `stdio` | `stdio` or `sse` |
| `MCP_PORT` | No | `3000` | SSE server port |
| `OSA_AUTH_DB` | No | `/tmp/...` | SQLite DB path |

---

## SSL / HTTPS

- **Fly.io**: Automatic
- **AWS**: ALB with ACM certificate
- **GCP**: Cloud Run automatic
- **Bare metal**: Caddy (automatic Let's Encrypt)

---

## Backup

Back up the SQLite database daily:

```bash
0 2 * * * cp /data/auth.db /backups/auth-$(date +%Y%m%d).db
```

For high availability, migrate to PostgreSQL by replacing `_get_db()` in `auth.py`.

---

## Updating

```bash
# Docker Compose
docker compose pull && docker compose up -d

# Fly.io
fly deploy

# systemd
git pull && sudo systemctl restart onshape-ai-agent
```
