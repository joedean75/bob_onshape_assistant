"""Unit tests for Multi-CAD import support."""

import pytest
import tempfile
import os
from unittest.mock import AsyncMock, Mock

from onshape_mcp.api.export import ExportManager


class TestImportSupport:
    """Test ExportManager import operations."""

    @pytest.fixture
    def export_manager(self, onshape_client):
        """Provide an ExportManager instance."""
        return ExportManager(onshape_client)

    @pytest.mark.asyncio
    async def test_upload_blob(self, export_manager, onshape_client, sample_document_ids):
        """Test uploading a file as a blob element."""
        expected_blob = {"id": "blob_123", "name": "test.step"}
        onshape_client.post_multipart = AsyncMock(return_value=expected_blob)

        with tempfile.NamedTemporaryFile(suffix=".step", delete=False) as tmp:
            tmp.write(b"STEP file content")
            tmp_path = tmp.name

        try:
            result = await export_manager.upload_blob(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                tmp_path,
            )
            assert result == expected_blob
            onshape_client.post_multipart.assert_called_once()

            call_args = onshape_client.post_multipart.call_args
            path = call_args[0][0]
            file_path = call_args[1].get("file_path") or call_args[0][1]
            assert "/blobelements/" in path
            assert sample_document_ids["document_id"] in path
            assert file_path == tmp_path
        finally:
            os.unlink(tmp_path)

    @pytest.mark.asyncio
    async def test_import_file(self, export_manager, onshape_client, sample_document_ids):
        """Test full import workflow: upload + translation."""
        blob_response = {"id": "blob_456"}
        translation_response = {"id": "trans_789", "requestState": "ACTIVE"}

        onshape_client.post_multipart = AsyncMock(return_value=blob_response)
        onshape_client.post = AsyncMock(return_value=translation_response)

        with tempfile.NamedTemporaryFile(suffix=".step", delete=False) as tmp:
            tmp.write(b"STEP file content")
            tmp_path = tmp.name

        try:
            result = await export_manager.import_file(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                tmp_path,
                "STEP",
            )

            assert result["id"] == "trans_789"
            assert result["requestState"] == "ACTIVE"

            # Verify upload was called
            onshape_client.post_multipart.assert_called_once()

            # Verify translation was created with correct data
            onshape_client.post.assert_called_once()
            call_args = onshape_client.post.call_args
            data = call_args[1].get("data") or call_args[1].get("kwargs", {}).get("data", {})
            assert data["blobElementId"] == "blob_456"
            assert data["formatName"] == "STEP"
            assert data["translate"] is True
        finally:
            os.unlink(tmp_path)

    @pytest.mark.asyncio
    async def test_import_file_unsupported_format(self, export_manager, sample_document_ids):
        """Test that unsupported formats raise ValueError."""
        with tempfile.NamedTemporaryFile(suffix=".xyz", delete=False) as tmp:
            tmp.write(b"unknown content")
            tmp_path = tmp.name

        try:
            with pytest.raises(ValueError, match="Unsupported import format"):
                await export_manager.import_file(
                    sample_document_ids["document_id"],
                    sample_document_ids["workspace_id"],
                    tmp_path,
                    "XYZ_FORMAT",
                )
        finally:
            os.unlink(tmp_path)

    @pytest.mark.asyncio
    async def test_import_file_with_destination(
        self, export_manager, onshape_client, sample_document_ids
    ):
        """Test import with an explicit destination element ID."""
        blob_response = {"id": "blob_999"}
        translation_response = {"id": "trans_111", "requestState": "ACTIVE"}

        onshape_client.post_multipart = AsyncMock(return_value=blob_response)
        onshape_client.post = AsyncMock(return_value=translation_response)

        with tempfile.NamedTemporaryFile(suffix=".igs", delete=False) as tmp:
            tmp.write(b"IGES file content")
            tmp_path = tmp.name

        try:
            await export_manager.import_file(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                tmp_path,
                "IGES",
                destination_element_id="dest_elem_123",
            )

            call_args = onshape_client.post.call_args
            data = call_args[1].get("data") or call_args[1].get("kwargs", {}).get("data", {})
            assert data["destinationElementId"] == "dest_elem_123"
        finally:
            os.unlink(tmp_path)
