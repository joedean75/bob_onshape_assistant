"""Unit tests for drawing support."""

import pytest
from unittest.mock import AsyncMock

from onshape_mcp.api.drawings import DrawingManager


class TestDrawingManager:
    """Test DrawingManager operations."""

    @pytest.fixture
    def drawing_manager(self, onshape_client):
        """Provide a DrawingManager instance."""
        return DrawingManager(onshape_client)

    @pytest.mark.asyncio
    async def test_get_drawing_views_success(
        self, drawing_manager, onshape_client, sample_document_ids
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

        result = await drawing_manager.get_drawing_views(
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
    async def test_get_drawing_sheets_success(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test getting sheets from a drawing."""
        sheet_data = {
            "sheets": [
                {"name": "Sheet1", "width": 0.297, "height": 0.21},
                {"name": "Sheet2", "width": 0.42, "height": 0.297},
            ]
        }
        onshape_client.get = AsyncMock(return_value=sheet_data)

        result = await drawing_manager.get_drawing_sheets(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == sheet_data
        call_args = onshape_client.get.call_args
        path = call_args[0][0]
        assert "/sheets" in path

    @pytest.mark.asyncio
    async def test_health_check_good_drawing(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test health check on a well-formed drawing."""
        views_data = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
                {"name": "Top", "viewType": "TOP", "scale": "1:1"},
                {"name": "Right", "viewType": "RIGHT", "scale": "1:1"},
                {"name": "Section A-A", "viewType": "SECTION", "scale": "1:1"},
                {"name": "Detail B", "viewType": "DETAIL", "scale": "2:1"},
            ]
        }
        sheets_data = {"sheets": [{"name": "Sheet1"}]}
        onshape_client.get = AsyncMock(side_effect=[views_data, sheets_data])

        result = await drawing_manager.health_check(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_views"] == 5
        assert result["total_sheets"] == 1
        assert result["health_score"] == 100
        assert len(result["issues"]) == 0
        assert len(result["warnings"]) == 0

    @pytest.mark.asyncio
    async def test_health_check_missing_views(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test health check flags missing orthographic views."""
        views_data = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
            ]
        }
        sheets_data = {"sheets": [{"name": "Sheet1"}]}
        onshape_client.get = AsyncMock(side_effect=[views_data, sheets_data])

        result = await drawing_manager.health_check(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["health_score"] < 100
        assert len(result["issues"]) >= 1
        assert any("orthographic" in i.lower() for i in result["issues"])

    @pytest.mark.asyncio
    async def test_health_check_too_many_scales(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test health check warns about inconsistent scales."""
        views_data = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
                {"name": "Top", "viewType": "TOP", "scale": "1:2"},
                {"name": "Right", "viewType": "RIGHT", "scale": "1:5"},
                {"name": "Back", "viewType": "BACK", "scale": "2:1"},
            ]
        }
        sheets_data = {"sheets": [{"name": "Sheet1"}]}
        onshape_client.get = AsyncMock(side_effect=[views_data, sheets_data])

        result = await drawing_manager.health_check(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert len(result["warnings"]) >= 1
        assert any("scale" in w.lower() for w in result["warnings"])

    @pytest.mark.asyncio
    async def test_health_check_no_sheets(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test health check flags missing sheets."""
        views_data = {"views": []}
        sheets_data = {"sheets": []}
        onshape_client.get = AsyncMock(side_effect=[views_data, sheets_data])

        result = await drawing_manager.health_check(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert len(result["issues"]) >= 1
        assert any("No sheets" in i for i in result["issues"])

    @pytest.mark.asyncio
    async def test_health_check_too_many_views_per_sheet(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test health check warns about cluttered sheets."""
        views_data = {
            "views": [{"name": f"V{i}", "viewType": "FRONT", "scale": "1:1"} for i in range(10)]
        }
        sheets_data = {"sheets": [{"name": "Sheet1"}]}
        onshape_client.get = AsyncMock(side_effect=[views_data, sheets_data])

        result = await drawing_manager.health_check(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert len(result["warnings"]) >= 1
        assert any("sheet" in w.lower() for w in result["warnings"])

    @pytest.mark.asyncio
    async def test_compare_drawings_identical(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test comparing two identical drawings."""
        views_data = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
                {"name": "Top", "viewType": "TOP", "scale": "1:2"},
            ]
        }
        onshape_client.get = AsyncMock(return_value=views_data)

        result = await drawing_manager.compare_drawings(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            "drawing_a",
            "drawing_b",
        )

        assert result["added_views"] == []
        assert result["removed_views"] == []
        assert result["modified_views"] == []
        assert result["total_a"] == 2
        assert result["total_b"] == 2

    @pytest.mark.asyncio
    async def test_compare_drawings_different(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test comparing two different drawings."""
        views_a = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
                {"name": "Top", "viewType": "TOP", "scale": "1:2"},
            ]
        }
        views_b = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
                {"name": "Top", "viewType": "TOP", "scale": "1:1"},  # changed scale
                {"name": "Right", "viewType": "RIGHT", "scale": "1:1"},  # added
            ]
        }
        onshape_client.get = AsyncMock(side_effect=[views_a, views_b])

        result = await drawing_manager.compare_drawings(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            "drawing_a",
            "drawing_b",
        )

        assert len(result["added_views"]) == 1
        assert result["added_views"][0]["name"] == "Right"
        assert len(result["removed_views"]) == 0
        assert len(result["modified_views"]) == 1
        assert result["modified_views"][0]["name"] == "Top"

    @pytest.mark.asyncio
    async def test_compare_drawings_type_change(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test comparing drawings where a view changes type."""
        views_a = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
            ]
        }
        views_b = {
            "views": [
                {"name": "Front", "viewType": "SECTION", "scale": "1:1"},
            ]
        }
        onshape_client.get = AsyncMock(side_effect=[views_a, views_b])

        result = await drawing_manager.compare_drawings(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            "drawing_a",
            "drawing_b",
        )

        assert len(result["modified_views"]) == 1
        assert "type: FRONT -> SECTION" in result["modified_views"][0]["changes"]

    @pytest.mark.asyncio
    async def test_health_check_unnamed_views(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test health check warns about unnamed views."""
        views_data = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
                {"name": "", "viewType": "TOP", "scale": "1:1"},
            ]
        }
        sheets_data = {"sheets": [{"name": "Sheet1"}]}
        onshape_client.get = AsyncMock(side_effect=[views_data, sheets_data])

        result = await drawing_manager.health_check(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert any("lack descriptive names" in w for w in result["warnings"])

    @pytest.mark.asyncio
    async def test_compare_drawings_removed_view(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test detecting removed views between drawings."""
        views_a = {
            "views": [
                {"name": "Front", "viewType": "FRONT", "scale": "1:1"},
                {"name": "Top", "viewType": "TOP", "scale": "1:2"},
            ]
        }
        views_b = {"views": [{"name": "Front", "viewType": "FRONT", "scale": "1:1"}]}
        onshape_client.get = AsyncMock(side_effect=[views_a, views_b])

        result = await drawing_manager.compare_drawings(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            "drawing_a",
            "drawing_b",
        )

        assert len(result["removed_views"]) == 1
        assert result["removed_views"][0]["name"] == "Top"

    @pytest.mark.asyncio
    async def test_extract_dimensions(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test dimension extraction from drawing views."""
        views_data = {
            "views": [
                {
                    "name": "Front",
                    "viewType": "FRONT",
                    "geometry": {
                        "edges": [
                            {"type": "LINE"},
                            {"type": "LINE"},
                            {"type": "CIRCLE"},
                        ]
                    },
                },
                {
                    "name": "Top",
                    "viewType": "TOP",
                    "geometry": {"edges": [{"type": "LINE"}]},
                },
            ]
        }
        onshape_client.get = AsyncMock(return_value=views_data)

        result = await drawing_manager.extract_dimensions(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["views_analyzed"] == 2
        assert len(result["dimension_summary"]) == 2
        front = result["dimension_summary"][0]
        assert front["view_name"] == "Front"
        assert front["linear_edges"] == 2
        assert front["circular_edges"] == 1
        assert front["suggested_dimensions"] == 3

    @pytest.mark.asyncio
    async def test_extract_dimensions_empty(
        self, drawing_manager, onshape_client, sample_document_ids
    ):
        """Test dimension extraction with no views."""
        views_data = {"views": []}
        onshape_client.get = AsyncMock(return_value=views_data)

        result = await drawing_manager.extract_dimensions(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["views_analyzed"] == 0
        assert result["dimension_summary"] == []
