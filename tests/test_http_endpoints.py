"""Tests for HTTP endpoints in server.py ASGI app."""

import pytest
from unittest.mock import patch, AsyncMock
import httpx

from onshape_mcp import server as server_module


@pytest.fixture
def client():
    """Provide an httpx AsyncClient for the SSE app."""
    transport = httpx.ASGITransport(app=server_module.sse_app)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


class TestHealthCheck:
    """Test /health endpoint."""

    @pytest.mark.asyncio
    async def test_health(self, client):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"


class TestBillingCheckout:
    """Test /v1/billing/checkout endpoint."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.billing_module")
    async def test_checkout_success(self, mock_billing, client):
        mock_session = mock_billing.create_checkout_session.return_value
        mock_session.url = "https://checkout.stripe.com/test"

        response = await client.post("/v1/billing/checkout", json={
            "email": "test@example.com",
            "tier": "pro",
        })

        assert response.status_code == 200
        assert "checkout_url" in response.json()

    @pytest.mark.asyncio
    async def test_checkout_missing_email(self, client):
        response = await client.post("/v1/billing/checkout", json={"tier": "pro"})
        assert response.status_code == 400
        assert "email" in response.json()["error"]

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.billing_module")
    async def test_checkout_error(self, mock_billing, client):
        mock_billing.create_checkout_session.side_effect = Exception("Stripe error")

        response = await client.post("/v1/billing/checkout", json={
            "email": "test@example.com",
            "tier": "pro",
        })

        assert response.status_code == 500


class TestBillingPortal:
    """Test /v1/billing/portal endpoint."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.billing_module")
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    async def test_portal_success(self, mock_get_key, mock_extract, mock_billing, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {
            "key_id": "k1", "owner_email": "test@example.com", "tier": "pro"
        })()
        mock_billing.create_portal_session.return_value = type("Session", (), {"url": "https://portal.stripe.com/test"})()

        response = await client.post("/v1/billing/portal", json={
            "stripe_customer_id": "cus_123"
        }, headers={"x-api-key": "osa_test_key"})

        assert response.status_code == 200
        assert "portal_url" in response.json()

    @pytest.mark.asyncio
    async def test_portal_missing_customer_id(self, client):
        response = await client.post("/v1/billing/portal", json={})
        assert response.status_code == 400
        assert "stripe_customer_id" in response.json()["error"]


class TestBillingWebhook:
    """Test /v1/billing/webhook endpoint."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.billing_module")
    async def test_webhook_success(self, mock_billing, client):
        mock_billing.handle_webhook.return_value = {"status": "processed"}

        response = await client.post("/v1/billing/webhook", content=b"test_payload", headers={
            "stripe-signature": "sig_test"
        })

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_webhook_missing_signature(self, client):
        response = await client.post("/v1/billing/webhook", content=b"test_payload")
        assert response.status_code == 400


class TestWorkspaces:
    """Test /v1/workspaces endpoints."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.get_workspaces_for_key")
    async def test_list_workspaces(self, mock_get_ws, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()
        mock_get_ws.return_value = [{"workspace_id": "ws_1", "name": "Team A"}]

        response = await client.get("/v1/workspaces", headers={"x-api-key": "osa_test_key"})

        assert response.status_code == 200
        assert "workspaces" in response.json()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.workspaces_module.get_workspaces_for_key")
    async def test_list_workspaces_empty_for_invalid(self, mock_get_ws, mock_extract, client):
        mock_extract.return_value = "osa_invalid"
        mock_get_ws.return_value = []

        response = await client.get("/v1/workspaces", headers={"x-api-key": "osa_invalid"})
        assert response.status_code == 200
        assert response.json()["workspaces"] == []

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.create_workspace")
    async def test_create_workspace(self, mock_create, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()
        mock_create.return_value = type("WS", (), {
            "workspace_id": "ws_new", "name": "New Team", "tier": "pro"
        })()

        response = await client.post("/v1/workspaces", json={
            "name": "New Team", "tier": "pro"
        }, headers={"x-api-key": "osa_test_key"})

        assert response.status_code == 201
        data = response.json()
        assert data["workspace_id"] == "ws_new"


class TestDashboard:
    """Test /dashboard endpoint."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.render_dashboard")
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    async def test_dashboard(self, mock_get_key, mock_extract, mock_render, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {
            "key_id": "k1", "owner_email": "test@example.com", "tier": "pro"
        })()
        mock_render.return_value = "<html>Dashboard</html>"

        response = await client.get("/dashboard", headers={"x-api-key": "osa_test_key"})

        assert response.status_code == 200
        assert "Dashboard" in response.text


class TestNotFound:
    """Test 404 fallback."""

    @pytest.mark.asyncio
    async def test_404(self, client):
        response = await client.get("/nonexistent")
        assert response.status_code == 404
        assert "Not Found" in response.text
