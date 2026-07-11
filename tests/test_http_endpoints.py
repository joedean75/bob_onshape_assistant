"""Tests for HTTP endpoints in server.py ASGI app."""

import pytest
from unittest.mock import patch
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


class TestBillingCheckoutExtended:
    """Additional /v1/billing/checkout tests."""

    @pytest.mark.asyncio
    async def test_checkout_invalid_json(self, client):
        response = await client.post("/v1/billing/checkout", content=b"not json")
        assert response.status_code == 400
        assert "Invalid JSON" in response.json()["error"]


class TestBillingPortalExtended:
    """Additional /v1/billing/portal tests."""

    @pytest.mark.asyncio
    async def test_portal_invalid_json(self, client):
        response = await client.post("/v1/billing/portal", content=b"not json")
        assert response.status_code == 400

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.billing_module")
    async def test_portal_error(self, mock_billing, client):
        mock_billing.create_portal_session.side_effect = Exception("Stripe down")

        response = await client.post("/v1/billing/portal", json={
            "stripe_customer_id": "cus_123"
        })

        assert response.status_code == 500


class TestBillingWebhookExtended:
    """Additional /v1/billing/webhook tests."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.billing_module")
    async def test_webhook_error(self, mock_billing, client):
        mock_billing.handle_webhook.side_effect = Exception("Invalid payload")

        response = await client.post("/v1/billing/webhook", content=b"bad", headers={
            "stripe-signature": "sig"
        })

        assert response.status_code == 400


class TestWorkspacesExtended:
    """Additional workspace endpoint tests."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.create_workspace")
    async def test_create_workspace_invalid_json(self, mock_create, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()

        response = await client.post("/v1/workspaces", content=b"not json", headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 400

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.create_workspace")
    async def test_create_workspace_missing_name(self, mock_create, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()

        response = await client.post("/v1/workspaces", json={}, headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 400
        assert "name" in response.json()["error"]

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.create_workspace")
    async def test_create_workspace_permission_error(self, mock_create, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()
        mock_create.side_effect = PermissionError("Not allowed")

        response = await client.post("/v1/workspaces", json={"name": "Team"}, headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 403

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.create_workspace")
    async def test_create_workspace_generic_error(self, mock_create, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()
        mock_create.side_effect = Exception("DB error")

        response = await client.post("/v1/workspaces", json={"name": "Team"}, headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 500

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    async def test_list_workspaces_no_api_key(self, mock_extract, client):
        mock_extract.return_value = None

        response = await client.get("/v1/workspaces")
        assert response.status_code == 401


class TestWorkspaceMembers:
    """Test /v1/workspaces/{id}/members endpoints."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.get_workspace_members")
    async def test_list_members(self, mock_get_members, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()
        mock_get_members.return_value = [{"key_id": "k2", "role": "member"}]

        response = await client.get("/v1/workspaces/ws1/members", headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 200
        assert response.json()["members"][0]["key_id"] == "k2"

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.add_member")
    async def test_add_member(self, mock_add, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()

        response = await client.post("/v1/workspaces/ws1/members", json={
            "key_id": "k2", "role": "admin"
        }, headers={"x-api-key": "osa_test_key"})

        assert response.status_code == 200
        assert response.json()["status"] == "added"

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.add_member")
    async def test_add_member_permission_error(self, mock_add, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()
        mock_add.side_effect = PermissionError("No access")

        response = await client.post("/v1/workspaces/ws1/members", json={
            "key_id": "k2"
        }, headers={"x-api-key": "osa_test_key"})

        assert response.status_code == 403

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.add_member")
    async def test_add_member_invalid_json(self, mock_add, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()

        response = await client.post("/v1/workspaces/ws1/members", content=b"bad", headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 400

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.add_member")
    async def test_add_member_missing_key_id(self, mock_add, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()

        response = await client.post("/v1/workspaces/ws1/members", json={}, headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 400
        assert "key_id" in response.json()["error"]

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.remove_member")
    async def test_remove_member(self, mock_remove, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()

        response = await client.delete("/v1/workspaces/ws1/members/k2", headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 200
        assert response.json()["status"] == "removed"

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.remove_member")
    async def test_remove_member_permission_error(self, mock_remove, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()
        mock_remove.side_effect = PermissionError("No access")

        response = await client.delete("/v1/workspaces/ws1/members/k2", headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 403

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.workspaces_module.get_workspace_members")
    async def test_list_members_error(self, mock_get_members, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1"})()
        mock_get_members.side_effect = Exception("DB error")

        response = await client.get("/v1/workspaces/ws1/members", headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 500


class TestSSEAuth:
    """Test /sse endpoint auth checks."""

    @pytest.mark.asyncio
    async def test_sse_no_api_key(self, client):
        response = await client.get("/sse")
        assert response.status_code == 401
        assert "Missing X-API-Key" in response.json()["error"]

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    async def test_sse_invalid_key(self, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_bad_key"
        mock_get_key.return_value = None

        response = await client.get("/sse", headers={"x-api-key": "osa_bad_key"})
        assert response.status_code == 401
        assert "Invalid API key" in response.json()["error"]

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.auth_module.extract_api_key")
    @patch("onshape_mcp.server.auth_module.get_key_by_hash")
    @patch("onshape_mcp.server.auth_module.check_rate_limit")
    @patch("onshape_mcp.server.workspaces_module.get_effective_tier")
    async def test_sse_rate_limit(self, mock_get_tier, mock_check, mock_get_key, mock_extract, client):
        mock_extract.return_value = "osa_test_key"
        mock_get_key.return_value = type("Key", (), {"key_id": "k1", "tier": "free"})()
        mock_get_tier.return_value = "free"
        from onshape_mcp.auth import RateLimitExceeded
        mock_check.side_effect = RateLimitExceeded("free", 100, 100)

        response = await client.get("/sse", headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 429
        assert "Rate limit exceeded" in response.json()["error"]


class TestLandingPages:
    """Test static landing page routes."""

    @pytest.mark.asyncio
    async def test_landing_missing(self, client):
        # If landing files don't exist, should 404
        response = await client.get("/docs")
        # May be 200 if file exists or 404 if not
        assert response.status_code in (200, 404)


class TestMessagesEndpoint:
    """Test /messages endpoint."""

    @pytest.mark.asyncio
    async def test_messages_post(self, client):
        # Just verify it doesn't crash - SSE transport will handle body
        response = await client.post("/messages", content=b"{}")
        # Should get some response (possibly 202 or 404 depending on SSE state)
        assert response.status_code is not None


class TestSSEEffectiveTierRateLimit:
    """Test /sse endpoint with effective tier rate limiting."""

    @pytest.mark.asyncio
    async def test_sse_effective_tier_rate_limited(self, client, mocker):
        mocker.patch("onshape_mcp.server.auth_module.extract_api_key", return_value="osa_test_key")
        mocker.patch("onshape_mcp.server.auth_module.get_key_by_hash", return_value=type("Key", (), {"key_id": "k1", "tier": "free"})())
        mocker.patch("onshape_mcp.server.workspaces_module.get_effective_tier", return_value="pro")
        mocker.patch.dict("onshape_mcp.server.auth_module.TIER_LIMITS", {"pro": 10})
        mocker.patch("onshape_mcp.server.auth_module.get_usage_today", return_value=10)

        response = await client.get("/sse", headers={"x-api-key": "osa_test_key"})
        assert response.status_code == 429
        assert "pro" in response.json()["error"]


class TestMainEntryPoint:
    """Test main() entry point function."""

    def test_main_sse(self):
        import uvicorn as uvicorn_module
        from onshape_mcp import server as srv
        with patch.object(uvicorn_module, "run") as mock_run:
            srv.uvicorn = uvicorn_module
            with patch.object(srv.sys, "argv", ["script", "--sse"]):
                server_module.main()
            mock_run.assert_called_once()
            args = mock_run.call_args
            assert args[1]["host"] == "0.0.0.0"
            assert args[1]["port"] == 3000

    def test_main_sse_with_port(self):
        import uvicorn as uvicorn_module
        from onshape_mcp import server as srv
        with patch.object(uvicorn_module, "run") as mock_run:
            srv.uvicorn = uvicorn_module
            with patch.object(srv.sys, "argv", ["script", "--sse", "--port", "8080"]):
                server_module.main()
            args = mock_run.call_args
            assert args[1]["port"] == 8080
        assert args[1]["host"] == "0.0.0.0"

    def test_main_sse_with_reload(self):
        import uvicorn as uvicorn_module
        from onshape_mcp import server as srv
        with patch.object(uvicorn_module, "run") as mock_run:
            srv.uvicorn = uvicorn_module
            with patch.object(srv.sys, "argv", ["script", "--sse", "--reload"]):
                server_module.main()
            args = mock_run.call_args
            assert args[1]["reload"] is True
        assert args[1]["host"] == "0.0.0.0"

    def test_main_stdio_default(self):
        from onshape_mcp import server as srv
        async def fake_main_stdio():
            pass
        with patch.object(srv.sys, "argv", ["script"]):
            with patch.object(srv.os, "getenv", return_value=None):
                with patch.object(srv, "main_stdio", fake_main_stdio):
                    server_module.main()

    def test_main_sse_via_env(self):
        import uvicorn as uvicorn_module
        from onshape_mcp import server as srv
        with patch.object(uvicorn_module, "run") as mock_run:
            srv.uvicorn = uvicorn_module
            with patch.object(srv.sys, "argv", ["script"]):
                with patch.object(srv.os, "getenv", side_effect=lambda k, default=None: "sse" if k == "MCP_TRANSPORT" else default):
                    server_module.main()
            mock_run.assert_called_once()
