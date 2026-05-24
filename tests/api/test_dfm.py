"""Unit tests for DFM (Design for Manufacturing) analysis."""

import pytest
from unittest.mock import AsyncMock

from onshape_mcp.api.dfm import DFMManager


class TestDFMManager:
    """Test DFMManager operations."""

    @pytest.fixture
    def dfm_manager(self, onshape_client):
        """Provide a DFMManager instance."""
        return DFMManager(onshape_client)

    @pytest.mark.asyncio
    async def test_eval_script_success(self, dfm_manager, onshape_client, sample_document_ids):
        """Test _eval_script with normal dict response."""
        expected = {"result": {"value": {"parts": []}}}
        onshape_client.post = AsyncMock(return_value=expected)

        result = await dfm_manager._eval_script(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "function(context is Context, queries) { return {}; }",
        )

        assert result == expected
        assert "/featurescript" in onshape_client.post.call_args[0][0]

    @pytest.mark.asyncio
    async def test_eval_script_none_response(self, dfm_manager, onshape_client, sample_document_ids):
        """Test _eval_script defends against None response."""
        onshape_client.post = AsyncMock(return_value=None)

        result = await dfm_manager._eval_script(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "script",
        )

        assert result == {}

    @pytest.mark.asyncio
    async def test_eval_script_string_response(self, dfm_manager, onshape_client, sample_document_ids):
        """Test _eval_script defends against string error response."""
        onshape_client.post = AsyncMock(return_value="FeatureScript error: syntax")

        result = await dfm_manager._eval_script(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "script",
        )

        assert result == {"error": "FeatureScript error: syntax"}

    @pytest.mark.asyncio
    async def test_check_wall_thickness_pass(self, dfm_manager, onshape_client, sample_document_ids):
        """Test wall thickness check when all parts pass."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "parts": [
                        {"partId": "p1", "averageThickness": 0.005, "volume": 1e-5, "surfaceArea": 0.002}
                    ]
                }
            }
        })

        result = await dfm_manager.check_wall_thickness(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            min_thickness=1.0,
        )

        assert result["check"] == "wall_thickness"
        assert result["pass"] is True
        assert len(result["issues"]) == 0
        assert result["parts"][0]["average_thickness_mm"] == 5.0

    @pytest.mark.asyncio
    async def test_check_wall_thickness_fail(self, dfm_manager, onshape_client, sample_document_ids):
        """Test wall thickness check when parts are too thin."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "parts": [
                        {"partId": "p1", "averageThickness": 0.0003, "volume": 1e-6, "surfaceArea": 0.003}
                    ]
                }
            }
        })

        result = await dfm_manager.check_wall_thickness(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            min_thickness=1.0,
        )

        assert result["pass"] is False
        assert len(result["issues"]) == 1
        assert result["issues"][0]["issue"] == "thin_wall"
        assert result["issues"][0]["severity"] == "error"

    @pytest.mark.asyncio
    async def test_check_wall_thickness_warning(self, dfm_manager, onshape_client, sample_document_ids):
        """Test wall thickness check with warning severity."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "parts": [
                        {"partId": "p1", "averageThickness": 0.0008, "volume": 1e-5, "surfaceArea": 0.012}
                    ]
                }
            }
        })

        result = await dfm_manager.check_wall_thickness(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            min_thickness=1.0,
        )

        assert result["pass"] is False
        assert result["issues"][0]["severity"] == "warning"

    @pytest.mark.asyncio
    async def test_check_draft_angles(self, dfm_manager, onshape_client, sample_document_ids):
        """Test draft angle check returns counts."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "parts": [
                        {"partId": "p1", "totalFaces": 12, "planarFaces": 6}
                    ]
                }
            }
        })

        result = await dfm_manager.check_draft_angles(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            min_draft_deg=1.0,
        )

        assert result["check"] == "draft_angles"
        assert result["pass"] is True
        assert result["parts"][0]["total_faces"] == 12

    @pytest.mark.asyncio
    async def test_check_undercuts_pass(self, dfm_manager, onshape_client, sample_document_ids):
        """Test undercut check when geometry is simple."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "parts": [
                        {"partId": "p1", "boundingBoxVolume": 1e-3, "solidVolume": 8e-4, "fillRatio": 0.8}
                    ]
                }
            }
        })

        result = await dfm_manager.check_undercuts(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["check"] == "undercuts"
        assert result["pass"] is True
        assert len(result["issues"]) == 0

    @pytest.mark.asyncio
    async def test_check_undercuts_fail(self, dfm_manager, onshape_client, sample_document_ids):
        """Test undercut check flags complex geometry."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "parts": [
                        {"partId": "p1", "boundingBoxVolume": 1e-3, "solidVolume": 1e-4, "fillRatio": 0.1}
                    ]
                }
            }
        })

        result = await dfm_manager.check_undercuts(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["pass"] is False
        assert len(result["issues"]) == 1
        assert result["issues"][0]["issue"] == "complex_geometry"

    @pytest.mark.asyncio
    async def test_check_hole_accessibility(self, dfm_manager, onshape_client, sample_document_ids):
        """Test hole accessibility check returns cylindrical face counts."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "parts": [
                        {"partId": "p1", "cylindricalFaces": 4}
                    ]
                }
            }
        })

        result = await dfm_manager.check_hole_accessibility(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            max_depth_diameter_ratio=4.0,
        )

        assert result["check"] == "hole_accessibility"
        assert result["pass"] is True
        assert result["parts"][0]["cylindrical_faces"] == 4

    @pytest.mark.asyncio
    async def test_check_overhangs_pass(self, dfm_manager, onshape_client, sample_document_ids):
        """Test overhang check when all faces are within limits."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "faces": [
                        {"partId": "p1", "area": 0.01, "normalX": 0, "normalY": 0, "normalZ": 1},
                        {"partId": "p1", "area": 0.01, "normalX": 0, "normalY": 0.5, "normalZ": 0.866},
                    ]
                }
            }
        })

        result = await dfm_manager.check_overhangs(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            max_overhang_deg=45.0,
        )

        assert result["check"] == "overhangs"
        assert result["pass"] is True
        assert result["faces_needing_support"] == 0
        assert result["faces_analyzed"] == 2

    @pytest.mark.asyncio
    async def test_check_overhangs_fail(self, dfm_manager, onshape_client, sample_document_ids):
        """Test overhang check flags steep faces."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "faces": [
                        {"partId": "p1", "area": 0.01, "normalX": 0, "normalY": 0, "normalZ": 1},
                        {"partId": "p1", "area": 0.01, "normalX": 0.9, "normalY": 0, "normalZ": 0.1},
                    ]
                }
            }
        })

        result = await dfm_manager.check_overhangs(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            max_overhang_deg=45.0,
        )

        assert result["pass"] is False
        assert result["faces_needing_support"] >= 1
        assert len(result["issues"]) >= 1
        assert "supports required" in result["issues"][0]["detail"]

    @pytest.mark.asyncio
    async def test_check_overhangs_error_response(self, dfm_manager, onshape_client, sample_document_ids):
        """Test overhang check handles FeatureScript error gracefully."""
        onshape_client.post = AsyncMock(return_value="FeatureScript evaluation failed")

        result = await dfm_manager.check_overhangs(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            max_overhang_deg=45.0,
        )

        assert result["check"] == "overhangs"
        assert result["pass"] is False
        assert len(result["issues"]) == 1
        assert result["issues"][0]["issue"] == "analysis_failed"

    @pytest.mark.asyncio
    async def test_check_overhangs_zero_normal(self, dfm_manager, onshape_client, sample_document_ids):
        """Test overhang check skips faces with zero-length normals."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "faces": [
                        {"partId": "p1", "area": 0.01, "normalX": 0, "normalY": 0, "normalZ": 0},
                    ]
                }
            }
        })

        result = await dfm_manager.check_overhangs(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            max_overhang_deg=45.0,
        )

        assert result["faces_analyzed"] == 0
        assert result["pass"] is True

    @pytest.mark.asyncio
    async def test_full_dfm_report(self, dfm_manager, onshape_client, sample_document_ids):
        """Test full DFM report aggregates all checks."""
        onshape_client.post = AsyncMock(return_value={
            "result": {
                "value": {
                    "parts": [
                        {"partId": "p1", "averageThickness": 0.005, "volume": 1e-5, "surfaceArea": 0.002},
                        {"partId": "p1", "totalFaces": 12, "planarFaces": 6},
                        {"partId": "p1", "boundingBoxVolume": 1e-3, "solidVolume": 8e-4, "fillRatio": 0.8},
                        {"partId": "p1", "cylindricalFaces": 4},
                        {"partId": "p1", "area": 0.01, "normalX": 0, "normalY": 0, "normalZ": 1},
                    ]
                }
            }
        })

        result = await dfm_manager.full_dfm_report(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert "overall_score" in result
        assert "rating" in result
        assert "checks" in result
        assert len(result["checks"]) == 5
        assert result["summary"]["total_issues"] >= 0
        assert result["recommendations"]

    @pytest.mark.asyncio
    async def test_full_dfm_report_with_issues(self, dfm_manager, onshape_client, sample_document_ids):
        """Test full DFM report scoring with issues present."""
        responses = [
            # wall_thickness - thin wall (warning)
            {"result": {"value": {"parts": [
                {"partId": "p1", "averageThickness": 0.0008, "volume": 1e-6, "surfaceArea": 0.012}
            ]}}},
            # draft_angles
            {"result": {"value": {"parts": [
                {"partId": "p1", "totalFaces": 12, "planarFaces": 6}
            ]}}},
            # undercuts - complex geometry (warning)
            {"result": {"value": {"parts": [
                {"partId": "p1", "boundingBoxVolume": 1e-3, "solidVolume": 1e-4, "fillRatio": 0.1}
            ]}}},
            # hole_accessibility
            {"result": {"value": {"parts": [
                {"partId": "p1", "cylindricalFaces": 4}
            ]}}},
            # overhangs - steep face (warning)
            {"result": {"value": {"faces": [
                {"partId": "p1", "area": 0.01, "normalX": 0.9, "normalY": 0, "normalZ": 0.1},
            ]}}},
        ]

        call_iter = iter(responses)
        onshape_client.post = AsyncMock(side_effect=lambda *args, **kwargs: next(call_iter))

        result = await dfm_manager.full_dfm_report(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["overall_score"] < 100
        assert result["summary"]["warnings"] > 0
        assert result["rating"] in ["good", "fair", "poor"]
