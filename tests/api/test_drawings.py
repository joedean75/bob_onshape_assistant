"""Unit tests for drawing support."""

import pytest
from unittest.mock import AsyncMock

from onshape_mcp.api.documents import DocumentManager


class TestDrawingSupport:
    """Test DocumentManager drawing operations."""

    @pytest.fixture
    def document_manager(self, onshape_client):
        """Provide a DocumentManager instance."""
        return DocumentManager(onshape_client)

    @pytest.mark.asyncio
    async def test_list_drawings_filters_non_drawings(
        self, document_manager, onshape_client, sample_document_ids
    ):
        """Test that list_drawings returns only DRAWING elements."""
        raw_elements = [
            {"id": "d1", "name": "Part1", "type": "Part Studio"},
            {"id": "d2", "name": "Asm1", "type": "Assembly"},
            {"id": "d3", "name": "Drawing1", "type": "DRAWING"},
            {"id": "d4", "name": "Drawing2", "type": "DRAWING"},
        ]
        onshape_client.get = AsyncMock(return_value=raw_elements)

        result = await document_manager.list_drawings(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
        )

        assert len(result) == 2
        assert result[0].name == "Drawing1"
        assert result[0].element_type == "DRAWING"
        assert result[1].name == "Drawing2"
        assert result[1].element_type == "DRAWING"

        # Verify correct endpoint
        call_args = onshape_client.get.call_args
        path = call_args[0][0]
        assert "/elements" in path

    @pytest.mark.asyncio
    async def test_list_drawings_empty(
        self, document_manager, onshape_client, sample_document_ids
    ):
        """Test list_drawings when no drawings exist."""
        raw_elements = [
            {"id": "e1", "name": "Part1", "type": "Part Studio"},
        ]
        onshape_client.get = AsyncMock(return_value=raw_elements)

        result = await document_manager.list_drawings(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
        )

        assert result == []

    @pytest.mark.asyncio
    async def test_get_drawing_views_success(
        self, document_manager, onshape_client, sample_document_ids
    ):
        """Test getting views from a drawing."""
        view_data = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
                {"name": "Top", "viewType": "TOP", "scale": "1:2"},
                {"name": "Section A-A", "viewType": "SECTION", "scale": "1:1"},
            ]
        }
        onshape_client.get = AsyncMock(return_value=view_data)

        result = await document_manager.get_drawing_views(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == view_data
        onshape_client.get.assert_called_once()

        call_args = onshape_client.get.call_args
        path = call_args[0][0]
        assert "/drawings/" in path
        assert "/views" in path
        assert sample_document_ids["element_id"] in path

    @pytest.mark.asyncio
    async def test_get_drawing_views_empty(
        self, document_manager, onshape_client, sample_document_ids
    ):
        """Test getting views from a drawing with no views."""
        view_data = {"views": []}
        onshape_client.get = AsyncMock(return_value=view_data)

        result = await document_manager.get_drawing_views(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["views"] == []
