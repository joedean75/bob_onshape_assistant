"""Onshape API client for REST API communication."""

import base64
import hashlib
import hmac
import os
import uuid
import httpx
from typing import Any, Dict, List, Optional
from pydantic import BaseModel
from loguru import logger


class OnshapeCredentials(BaseModel):
    """Onshape API credentials."""

    access_key: str
    secret_key: str
    base_url: str = "https://cad.onshape.com"


class OnshapeClient:
    """Client for interacting with Onshape REST API.

    Use as an async context manager to ensure proper cleanup:
        async with OnshapeClient(credentials) as client:
            result = await client.get("/api/v9/documents")
    """

    def __init__(self, credentials: OnshapeCredentials):
        """Initialize the Onshape client.

        Args:
            credentials: Onshape API credentials (access key and secret key)
        """
        self.credentials = credentials
        self.base_url = credentials.base_url
        self._client: Optional[httpx.AsyncClient] = None
        self._own_client = False

    async def __aenter__(self):
        """Async context manager entry."""
        self._client = httpx.AsyncClient(timeout=30.0)
        self._own_client = True
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit - ensures cleanup."""
        await self.close()
        return False

    def _ensure_client(self) -> httpx.AsyncClient:
        """Ensure HTTP client is initialized."""
        if self._client is None:
            # Create client if not using context manager (backwards compatibility)
            self._client = httpx.AsyncClient(timeout=30.0)
            self._own_client = True
        return self._client

    def _build_auth_headers(
        self,
        method: str,
        path: str,
        query: str = "",
        content_type: str = "",
    ) -> Dict[str, str]:
        """Generate Onshape API key authentication headers.

        Onshape uses HMAC-SHA256 request signing. The signature is computed
        from a lowercase string containing method, nonce, date, content-type,
        path, and query string.

        Args:
            method: HTTP method (GET, POST, etc.)
            path: URL path (e.g., "/api/v6/documents")
            query: Query string without leading "?" (e.g., "limit=1")
            content_type: Content-Type header value

        Returns:
            Dictionary with Authorization, Date, and On-Nonce headers
        """
        import datetime

        # RFC 1123 date, e.g. "Mon, 11 Apr 2016 20:08:56 GMT"
        auth_date = datetime.datetime.now(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")

        # Alphanumeric nonce, at least 16 chars, unique per request
        nonce = str(uuid.uuid4()).replace("-", "")[:25]

        # Build the signing string (ALL LOWERCASE)
        # method\n + nonce\n + date\n + content_type\n + path\n + query\n
        sign_string = f"{method}\n{nonce}\n{auth_date}\n{content_type}\n{path}\n{query}\n".lower()

        signature = base64.b64encode(
            hmac.new(self.credentials.secret_key.encode(), sign_string.encode(), hashlib.sha256).digest()
        ).decode()

        auth_header = f"On {self.credentials.access_key}:HmacSHA256:{signature}"

        return {
            "Authorization": auth_header,
            "Date": auth_date,
            "On-Nonce": nonce,
        }

    def _sanitize_for_logging(self, data: Any, max_length: int = 200) -> str:
        """Sanitize sensitive data for logging.

        Args:
            data: Data to sanitize
            max_length: Maximum length of output string

        Returns:
            Sanitized string safe for logging
        """
        if isinstance(data, dict):
            sanitized = {}
            for k, v in data.items():
                if k.lower() in {
                    "authorization",
                    "api_key",
                    "secret",
                    "password",
                    "token",
                    "access_key",
                    "secret_key",
                }:
                    sanitized[k] = "***REDACTED***"
                else:
                    sanitized[k] = v
            return str(sanitized)[:max_length]

        result = str(data)
        if len(result) > max_length:
            return result[:max_length] + "... (truncated)"
        return result

    def _build_query_string(self, params: Optional[Dict[str, Any]]) -> str:
        """Build a query string from params dict for signing.

        Args:
            params: Query parameters dictionary

        Returns:
            Query string without leading "?"
        """
        if not params:
            return ""
        # httpx encodes query params; we need the same encoding for the signature
        from urllib.parse import urlencode
        return urlencode(params, doseq=True)

    async def get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Make a GET request to Onshape API.

        Args:
            path: API endpoint path (e.g., "/api/v9/documents")
            params: Query parameters

        Returns:
            JSON response data
        """
        url = f"{self.base_url}{path}"
        query = self._build_query_string(params)
        auth_headers = self._build_auth_headers("GET", path, query=query)
        headers = {
            **auth_headers,
            "Accept": "application/json;charset=UTF-8; qs=0.09",
        }

        client = self._ensure_client()
        logger.debug(f"GET {url} with params: {self._sanitize_for_logging(params)}")
        response = await client.get(url, params=params, headers=headers)
        response.raise_for_status()
        result = response.json()
        logger.debug(f"GET {url} response: {self._sanitize_for_logging(result, max_length=500)}")
        return result  # type: ignore[no-any-return]

    async def post(
        self,
        path: str,
        data: Optional[Dict[str, Any] | List[Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Make a POST request to Onshape API.

        Args:
            path: API endpoint path
            data: JSON body data
            params: Query parameters

        Returns:
            JSON response data
        """
        url = f"{self.base_url}{path}"
        query = self._build_query_string(params)
        content_type = "application/json;charset=UTF-8; qs=0.09"
        auth_headers = self._build_auth_headers("POST", path, query=query, content_type=content_type)
        headers = {
            **auth_headers,
            "Accept": "application/json;charset=UTF-8; qs=0.09",
            "Content-Type": content_type,
        }

        client = self._ensure_client()
        logger.debug(f"POST {url} with params: {self._sanitize_for_logging(params)}")
        logger.debug(f"POST {url} data: {self._sanitize_for_logging(data, max_length=1000)}")
        response = await client.post(url, json=data, params=params, headers=headers)

        # Log error details if request failed
        if response.status_code >= 400:
            try:
                error_body = response.json()
                logger.error(
                    f"POST {url} failed with status {response.status_code}: {self._sanitize_for_logging(error_body)}"
                )
            except Exception:
                logger.error(
                    f"POST {url} failed with status {response.status_code}: {response.text[:500]}"
                )

        response.raise_for_status()
        if not response.content:
            logger.debug(f"POST {url} returned empty body (status {response.status_code})")
            return {}
        result = response.json()
        logger.debug(f"POST {url} response: {self._sanitize_for_logging(result, max_length=500)}")
        return result  # type: ignore[no-any-return]

    async def post_multipart(
        self,
        path: str,
        file_path: str,
        filename: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Upload a file via multipart POST to Onshape API.

        Args:
            path: API endpoint path
            file_path: Local path to the file to upload
            filename: Optional filename to use in the upload. Defaults to file_path basename.
            params: Query parameters

        Returns:
            JSON response data
        """
        import mimetypes

        if filename is None:
            filename = os.path.basename(file_path)

        url = f"{self.base_url}{path}"
        query = self._build_query_string(params)
        auth_headers = self._build_auth_headers("POST", path, query=query)
        headers = {
            **auth_headers,
            "Accept": "application/json;charset=UTF-8; qs=0.09",
        }

        # Guess content type from extension
        content_type, _ = mimetypes.guess_type(file_path)
        if content_type is None:
            content_type = "application/octet-stream"

        client = self._ensure_client()
        with open(file_path, "rb") as f:
            files = {"file": (filename, f, content_type)}
            logger.debug(f"POST multipart {url} file={file_path}")
            response = await client.post(url, files=files, params=params, headers=headers)

        if response.status_code >= 400:
            try:
                error_body = response.json()
                logger.error(
                    f"POST multipart {url} failed with status {response.status_code}: {self._sanitize_for_logging(error_body)}"
                )
            except Exception:
                logger.error(
                    f"POST multipart {url} failed with status {response.status_code}: {response.text[:500]}"
                )

        response.raise_for_status()
        if not response.content:
            return {}
        return response.json()  # type: ignore[no-any-return]  # type: ignore[no-any-return]

    async def delete(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Make a DELETE request to Onshape API.

        Args:
            path: API endpoint path
            params: Query parameters

        Returns:
            JSON response data
        """
        url = f"{self.base_url}{path}"
        query = self._build_query_string(params)
        auth_headers = self._build_auth_headers("DELETE", path, query=query)
        headers = {
            **auth_headers,
            "Accept": "application/json;charset=UTF-8; qs=0.09",
        }

        client = self._ensure_client()
        response = await client.delete(url, params=params, headers=headers)
        response.raise_for_status()
        if not response.content:
            return {}
        return response.json()  # type: ignore[no-any-return]

    async def close(self):
        """Close the HTTP client and clean up resources."""
        if self._client and self._own_client:
            await self._client.aclose()
            self._client = None
