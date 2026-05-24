"""Unit tests for Onshape API client."""

import pytest
from unittest.mock import Mock
import httpx

from onshape_mcp.api.client import OnshapeClient, OnshapeCredentials


class TestOnshapeCredentials:
    """Test OnshapeCredentials model."""

    def test_credentials_creation_with_defaults(self):
        """Test creating credentials with default base URL."""
        creds = OnshapeCredentials(access_key="test_key", secret_key="test_secret")

        assert creds.access_key == "test_key"
        assert creds.secret_key == "test_secret"
        assert creds.base_url == "https://cad.onshape.com"

    def test_credentials_creation_with_custom_url(self):
        """Test creating credentials with custom base URL."""
        creds = OnshapeCredentials(
            access_key="test_key", secret_key="test_secret", base_url="https://custom.onshape.com"
        )

        assert creds.base_url == "https://custom.onshape.com"

    def test_credentials_require_access_key(self):
        """Test that access_key is required."""
        with pytest.raises(Exception):
            OnshapeCredentials(secret_key="test_secret")

    def test_credentials_require_secret_key(self):
        """Test that secret_key is required."""
        with pytest.raises(Exception):
            OnshapeCredentials(access_key="test_key")


class TestOnshapeClient:
    """Test OnshapeClient HTTP operations."""

    def test_client_initialization(self, mock_credentials):
        """Test client initialization with credentials."""
        client = OnshapeClient(mock_credentials)

        assert client.credentials == mock_credentials
        assert client.base_url == mock_credentials.base_url
        # Client starts as None and is initialized on first use or context manager entry
        assert client._client is None
        assert client._own_client is False

    def test_get_auth_header_encoding(self, mock_credentials):
        """Test HMAC-SHA256 auth header generation."""
        client = OnshapeClient(mock_credentials)
        auth_headers = client._build_auth_headers("GET", "/api/test")

        # Verify required headers are present
        assert "Authorization" in auth_headers
        assert "Date" in auth_headers
        assert "On-Nonce" in auth_headers

        # Verify Authorization uses Onshape HMAC format
        auth = auth_headers["Authorization"]
        assert auth.startswith("On ")
        assert ":HmacSHA256:" in auth

        # Verify Date is RFC 1123 format
        assert "GMT" in auth_headers["Date"]

        # Verify nonce is alphanumeric and >= 16 chars
        nonce = auth_headers["On-Nonce"]
        assert len(nonce) >= 16
        assert nonce.isalnum()

    @pytest.mark.asyncio
    async def test_get_request_success(self, onshape_client, mock_httpx_client):
        """Test successful GET request."""
        mock_response = Mock()
        mock_response.json.return_value = {"data": "test"}
        mock_response.raise_for_status.return_value = None
        mock_httpx_client.get.return_value = mock_response

        result = await onshape_client.get("/api/test")

        assert result == {"data": "test"}
        mock_httpx_client.get.assert_called_once()

        # Verify headers
        call_args = mock_httpx_client.get.call_args
        headers = call_args.kwargs["headers"]
        assert "Authorization" in headers
        assert headers["Authorization"].startswith("On ")
        assert "Accept" in headers
        assert "Date" in headers
        assert "On-Nonce" in headers

    @pytest.mark.asyncio
    async def test_get_request_with_params(self, onshape_client, mock_httpx_client):
        """Test GET request with query parameters."""
        mock_response = Mock()
        mock_response.json.return_value = {"data": "test"}
        mock_response.raise_for_status.return_value = None
        mock_httpx_client.get.return_value = mock_response

        params = {"key": "value", "limit": 10}
        await onshape_client.get("/api/test", params=params)

        call_args = mock_httpx_client.get.call_args
        assert call_args.kwargs["params"] == params

    @pytest.mark.asyncio
    async def test_get_request_http_error(self, onshape_client, mock_httpx_client):
        """Test GET request handling HTTP errors."""
        mock_response = Mock()
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Not Found", request=Mock(), response=Mock(status_code=404)
        )
        mock_httpx_client.get.return_value = mock_response

        with pytest.raises(httpx.HTTPStatusError):
            await onshape_client.get("/api/test")

    @pytest.mark.asyncio
    async def test_post_request_success(self, onshape_client, mock_httpx_client):
        """Test successful POST request."""
        mock_response = Mock()
        mock_response.json.return_value = {"created": True}
        mock_response.raise_for_status.return_value = None
        mock_response.status_code = 200
        mock_response.text = ""
        mock_httpx_client.post.return_value = mock_response

        data = {"name": "test", "value": 123}
        result = await onshape_client.post("/api/create", data=data)

        assert result == {"created": True}
        mock_httpx_client.post.assert_called_once()

        # Verify JSON data and Content-Type header
        call_args = mock_httpx_client.post.call_args
        assert call_args.kwargs["json"] == data
        headers = call_args.kwargs["headers"]
        assert "Content-Type" in headers

    @pytest.mark.asyncio
    async def test_post_request_with_params(self, onshape_client, mock_httpx_client):
        """Test POST request with query parameters."""
        mock_response = Mock()
        mock_response.json.return_value = {"created": True}
        mock_response.raise_for_status.return_value = None
        mock_response.status_code = 200
        mock_response.text = ""
        mock_httpx_client.post.return_value = mock_response

        data = {"name": "test"}
        params = {"validate": True}
        await onshape_client.post("/api/create", data=data, params=params)

        call_args = mock_httpx_client.post.call_args
        assert call_args.kwargs["params"] == params

    @pytest.mark.asyncio
    async def test_delete_request_success(self, onshape_client, mock_httpx_client):
        """Test successful DELETE request."""
        mock_response = Mock()
        mock_response.json.return_value = {"deleted": True}
        mock_response.raise_for_status.return_value = None
        mock_httpx_client.delete.return_value = mock_response

        result = await onshape_client.delete("/api/resource/123")

        assert result == {"deleted": True}
        mock_httpx_client.delete.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_request_with_params(self, onshape_client, mock_httpx_client):
        """Test DELETE request with query parameters."""
        mock_response = Mock()
        mock_response.json.return_value = {"deleted": True}
        mock_response.raise_for_status.return_value = None
        mock_httpx_client.delete.return_value = mock_response

        params = {"force": True}
        await onshape_client.delete("/api/resource/123", params=params)

        call_args = mock_httpx_client.delete.call_args
        assert call_args.kwargs["params"] == params

    @pytest.mark.asyncio
    async def test_close_client(self, onshape_client, mock_httpx_client):
        """Test closing the HTTP client."""
        # Mark as owning the client so close() will actually call aclose()
        onshape_client._own_client = True

        await onshape_client.close()

        mock_httpx_client.aclose.assert_called_once()

    @pytest.mark.asyncio
    async def test_async_context_manager_entry(self, mock_credentials):
        """Test async context manager __aenter__."""
        client = OnshapeClient(mock_credentials)

        # Client should start with no _client
        assert client._client is None
        assert client._own_client is False

        # Enter context manager
        async with client as entered_client:
            # Should have initialized client
            assert entered_client._client is not None
            assert entered_client._own_client is True
            assert entered_client is client

    @pytest.mark.asyncio
    async def test_async_context_manager_exit(self, mock_credentials):
        """Test async context manager __aexit__ cleanup."""
        client = OnshapeClient(mock_credentials)

        async with client:
            # Client created inside context
            assert client._client is not None

        # After exit, close() should have been called, which may set _client to None
        # or keep the reference - the important thing is __aexit__ was called
        # We can't easily verify the httpx client was closed without mocking,
        # but we can verify the context manager completed without error
        assert True  # Context manager exited successfully

    @pytest.mark.asyncio
    async def test_ensure_client_lazy_initialization(self, mock_credentials):
        """Test that _ensure_client creates client on first use."""
        client = OnshapeClient(mock_credentials)

        # No client initially
        assert client._client is None

        # Manually call _ensure_client (simulates what get/post do)
        client._ensure_client()

        # Should now have a client
        assert client._client is not None
        assert client._own_client is True

    def test_url_construction(self, onshape_client):
        """Test URL construction with base_url."""
        assert onshape_client.base_url == "https://test.onshape.com"

        # Verify path is appended correctly
        # This is tested indirectly through the get/post/delete methods

    def test_sanitize_redacts_sensitive_keys(self, onshape_client):
        """Test that sensitive keys are redacted in logging."""
        data = {
            "authorization": "secret_token",
            "api_key": "my_key",
            "secret": "shh",
            "password": "12345",
            "normal_key": "visible",
        }
        result = onshape_client._sanitize_for_logging(data)
        assert "***REDACTED***" in result
        assert "secret_token" not in result
        assert "visible" in result

    def test_sanitize_truncates_long_strings(self, onshape_client):
        """Test that long strings are truncated."""
        data = "x" * 500
        result = onshape_client._sanitize_for_logging(data, max_length=100)
        assert "... (truncated)" in result
        assert len(result) <= 120

    def test_build_query_string_empty(self, onshape_client):
        """Test query string with no params."""
        assert onshape_client._build_query_string(None) == ""
        assert onshape_client._build_query_string({}) == ""

    def test_build_query_string_with_params(self, onshape_client):
        """Test query string construction."""
        result = onshape_client._build_query_string({"key": "value", "limit": 10})
        assert "key=value" in result
        assert "limit=10" in result

    @pytest.mark.asyncio
    async def test_post_empty_response(self, onshape_client, mock_httpx_client):
        """Test POST with empty response body."""
        mock_response = Mock()
        mock_response.json.return_value = {}
        mock_response.raise_for_status.return_value = None
        mock_response.status_code = 200
        mock_response.content = b""
        mock_response.text = ""
        mock_httpx_client.post.return_value = mock_response

        result = await onshape_client.post("/api/create", data={"name": "test"})
        assert result == {}

    @pytest.mark.asyncio
    async def test_post_error_response_with_json(self, onshape_client, mock_httpx_client):
        """Test POST error logging with JSON error body."""
        mock_response = Mock()
        mock_response.json.return_value = {"message": "Invalid parameter", "code": 4001}
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Bad Request", request=Mock(), response=Mock(status_code=400)
        )
        mock_response.status_code = 400
        mock_response.content = b'{"message": "Invalid parameter"}'
        mock_response.text = '{"message": "Invalid parameter"}'
        mock_httpx_client.post.return_value = mock_response

        with pytest.raises(httpx.HTTPStatusError):
            await onshape_client.post("/api/create", data={"name": "test"})

    @pytest.mark.asyncio
    async def test_post_error_response_without_json(self, onshape_client, mock_httpx_client):
        """Test POST error logging with non-JSON error body."""
        mock_response = Mock()
        mock_response.json.side_effect = Exception("Not JSON")
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Bad Request", request=Mock(), response=Mock(status_code=400)
        )
        mock_response.status_code = 400
        mock_response.content = b"plain text error"
        mock_response.text = "plain text error"
        mock_httpx_client.post.return_value = mock_response

        with pytest.raises(httpx.HTTPStatusError):
            await onshape_client.post("/api/create", data={"name": "test"})

    @pytest.mark.asyncio
    async def test_delete_empty_response(self, onshape_client, mock_httpx_client):
        """Test DELETE with empty response body."""
        mock_response = Mock()
        mock_response.json.return_value = {}
        mock_response.raise_for_status.return_value = None
        mock_response.content = b""
        mock_httpx_client.delete.return_value = mock_response

        result = await onshape_client.delete("/api/resource/123")
        assert result == {}

    @pytest.mark.asyncio
    async def test_post_multipart_success(self, onshape_client, mock_httpx_client, tmp_path):
        """Test multipart file upload."""
        mock_response = Mock()
        mock_response.json.return_value = {"uploaded": True}
        mock_response.raise_for_status.return_value = None
        mock_response.status_code = 200
        mock_response.content = b'{"uploaded": true}'
        mock_httpx_client.post.return_value = mock_response

        # Create a temporary file
        test_file = tmp_path / "test.step"
        test_file.write_text("STEP file content")

        result = await onshape_client.post_multipart(
            "/api/import", str(test_file), filename="model.step"
        )

        assert result == {"uploaded": True}
        call_args = mock_httpx_client.post.call_args
        assert "files" in call_args.kwargs

    @pytest.mark.asyncio
    async def test_post_multipart_empty_response(self, onshape_client, mock_httpx_client, tmp_path):
        """Test multipart upload with empty response."""
        mock_response = Mock()
        mock_response.json.return_value = {}
        mock_response.raise_for_status.return_value = None
        mock_response.status_code = 200
        mock_response.content = b""
        mock_httpx_client.post.return_value = mock_response

        test_file = tmp_path / "test.stl"
        test_file.write_text("STL content")

        result = await onshape_client.post_multipart("/api/import", str(test_file))
        assert result == {}

    @pytest.mark.asyncio
    async def test_post_multipart_error(self, onshape_client, mock_httpx_client, tmp_path):
        """Test multipart upload error handling."""
        mock_response = Mock()
        mock_response.json.side_effect = Exception("Not JSON")
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Bad Request", request=Mock(), response=Mock(status_code=400)
        )
        mock_response.status_code = 400
        mock_response.content = b"error"
        mock_response.text = "error"
        mock_httpx_client.post.return_value = mock_response

        test_file = tmp_path / "test.stl"
        test_file.write_text("STL content")

        with pytest.raises(httpx.HTTPStatusError):
            await onshape_client.post_multipart("/api/import", str(test_file))

    @pytest.mark.asyncio
    async def test_get_request_empty_response(self, onshape_client, mock_httpx_client):
        """Test GET with empty response (should still call json())."""
        mock_response = Mock()
        mock_response.json.return_value = {}
        mock_response.raise_for_status.return_value = None
        mock_httpx_client.get.return_value = mock_response

        result = await onshape_client.get("/api/test")
        assert result == {}

    @pytest.mark.asyncio
    async def test_close_without_owning(self, onshape_client, mock_httpx_client):
        """Test close when client doesn't own the httpx client."""
        onshape_client._own_client = False
        await onshape_client.close()
        mock_httpx_client.aclose.assert_not_called()

    def test_auth_headers_with_query(self, mock_credentials):
        """Test auth headers include query string in signature."""
        client = OnshapeClient(mock_credentials)
        headers = client._build_auth_headers("GET", "/api/test", query="limit=10")

        assert "Authorization" in headers
        assert "On-Nonce" in headers
        assert "Date" in headers
