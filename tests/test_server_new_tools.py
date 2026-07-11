"""Tests for newer server tools not covered in test_server.py."""

import pytest
from unittest.mock import AsyncMock, patch, Mock
import httpx

from onshape_mcp.server import call_tool


class TestAnalyzeOverhangs:
    """Test analyze_overhangs tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.dfm_manager")
    async def test_success(self, mock_dfm):
        mock_dfm.check_overhangs = AsyncMock(
            return_value={
                "check": "overhangs",
                "max_overhang_degrees": 45,
                "faces_analyzed": 10,
                "faces_needing_support": 0,
                "pass": True,
                "issues": [],
                "note": "All good",
            }
        )

        result = await call_tool(
            "analyze_overhangs",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "maxOverhangDegrees": 45,
            },
        )

        text = result[0].text
        assert "Overhang Analysis" in text
        assert "10 faces" in text
        assert "All faces are within overhang limits" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.dfm_manager")
    async def test_with_issues(self, mock_dfm):
        mock_dfm.check_overhangs = AsyncMock(
            return_value={
                "check": "overhangs",
                "max_overhang_degrees": 45,
                "faces_analyzed": 10,
                "faces_needing_support": 2,
                "pass": False,
                "issues": [
                    {
                        "detail": "Face overhang angle 60.0° exceeds 45°",
                        "suggestion": "Add supports",
                    }
                ],
                "note": "Supports needed",
            }
        )

        result = await call_tool(
            "analyze_overhangs",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Overhang issues found" in text
        assert "60.0°" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.dfm_manager")
    async def test_error(self, mock_dfm):
        mock_dfm.check_overhangs = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "analyze_overhangs",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestCreateSketchOnGeometry:
    """Test create_sketch_on_geometry tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.create_sketch_on_geometry = AsyncMock(
            return_value={
                "feature": {"featureId": "sketch_geom_1"},
                "source_feature_id": "extrude_1",
                "face_query": "FACE_QUERY",
                "face_area": 0.05,
            }
        )

        result = await call_tool(
            "create_sketch_on_geometry",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "name": "Sketch on Face",
                "sourceFeatureId": "extrude_1",
                "sketchData": {"entities": [], "constraints": []},
            },
        )

        text = result[0].text
        assert "Sketch on Face" in text
        assert "extrude_1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.create_sketch_on_geometry = AsyncMock(side_effect=ValueError("No faces found"))

        result = await call_tool(
            "create_sketch_on_geometry",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "name": "Sketch",
                "sourceFeatureId": "missing",
                "sketchData": {},
            },
        )

        assert "Error" in result[0].text
        assert "No faces found" in result[0].text


class TestGroupFeatures:
    """Test group_features tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.group_features = AsyncMock(return_value={"feature": {"featureId": "group_1"}})

        result = await call_tool(
            "group_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "name": "My Group",
                "featureIds": ["f1", "f2", "f3"],
            },
        )

        text = result[0].text
        assert "My Group" in text
        assert "3 feature(s)" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.group_features = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "group_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "name": "Group",
                "featureIds": ["f1"],
            },
        )

        assert "Error" in result[0].text


class TestMakeFolder:
    """Test make_folder tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.create_project = AsyncMock(return_value={"id": "proj_123", "name": "My Folder"})

        result = await call_tool(
            "make_folder",
            {
                "name": "My Folder",
                "description": "A test folder",
            },
        )

        text = result[0].text
        assert "Created folder" in text
        assert "proj_123" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_http_error(self, mock_mgr):
        resp = Mock()
        resp.status_code = 403
        mock_mgr.create_project = AsyncMock(
            side_effect=httpx.HTTPStatusError("Forbidden", request=Mock(), response=resp)
        )

        result = await call_tool("make_folder", {"name": "My Folder"})
        assert "403" in result[0].text


class TestCleanDirectory:
    """Test clean_directory tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_dry_run(self, mock_mgr):
        from onshape_mcp.api.documents import DocumentInfo

        mock_doc = Mock(spec=DocumentInfo)
        mock_doc.name = "Test Doc"
        mock_doc.id = "doc_1"
        mock_mgr.list_documents_in_project = AsyncMock(return_value=[mock_doc])

        result = await call_tool(
            "clean_directory",
            {
                "projectId": "proj_123",
                "dryRun": True,
            },
        )

        text = result[0].text
        assert "[DRY RUN]" in text
        assert "Test Doc" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_delete(self, mock_mgr):
        from onshape_mcp.api.documents import DocumentInfo

        mock_doc = Mock(spec=DocumentInfo)
        mock_doc.name = "Old Doc"
        mock_doc.id = "doc_1"
        mock_mgr.list_documents_in_project = AsyncMock(return_value=[mock_doc])
        mock_mgr.delete_document = AsyncMock(return_value={"success": True})

        result = await call_tool(
            "clean_directory",
            {
                "projectId": "proj_123",
                "namePattern": "old",
            },
        )

        text = result[0].text
        assert "Deleted 1/1 document" in text
        mock_mgr.delete_document.assert_called_once_with("doc_1")

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_no_matches(self, mock_mgr):
        mock_mgr.list_documents_in_project = AsyncMock(return_value=[])

        result = await call_tool(
            "clean_directory",
            {
                "projectId": "proj_123",
                "namePattern": "nonexistent",
            },
        )

        assert "No documents found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_delete_project_too(self, mock_mgr):
        mock_mgr.list_documents_in_project = AsyncMock(return_value=[])
        mock_mgr.delete_project = AsyncMock(return_value={"success": True})

        result = await call_tool(
            "clean_directory",
            {
                "projectId": "proj_123",
                "deleteProject": True,
            },
        )

        assert "deleted" in result[0].text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.list_documents_in_project = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "clean_directory",
            {
                "projectId": "proj_123",
            },
        )

        assert "Error" in result[0].text


class TestAddFeatureFromPrompt:
    """Test add_feature_from_prompt tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_hole(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(
            return_value={
                "feature_type": "hole",
                "feature_id": "hole_1",
                "diameter": 10.0,
                "plane": "XY",
                "depth_type": "through",
            }
        )

        result = await call_tool(
            "add_feature_from_prompt",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "description": "Create a 10mm hole",
            },
        )

        text = result[0].text
        assert "Created hole feature" in text
        assert "Diameter: 10.0" in text
        assert "hole_1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_fillet(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(
            return_value={
                "feature_type": "fillet",
                "feature_id": "fillet_1",
                "radius": 2.0,
                "edges_count": 4,
            }
        )

        result = await call_tool(
            "add_feature_from_prompt",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "description": "Fillet edges",
            },
        )

        text = result[0].text
        assert "Created fillet feature" in text
        assert "Radius: 2.0" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_chamfer(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(
            return_value={
                "feature_type": "chamfer",
                "feature_id": "chamfer_1",
                "distance": 1.5,
                "edges_count": 2,
            }
        )

        result = await call_tool(
            "add_feature_from_prompt",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "description": "Chamfer edges",
            },
        )

        text = result[0].text
        assert "Created chamfer feature" in text
        assert "Distance: 1.5" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_extrude(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(
            return_value={
                "feature_type": "extrude",
                "feature_id": "extrude_1",
                "depth": 25.0,
                "sketch_feature_id": "sketch_1",
            }
        )

        result = await call_tool(
            "add_feature_from_prompt",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "description": "Extrude 25mm",
            },
        )

        text = result[0].text
        assert "Created extrude feature" in text
        assert "Depth: 25.0" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_value_error(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(side_effect=ValueError("Unsupported feature"))

        result = await call_tool(
            "add_feature_from_prompt",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "description": "Something weird",
            },
        )

        assert "Error: Unsupported feature" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_http_error(self, mock_mgr):
        resp = Mock()
        resp.status_code = 400
        mock_mgr.add_feature_from_prompt = AsyncMock(
            side_effect=httpx.HTTPStatusError("Bad request", request=Mock(), response=resp)
        )

        result = await call_tool(
            "add_feature_from_prompt",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "description": "Bad",
            },
        )

        assert "400" in result[0].text


class TestGetFeatureTree:
    """Test get_feature_tree tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_feature_tree = AsyncMock(
            return_value={
                "features": [
                    {
                        "name": "Sketch 1",
                        "typeName": "sketch",
                        "featureId": "f1",
                        "suppressed": False,
                    },
                    {
                        "name": "Extrude 1",
                        "typeName": "extrude",
                        "featureId": "f2",
                        "suppressed": False,
                    },
                ],
                "featureStates": {
                    "f1": {"featureStatus": "OK"},
                    "f2": {"featureStatus": "OK"},
                },
            }
        )

        result = await call_tool(
            "get_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Feature Tree" in text
        assert "Sketch 1" in text
        assert "Extrude 1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.get_feature_tree = AsyncMock(return_value={"features": [], "featureStates": {}})

        result = await call_tool(
            "get_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No features found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_feature_tree = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "get_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestEnhancedBom:
    """Test enhanced_bom tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.enhanced_bom = AsyncMock(
            return_value={
                "unique_parts": 2,
                "total_instances": 10,
                "bom": [
                    {"name": "Bracket", "quantity": 2, "material": "Aluminum", "mass_kg": 0.5},
                    {"name": "Bolt", "quantity": 8, "material": "Steel"},
                ],
            }
        )

        result = await call_tool(
            "enhanced_bom",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Enhanced BOM" in text
        assert "Bracket" in text
        assert "Bolt" in text
        assert "2" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.enhanced_bom = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "enhanced_bom",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestSaveMacro:
    """Test save_macro tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.save_macro = Mock(return_value="/path/to/macro.json")

        result = await call_tool(
            "save_macro",
            {
                "name": "Test Macro",
                "steps": [{"tool_name": "create_sketch", "arguments": {}}],
            },
        )

        text = result[0].text
        assert "Test Macro" in text
        assert "saved" in text.lower()
        mock_rec.save_macro.assert_called_once()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_no_steps_no_recording(self, mock_rec):
        mock_rec.is_recording = Mock(return_value=False)

        result = await call_tool(
            "save_macro",
            {
                "name": "Bad",
            },
        )

        assert "No recording in progress" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_error(self, mock_rec):
        mock_rec.save_macro = Mock(side_effect=Exception("Disk full"))

        result = await call_tool(
            "save_macro",
            {
                "name": "Test",
                "steps": [{"tool_name": "a", "arguments": {}}],
            },
        )

        assert "Error" in result[0].text


class TestListMacros:
    """Test list_macros tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.list_macros = Mock(
            return_value=[
                {
                    "name": "Macro 1",
                    "description": "Desc 1",
                    "step_count": 3,
                    "created_at": "2024-01-01",
                },
                {
                    "name": "Macro 2",
                    "description": "Desc 2",
                    "step_count": 5,
                    "created_at": "2024-01-02",
                },
            ]
        )

        result = await call_tool("list_macros", {})

        text = result[0].text
        assert "Macro 1" in text
        assert "Macro 2" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_empty(self, mock_rec):
        mock_rec.list_macros = Mock(return_value=[])

        result = await call_tool("list_macros", {})

        assert "No saved macros found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_error(self, mock_rec):
        mock_rec.list_macros = Mock(side_effect=Exception("Disk error"))

        result = await call_tool("list_macros", {})

        assert "Error" in result[0].text


class TestRunMacro:
    """Test run_macro tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.get_macro = Mock(
            return_value={
                "name": "Test",
                "steps": [{"tool_name": "create_sketch", "arguments": {"documentId": "d"}}],
            }
        )

        result = await call_tool("run_macro", {"name": "Test"})

        text = result[0].text
        assert "Test" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_not_found(self, mock_rec):
        mock_rec.get_macro = Mock(return_value=None)

        result = await call_tool("run_macro", {"name": "Missing"})

        assert "not found" in result[0].text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_error(self, mock_rec):
        mock_rec.get_macro = Mock(side_effect=Exception("Disk error"))

        result = await call_tool("run_macro", {"name": "Test"})

        assert "Error" in result[0].text


class TestDeleteMacro:
    """Test delete_macro tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.delete_macro = Mock(return_value=True)

        result = await call_tool("delete_macro", {"name": "Old"})

        assert "deleted" in result[0].text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_not_found(self, mock_rec):
        mock_rec.delete_macro = Mock(return_value=False)

        result = await call_tool("delete_macro", {"name": "Missing"})

        assert "not found" in result[0].text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_error(self, mock_rec):
        mock_rec.delete_macro = Mock(side_effect=Exception("Disk error"))

        result = await call_tool("delete_macro", {"name": "Old"})

        assert "Error" in result[0].text


class TestDfmCheck:
    """Test dfm_check tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.dfm_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.full_dfm_report = AsyncMock(
            return_value={
                "rating": "good",
                "overall_score": 85,
                "summary": {"errors": 0, "warnings": 2},
                "checks": {
                    "wall_thickness": {"pass": True},
                    "overhangs": {
                        "pass": False,
                        "issues": [
                            {
                                "detail": "Overhang too steep",
                                "suggestion": "Add supports",
                                "severity": "warning",
                            }
                        ],
                    },
                },
                "recommendations": ["Add support structures"],
            }
        )

        result = await call_tool(
            "dfm_check",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "DFM Report" in text
        assert "85" in text
        assert "Wall Thickness" in text
        assert "Overhangs" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.dfm_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.full_dfm_report = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "dfm_check",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestGetFeatureDetails:
    """Test get_feature_details tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_feature_details = AsyncMock(
            return_value={
                "name": "Extrude 1",
                "featureType": "extrude",
                "featureId": "f1",
                "parameters": [
                    {"parameterId": "depth", "value": 10.0},
                ],
            }
        )

        result = await call_tool(
            "get_feature_details",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
            },
        )

        text = result[0].text
        assert "Extrude 1" in text
        assert "extrude" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_feature_details = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "get_feature_details",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
            },
        )

        assert "Error" in result[0].text


class TestGetPartMetadata:
    """Test get_part_metadata tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_part_metadata = AsyncMock(
            return_value={
                "bodies": [
                    {
                        "id": "p1",
                        "name": "Bracket",
                        "material": {"name": "Aluminum 6061"},
                        "mass": [{"value": 0.5}],
                        "volume": [{"value": 0.0001}],
                        "density": [{"value": 2700}],
                    }
                ]
            }
        )

        result = await call_tool(
            "get_part_metadata",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Bracket" in text
        assert "Aluminum 6061" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.get_part_metadata = AsyncMock(return_value={"bodies": []})

        result = await call_tool(
            "get_part_metadata",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No parts found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_part_metadata = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "get_part_metadata",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestGetConfigurations:
    """Test get_configurations tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_configurations = AsyncMock(
            return_value={
                "configuration": "Length=10",
                "configurationParameters": [
                    {
                        "parameterId": "length",
                        "type": "LENGTH",
                        "name": "Length",
                        "options": [10, 20, 30],
                        "defaultValue": 10,
                    },
                ],
            }
        )

        result = await call_tool(
            "get_configurations",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Length" in text
        assert "length" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_configurations = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "get_configurations",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestSetConfiguration:
    """Test set_configuration tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.set_configuration = AsyncMock(
            return_value={
                "configuration": "Length=20",
            }
        )

        result = await call_tool(
            "set_configuration",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "configuration": "Length=20",
            },
        )

        text = result[0].text
        assert "Configuration set successfully" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.set_configuration = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "set_configuration",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "configuration": "",
            },
        )

        assert "Error" in result[0].text


class TestRenameFeature:
    """Test rename_feature tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.rename_feature = AsyncMock(
            return_value={
                "feature": {"featureId": "f1", "name": "New Name"},
            }
        )

        result = await call_tool(
            "rename_feature",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
                "newName": "New Name",
            },
        )

        text = result[0].text
        assert "New Name" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.rename_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "rename_feature",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
                "newName": "X",
            },
        )

        assert "Error" in result[0].text


class TestSuppressFeature:
    """Test suppress_feature tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.suppress_feature = AsyncMock(
            return_value={
                "feature": {"featureId": "f1", "suppressed": True},
            }
        )

        result = await call_tool(
            "suppress_feature",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
            },
        )

        text = result[0].text
        assert "suppressed" in text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.suppress_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "suppress_feature",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
            },
        )

        assert "Error" in result[0].text


class TestUnsuppressFeature:
    """Test unsuppress_feature tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.suppress_feature = AsyncMock(
            return_value={
                "feature": {"featureId": "f1", "suppressed": False},
            }
        )

        result = await call_tool(
            "unsuppress_feature",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
            },
        )

        text = result[0].text
        assert "Unsuppressed feature f1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.suppress_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "unsuppress_feature",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
            },
        )

        assert "Error" in result[0].text


class TestReorderFeatures:
    """Test reorder_features tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.reorder_features = AsyncMock(
            return_value={
                "features": [{"featureId": "f2"}, {"featureId": "f1"}],
            }
        )

        result = await call_tool(
            "reorder_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "orderedFeatureIds": ["f2", "f1"],
            },
        )

        text = result[0].text
        assert "reordered" in text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.reorder_features = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "reorder_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "orderedFeatureIds": ["f1"],
            },
        )

        assert "Error" in result[0].text


class TestDeleteFeature:
    """Test delete_feature tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.delete_feature = AsyncMock(return_value={"success": True})

        result = await call_tool(
            "delete_feature",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
            },
        )

        text = result[0].text
        assert "deleted" in text.lower() or "Deleted" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.delete_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "delete_feature",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
            },
        )

        assert "Error" in result[0].text


class TestExecuteFeaturescript:
    """Test execute_featurescript tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.execute_featurescript = AsyncMock(
            return_value={
                "feature": {"featureId": "fs_1"},
                "feature_name": "Custom Feature",
            }
        )

        result = await call_tool(
            "execute_featurescript",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featurescriptCode": "function(context) {}",
            },
        )

        text = result[0].text
        assert "Custom Feature" in text or "FeatureScript" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.execute_featurescript = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "execute_featurescript",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featurescriptCode": "bad",
            },
        )

        assert "Error" in result[0].text


class TestGetAuditLog:
    """Test get_audit_log tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.audit_logger")
    async def test_success(self, mock_audit):
        mock_audit.get_entries = Mock(
            return_value=[
                {
                    "timestamp": "2024-01-01",
                    "tool_name": "create_sketch",
                    "success": True,
                    "arguments": {"documentId": "d"},
                },
            ]
        )

        result = await call_tool("get_audit_log", {})

        text = result[0].text
        assert "create_sketch" in text
        assert "✓" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.audit_logger")
    async def test_empty(self, mock_audit):
        mock_audit.get_entries = Mock(return_value=[])

        result = await call_tool("get_audit_log", {})

        assert "No audit log entries found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.audit_logger")
    async def test_error(self, mock_audit):
        mock_audit.get_entries = Mock(side_effect=Exception("Disk error"))

        result = await call_tool("get_audit_log", {})

        assert "Error" in result[0].text


class TestClearAuditLog:
    """Test clear_audit_log tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.audit_logger")
    async def test_success(self, mock_audit):
        mock_audit.clear = Mock(return_value=None)

        result = await call_tool("clear_audit_log", {})

        text = result[0].text
        assert "cleared" in text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.audit_logger")
    async def test_error(self, mock_audit):
        mock_audit.clear = Mock(side_effect=Exception("Disk error"))

        result = await call_tool("clear_audit_log", {})

        assert "Error" in result[0].text


class TestStartRecording:
    """Test start_recording tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.start_recording = Mock(return_value=None)

        result = await call_tool("start_recording", {"name": "My Recording"})

        text = result[0].text
        assert "Started recording macro" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_already_recording(self, mock_rec):
        mock_rec.start_recording = Mock(side_effect=RuntimeError("Already recording"))

        result = await call_tool("start_recording", {"name": "My Recording"})

        assert "Already recording" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_error(self, mock_rec):
        mock_rec.start_recording = Mock(side_effect=Exception("Disk error"))

        result = await call_tool("start_recording", {"name": "My Recording"})

        assert "Error" in result[0].text


class TestStopRecording:
    """Test stop_recording tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.stop_recording = Mock(
            return_value={
                "name": "My Recording",
                "description": "A test",
                "step_count": 3,
                "steps": [{"tool_name": "create_sketch", "arguments": {"documentId": "d"}}],
            }
        )

        result = await call_tool("stop_recording", {})

        text = result[0].text
        assert "My Recording" in text
        assert "3" in text
        assert "create_sketch" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_not_recording(self, mock_rec):
        mock_rec.stop_recording = Mock(side_effect=RuntimeError("Not currently recording"))

        result = await call_tool("stop_recording", {})

        assert "Not currently recording" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_error(self, mock_rec):
        mock_rec.stop_recording = Mock(side_effect=Exception("Disk error"))

        result = await call_tool("stop_recording", {})

        assert "Error" in result[0].text


class TestListVersions:
    """Test list_versions tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.list_versions = AsyncMock(
            return_value=[
                {"id": "v1", "name": "Version 1", "description": "Initial"},
            ]
        )

        result = await call_tool("list_versions", {"documentId": "d"})

        text = result[0].text
        assert "Version 1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.list_versions = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("list_versions", {"documentId": "d"})

        assert "Error" in result[0].text


class TestCreateVersion:
    """Test create_version tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.create_version = AsyncMock(
            return_value={
                "id": "v2",
                "name": "Release 1.0",
            }
        )

        result = await call_tool(
            "create_version",
            {
                "documentId": "d",
                "workspaceId": "w",
                "name": "Release 1.0",
            },
        )

        text = result[0].text
        assert "Release 1.0" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.create_version = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_version",
            {
                "documentId": "d",
                "workspaceId": "w",
                "name": "Bad",
            },
        )

        assert "Error" in result[0].text


class TestGetBomAssembly:
    """Test get_bom tool handler for assemblies."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_bom = AsyncMock(
            return_value={
                "total_instances": 10,
                "unique_parts": 2,
                "bom": [
                    {"name": "Bracket", "quantity": 2, "part_id": "p1", "material": "Aluminum"},
                    {"name": "Bolt", "quantity": 8, "part_id": "p2"},
                ],
            }
        )

        result = await call_tool(
            "get_bom",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Bracket" in text
        assert "Bolt" in text
        assert "10" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_bom = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "get_bom",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestCheckAssemblyInterference:
    """Test check_assembly_interference tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.check_assembly_interference")
    async def test_success_no_interference(self, mock_check):
        from onshape_mcp.analysis.interference import InterferenceResult

        mock_check.return_value = InterferenceResult(
            total_instances=5, total_pairs_checked=10, overlaps=[], warnings=[]
        )

        result = await call_tool(
            "check_assembly_interference",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "No overlaps detected" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.check_assembly_interference")
    async def test_with_interference(self, mock_check):
        from onshape_mcp.analysis.interference import InterferenceResult, OverlapInfo

        mock_check.return_value = InterferenceResult(
            total_instances=5,
            total_pairs_checked=10,
            overlaps=[
                OverlapInfo(
                    instance_a_name="Part A",
                    instance_a_id="a1",
                    instance_b_name="Part B",
                    instance_b_id="b1",
                    overlap_x_inches=0.1,
                    overlap_y_inches=0.2,
                    overlap_z_inches=0.05,
                    overlap_volume_cubic_inches=0.01,
                )
            ],
            warnings=[],
        )

        result = await call_tool(
            "check_assembly_interference",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Part A" in text
        assert "Part B" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.check_assembly_interference")
    async def test_error(self, mock_check):
        mock_check.side_effect = Exception("API error")

        result = await call_tool(
            "check_assembly_interference",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.check_assembly_interference")
    async def test_http_error(self, mock_check):
        mock_check.side_effect = httpx.HTTPStatusError(
            "err",
            request=Mock(),
            response=Mock(status_code=500),
        )

        result = await call_tool(
            "check_assembly_interference",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "500" in result[0].text


class TestExportAssembly:
    """Test export_assembly tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.export_assembly = AsyncMock(
            return_value={
                "id": "t1",
                "requestState": "DONE",
            }
        )

        result = await call_tool(
            "export_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "format": "STEP",
            },
        )

        text = result[0].text
        assert "STEP" in text or "export" in text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.export_assembly = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=403),
            )
        )

        result = await call_tool(
            "export_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "format": "STEP",
            },
        )

        assert "403" in result[0].text


class TestImportFile:
    """Test import_file tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.import_file = AsyncMock(
            return_value={
                "id": "t1",
                "requestState": "DONE",
            }
        )

        result = await call_tool(
            "import_file",
            {
                "documentId": "d",
                "workspaceId": "w",
                "filePath": "/tmp/part.step",
                "format": "STEP",
            },
        )

        assert "t1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_value_error(self, mock_mgr):
        mock_mgr.import_file = AsyncMock(side_effect=ValueError("Bad format"))

        result = await call_tool(
            "import_file",
            {
                "documentId": "d",
                "workspaceId": "w",
                "filePath": "/tmp/part.step",
                "format": "STEP",
            },
        )

        assert "Bad format" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.import_file = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=400),
            )
        )

        result = await call_tool(
            "import_file",
            {
                "documentId": "d",
                "workspaceId": "w",
                "filePath": "/tmp/part.step",
                "format": "STEP",
            },
        )

        assert "400" in result[0].text


class TestGetTranslationStatus:
    """Test get_translation_status tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_done_with_url(self, mock_mgr):
        mock_mgr.get_translation_status = AsyncMock(
            return_value={
                "requestState": "DONE",
                "resultExternalDataIds": ["http://url"],
            }
        )

        result = await call_tool("get_translation_status", {"translationId": "t1"})
        assert "DONE" in result[0].text
        assert "http://url" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_failed(self, mock_mgr):
        mock_mgr.get_translation_status = AsyncMock(
            return_value={
                "requestState": "FAILED",
                "failureReason": "Bad geom",
            }
        )

        result = await call_tool("get_translation_status", {"translationId": "t1"})
        assert "FAILED" in result[0].text
        assert "Bad geom" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_in_progress(self, mock_mgr):
        mock_mgr.get_translation_status = AsyncMock(return_value={"requestState": "IN_PROGRESS"})

        result = await call_tool("get_translation_status", {"translationId": "t1"})
        assert "IN_PROGRESS" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.get_translation_status = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=404),
            )
        )

        result = await call_tool("get_translation_status", {"translationId": "t1"})
        assert "404" in result[0].text


class TestAnalyzeAssembly:
    """Test analyze_assembly tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.analyze_assembly = AsyncMock(
            return_value={
                "total_instances": 5,
                "total_mates": 4,
                "mate_type_summary": {"FASTENED": 3, "REVOLUTE": 1},
                "mated_count": 4,
                "unmated_count": 1,
                "unmated_parts": [{"name": "FloatingPart", "instance_id": "i1"}],
                "warnings": ["Check mate alignment"],
            }
        )

        result = await call_tool(
            "analyze_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "5" in text
        assert "FASTENED" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.analyze_assembly = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "analyze_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestDrawingHealthCheck:
    """Test drawing_health_check tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.health_check = AsyncMock(
            return_value={
                "health_score": 85,
                "total_views": 4,
                "total_sheets": 1,
                "view_types": ["ORTHOGRAPHIC", "DETAIL"],
                "issues": ["Missing section view"],
                "warnings": [],
                "info": ["All dimensions present"],
            }
        )

        result = await call_tool(
            "drawing_health_check",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "85" in text
        assert "Missing section view" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.health_check = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "drawing_health_check",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestGetDrawingViews:
    """Test get_drawing_views tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_drawing_views = AsyncMock(
            return_value={
                "views": [
                    {"name": "Front", "viewType": "ORTHOGRAPHIC", "scale": "1:1"},
                    {"name": "Detail A", "viewType": "DETAIL", "scale": "2:1"},
                ]
            }
        )

        result = await call_tool(
            "get_drawing_views",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Front" in text
        assert "Detail A" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.get_drawing_views = AsyncMock(return_value={"views": []})

        result = await call_tool(
            "get_drawing_views",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No views found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_drawing_views = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "get_drawing_views",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestCompareDrawings:
    """Test compare_drawings tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.compare_drawings = AsyncMock(
            return_value={
                "drawing_a": "Drawing A",
                "drawing_b": "Drawing B",
                "total_a": 3,
                "total_b": 4,
                "added_views": [{"name": "Top", "type": "ORTHOGRAPHIC"}],
                "removed_views": [],
                "modified_views": [],
            }
        )

        result = await call_tool(
            "compare_drawings",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementIdA": "e1",
                "elementIdB": "e2",
            },
        )

        text = result[0].text
        assert "Top" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.compare_drawings = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "compare_drawings",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementIdA": "e1",
                "elementIdB": "e2",
            },
        )

        assert "Error" in result[0].text


class TestExtractDrawingDimensions:
    """Test extract_drawing_dimensions tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.extract_dimensions = AsyncMock(
            return_value={
                "views_analyzed": 2,
                "dimension_summary": [
                    {
                        "view_name": "Front",
                        "view_type": "ORTHOGRAPHIC",
                        "linear_edges": 4,
                        "circular_edges": 0,
                        "suggested_dimensions": 4,
                    },
                ],
            }
        )

        result = await call_tool(
            "extract_drawing_dimensions",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Front" in text
        assert "2" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.extract_dimensions = AsyncMock(
            return_value={
                "views_analyzed": 0,
                "dimension_summary": [],
            }
        )

        result = await call_tool(
            "extract_drawing_dimensions",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "0" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.extract_dimensions = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "extract_drawing_dimensions",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestBomExportCsv:
    """Test bom_export_csv tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.bom_export_csv = AsyncMock(return_value="Part,Qty\nBracket,2\n")

        result = await call_tool(
            "bom_export_csv",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Bracket" in text or "CSV" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.bom_export_csv = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "bom_export_csv",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestGetBomWithMaterials:
    """Test get_bom_with_materials tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_bom_with_materials = AsyncMock(
            return_value={
                "unique_parts": 1,
                "total_instances": 2,
                "material_used": "Aluminum 7075",
                "total_mass_kg": 1.0,
                "total_cost_usd": 50.0,
                "bom": [
                    {
                        "name": "Bracket",
                        "quantity": 2,
                        "mass_kg": 1.0,
                        "total_cost_usd": 50.0,
                        "yield_strength_mpa": 570,
                    },
                ],
            }
        )

        result = await call_tool(
            "get_bom_with_materials",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Bracket" in text
        assert "Aluminum 7075" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_bom_with_materials = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "get_bom_with_materials",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestListDrawings:
    """Test list_drawings tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        from onshape_mcp.api.documents import ElementInfo

        mock_drawing = Mock(spec=ElementInfo)
        mock_drawing.name = "Drawing1"
        mock_drawing.id = "d1"
        mock_drawing.thumbnail = None
        mock_mgr.list_drawings = AsyncMock(return_value=[mock_drawing])

        result = await call_tool(
            "list_drawings",
            {
                "documentId": "d",
                "workspaceId": "w",
            },
        )

        assert "Drawing1" in result[0].text
        assert "d1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.list_drawings = AsyncMock(return_value=[])

        result = await call_tool(
            "list_drawings",
            {
                "documentId": "d",
                "workspaceId": "w",
            },
        )

        assert "No drawings found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.list_drawings = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "list_drawings",
            {
                "documentId": "d",
                "workspaceId": "w",
            },
        )

        assert "Error" in result[0].text


class TestUpdateFeatureParameters:
    """Test update_feature_parameters tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.update_feature_parameters = AsyncMock(return_value={"updated": True})

        result = await call_tool(
            "update_feature_parameters",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
                "parameterUpdates": {"depth": "10 mm"},
            },
        )

        assert "Updated parameters" in result[0].text
        assert "f1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.update_feature_parameters = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "update_feature_parameters",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "f1",
                "parameterUpdates": {},
            },
        )

        assert "Error" in result[0].text


class TestGetEdges:
    """Test get_edges tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.edge_query")
    async def test_success(self, mock_eq):
        mock_eq.get_edges = AsyncMock(return_value={"result": {"value": [{"id": "e1"}]}})

        result = await call_tool(
            "get_edges",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "1 edges" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.edge_query")
    async def test_error(self, mock_eq):
        mock_eq.get_edges = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "get_edges",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestOptimizeFeatureTree:
    """Test optimize_feature_tree tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.optimize_feature_tree = AsyncMock(
            return_value={
                "summary": {
                    "features_renamed": 2,
                    "features_suppressed": 1,
                    "redundant_candidates": 1,
                    "safe_to_merge": 1,
                    "variable_candidates": 0,
                },
                "recommendations": {
                    "redundant_features": [
                        {
                            "feature_a": {"name": "F1"},
                            "feature_b": {"name": "F2"},
                            "safe_to_merge": True,
                        },
                    ],
                    "extract_variables": [],
                },
            }
        )

        result = await call_tool(
            "optimize_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Feature Tree Optimization Report" in result[0].text
        assert "Renamed: 2" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.optimize_feature_tree = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "optimize_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestAnalyzeFeatureTree:
    """Test analyze_feature_tree tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.analyze_feature_tree = AsyncMock(
            return_value={
                "feature_count": 5,
                "score": 85,
                "feature_types": {"sketch": 2, "extrude": 1},
                "error_features": [],
                "suppressed_features": [],
                "redundant_pairs": [],
                "hardcoded_values": [],
                "parts_count": 1,
                "total_mass": 0.5,
                "variables_count": 1,
                "warnings": ["Looks healthy"],
            }
        )

        result = await call_tool(
            "analyze_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "85/100" in result[0].text
        assert "Looks healthy" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.analyze_feature_tree = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "analyze_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestFindRedundantFeatures:
    """Test find_redundant_features tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.find_redundant_features = AsyncMock(
            return_value={
                "total_candidates": 1,
                "safe_to_merge": 1,
                "candidates": [
                    {
                        "feature_a": {"name": "F1", "id": "f1"},
                        "feature_b": {"name": "F2", "id": "f2"},
                        "safe_to_merge": True,
                        "similarity": {"radius_match": True, "radius_a": 5, "radius_b": 5},
                        "downstream_references": [],
                    }
                ],
            }
        )

        result = await call_tool(
            "find_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "1 candidate(s) found" in result[0].text
        assert "F1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.find_redundant_features = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "find_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestMergeRedundantFeatures:
    """Test merge_redundant_features tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.merge_redundant_features = AsyncMock(
            return_value={
                "dry_run": False,
                "merged": [
                    {
                        "type": "fillet",
                        "feature_a": {"name": "F1"},
                        "feature_b": {"name": "F2"},
                    }
                ],
                "skipped": [],
                "errors": [],
            }
        )

        result = await call_tool(
            "merge_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "dryRun": False,
            },
        )

        assert "MERGE RESULTS" in result[0].text
        assert "F1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.merge_redundant_features = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "merge_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestUpdateSketch:
    """Test update_sketch tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.update_sketch = AsyncMock(return_value={"updated": True})

        result = await call_tool(
            "update_sketch",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "sk1",
                "entities": [],
                "constraints": [],
            },
        )

        assert "updated" in result[0].text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.update_sketch = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "update_sketch",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureId": "sk1",
            },
        )

        assert "Error" in result[0].text


class TestCleanupFeatureTree:
    """Test cleanup_feature_tree tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.cleanup_feature_tree = AsyncMock(
            return_value={
                "renamed": [{"old": "Fillet 1", "new": "Fillet (corner)", "id": "f1"}],
                "suppressed": [],
            }
        )

        result = await call_tool(
            "cleanup_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Renamed 1 feature(s)" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.cleanup_feature_tree = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "cleanup_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Error" in result[0].text


class TestExtractVariable:
    """Test extract_variable tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.extract_variable = AsyncMock(
            return_value={
                "variable": "myVar",
                "expression": "10 mm",
                "feature": "f1",
                "parameter": "depth",
            }
        )

        result = await call_tool(
            "extract_variable",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "variableName": "myVar",
                "variableExpression": "10 mm",
                "featureId": "f1",
                "parameterId": "depth",
            },
        )

        assert "Extracted variable 'myVar'" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.extract_variable = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "extract_variable",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "variableName": "myVar",
                "variableExpression": "10 mm",
                "featureId": "f1",
                "parameterId": "depth",
            },
        )

        assert "Error" in result[0].text


class TestCleanupFeatureTreeSuppressed:
    """Test cleanup_feature_tree suppressed branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_suppressed(self, mock_mgr):
        mock_mgr.cleanup_feature_tree = AsyncMock(
            return_value={
                "renamed": [],
                "suppressed": [{"name": "BadFillet", "id": "f1", "reason": "broken"}],
            }
        )

        result = await call_tool(
            "cleanup_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Suppressed 1 broken feature(s)" in result[0].text
        assert "BadFillet" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 404
        mock_mgr.cleanup_feature_tree = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool(
            "cleanup_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "404" in result[0].text


class TestFindRedundantFeaturesDetails:
    """Test find_redundant_features width/depth/downstream branches."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_width_match(self, mock_mgr):
        mock_mgr.find_redundant_features = AsyncMock(
            return_value={
                "total_candidates": 1,
                "safe_to_merge": 1,
                "candidates": [
                    {
                        "feature_a": {"name": "C1", "id": "c1"},
                        "feature_b": {"name": "C2", "id": "c2"},
                        "safe_to_merge": True,
                        "similarity": {
                            "width_match": True,
                            "width_a": 2,
                            "width_b": 2,
                            "chamfer_type_match": "equal",
                        },
                        "downstream_references": [],
                    }
                ],
            }
        )

        result = await call_tool(
            "find_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Same width" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_depth_match(self, mock_mgr):
        mock_mgr.find_redundant_features = AsyncMock(
            return_value={
                "total_candidates": 1,
                "safe_to_merge": 1,
                "candidates": [
                    {
                        "feature_a": {"name": "E1", "id": "e1"},
                        "feature_b": {"name": "E2", "id": "e2"},
                        "safe_to_merge": False,
                        "similarity": {"depth_match": True, "depth_a": 5, "depth_b": 5},
                        "downstream_references": ["f3"],
                    }
                ],
            }
        )

        result = await call_tool(
            "find_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Same depth" in result[0].text
        assert "Downstream refs: 1 feature(s)" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 500
        mock_mgr.find_redundant_features = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool(
            "find_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "500" in result[0].text


class TestMergeRedundantFeaturesDryRun:
    """Test merge_redundant_features dry_run branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_dry_run_with_candidates(self, mock_mgr):
        mock_mgr.merge_redundant_features = AsyncMock(
            return_value={
                "dry_run": True,
                "analysis": {
                    "total_candidates": 2,
                    "safe_to_merge": 1,
                    "candidates": [
                        {
                            "feature_a": {"name": "F1"},
                            "feature_b": {"name": "F2"},
                            "safe_to_merge": True,
                        },
                        {
                            "feature_a": {"name": "F3"},
                            "feature_b": {"name": "F4"},
                            "safe_to_merge": False,
                        },
                    ],
                },
            }
        )

        result = await call_tool(
            "merge_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "DRY RUN" in result[0].text
        assert "safe" in result[0].text
        assert "unsafe (downstream refs)" in result[0].text


class TestMergeRedundantFeaturesSkippedErrors:
    """Test merge_redundant_features skipped/errors branches."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_skipped_and_errors(self, mock_mgr):
        mock_mgr.merge_redundant_features = AsyncMock(
            return_value={
                "dry_run": False,
                "merged": [],
                "skipped": [{"reason": "unsafe"}],
                "errors": [{"error": "merge failed"}],
            }
        )

        result = await call_tool(
            "merge_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "dryRun": False,
            },
        )

        assert "unsafe" in result[0].text
        assert "merge failed" in result[0].text


class TestSearchDocuments:
    """Test search_documents tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_empty_results(self, mock_mgr):
        mock_mgr.search_documents = AsyncMock(return_value=[])

        result = await call_tool("search_documents", {"query": "gearbox"})

        assert "No documents found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        from onshape_mcp.api.documents import DocumentInfo

        doc = Mock(spec=DocumentInfo)
        doc.name = "Gearbox"
        doc.id = "d1"
        doc.modified_at = "2024-01-01"
        mock_mgr.search_documents = AsyncMock(return_value=[doc])

        result = await call_tool("search_documents", {"query": "gear"})

        assert "Gearbox" in result[0].text
        assert "d1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 401
        mock_mgr.search_documents = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool("search_documents", {"query": "gear"})

        assert "401" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_generic_error(self, mock_mgr):
        mock_mgr.search_documents = AsyncMock(side_effect=Exception("fail"))

        result = await call_tool("search_documents", {"query": "gear"})

        assert "fail" in result[0].text


class TestGetDocument:
    """Test get_document tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        from onshape_mcp.api.documents import DocumentInfo

        doc = Mock(spec=DocumentInfo)
        doc.name = "Doc1"
        doc.id = "d1"
        doc.created_at = "2024-01-01"
        doc.modified_at = "2024-02-01"
        doc.owner_name = "Alice"
        doc.owner_id = "u1"
        doc.public = True
        doc.description = "A test doc"
        mock_mgr.get_document = AsyncMock(return_value=doc)

        result = await call_tool("get_document", {"documentId": "d1"})

        assert "Doc1" in result[0].text
        assert "Alice" in result[0].text
        assert "A test doc" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_document = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_document", {"documentId": "d1"})

        assert "Error" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 404
        mock_mgr.get_document = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool("get_document", {"documentId": "d1"})

        assert "404" in result[0].text


class TestGetDocumentSummary:
    """Test get_document_summary tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        from onshape_mcp.api.documents import DocumentInfo, WorkspaceInfo, ElementInfo

        doc = Mock(spec=DocumentInfo)
        doc.name = "Doc1"
        doc.id = "d1"
        doc.modified_at = "2024-01-01"
        ws = Mock(spec=WorkspaceInfo)
        ws.name = "Main"
        ws.id = "w1"
        elem = Mock(spec=ElementInfo)
        elem.element_type = "PARTSTUDIO"
        mock_mgr.get_document_summary = AsyncMock(
            return_value={
                "document": doc,
                "workspaces": [ws],
                "workspace_details": [
                    {"workspace": ws, "elements": [elem]},
                ],
            }
        )

        result = await call_tool("get_document_summary", {"documentId": "d1"})

        assert "Doc1" in result[0].text
        assert "PARTSTUDIO: 1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_document_summary = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_document_summary", {"documentId": "d1"})

        assert "Error" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 500
        mock_mgr.get_document_summary = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool("get_document_summary", {"documentId": "d1"})

        assert "500" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_empty_elements(self, mock_mgr):
        from onshape_mcp.api.documents import DocumentInfo, WorkspaceInfo

        doc = Mock(spec=DocumentInfo)
        doc.name = "Doc1"
        doc.id = "d1"
        doc.modified_at = "2024-01-01"
        ws = Mock(spec=WorkspaceInfo)
        ws.name = "Main"
        ws.id = "w1"
        mock_mgr.get_document_summary = AsyncMock(
            return_value={
                "document": doc,
                "workspaces": [ws],
                "workspace_details": [
                    {"workspace": ws, "elements": []},
                ],
            }
        )

        result = await call_tool("get_document_summary", {"documentId": "d1"})

        assert "Doc1" in result[0].text
        assert "Elements: 0" in result[0].text


class TestListDocumentsHttpError:
    """Test list_documents HTTPStatusError branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 403
        mock_mgr.list_documents = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool("list_documents", {})

        assert "403" in result[0].text


class TestCreateAssembly:
    """Test create_assembly tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.create_assembly = AsyncMock(return_value={"id": "a1"})

        result = await call_tool(
            "create_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "name": "MyAsm",
            },
        )

        assert "MyAsm" in result[0].text
        assert "a1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.create_assembly = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "name": "MyAsm",
            },
        )

        assert "Error" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 500
        mock_mgr.create_assembly = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool(
            "create_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "name": "MyAsm",
            },
        )

        assert "500" in result[0].text


class TestAddAssemblyInstance:
    """Test add_assembly_instance tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.add_instance = AsyncMock(return_value={"id": "i1", "name": "Part1"})

        result = await call_tool(
            "add_assembly_instance",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "partStudioElementId": "ps1",
            },
        )

        assert "Part1" in result[0].text
        assert "i1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_instance = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "add_assembly_instance",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "partStudioElementId": "ps1",
            },
        )

        assert "Error" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 400
        mock_mgr.add_instance = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool(
            "add_assembly_instance",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "partStudioElementId": "ps1",
            },
        )

        assert "400" in result[0].text


class TestTransformInstance:
    """Test transform_instance tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.transform_occurrences = AsyncMock(return_value=None)

        result = await call_tool(
            "transform_instance",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "instanceId": "i1",
                "translateX": 10,
            },
        )

        assert "Transformed instance i1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.transform_occurrences = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "transform_instance",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "instanceId": "i1",
            },
        )

        assert "Error" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 403
        mock_mgr.transform_occurrences = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool(
            "transform_instance",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "instanceId": "i1",
            },
        )

        assert "403" in result[0].text


class TestCreateSliderMate:
    """Test create_slider_mate tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_slider_mate",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "firstInstanceId": "i1",
                "secondInstanceId": "i2",
                "firstFaceId": "f1",
                "secondFaceId": "f2",
            },
        )

        assert "Error" in result[0].text


class TestCreateCylindricalMate:
    """Test create_cylindrical_mate tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_cylindrical_mate",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "firstInstanceId": "i1",
                "secondInstanceId": "i2",
                "firstFaceId": "f1",
                "secondFaceId": "f2",
            },
        )

        assert "Error" in result[0].text


class TestCreateChamfer:
    """Test create_chamfer tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "c1"}})

        result = await call_tool(
            "create_chamfer",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "edgeIds": ["e1", "e2"],
                "distance": 0.1,
            },
        )

        assert "Created chamfer" in result[0].text
        assert "c1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_chamfer",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "edgeIds": ["e1"],
                "distance": 0.1,
            },
        )

        assert "Error" in result[0].text


class TestCreateRevolve:
    """Test create_revolve tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "r1"}})

        result = await call_tool(
            "create_revolve",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "sketchFeatureId": "sk1",
            },
        )

        assert "Created revolve" in result[0].text
        assert "r1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_revolve",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "sketchFeatureId": "sk1",
            },
        )

        assert "Error" in result[0].text


class TestCreateLinearPattern:
    """Test create_linear_pattern tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "p1"}})

        result = await call_tool(
            "create_linear_pattern",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureIds": ["f1"],
                "distance": 10,
            },
        )

        assert "Created linear pattern" in result[0].text
        assert "p1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_linear_pattern",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureIds": ["f1"],
                "distance": 10,
            },
        )

        assert "Error" in result[0].text


class TestCreateCircularPattern:
    """Test create_circular_pattern tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "p1"}})

        result = await call_tool(
            "create_circular_pattern",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureIds": ["f1"],
                "count": 4,
            },
        )

        assert "Created circular pattern" in result[0].text
        assert "p1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_circular_pattern",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "featureIds": ["f1"],
                "count": 4,
            },
        )

        assert "Error" in result[0].text


class TestCreateBoolean:
    """Test create_boolean tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "b1"}})

        result = await call_tool(
            "create_boolean",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "booleanType": "UNION",
                "toolBodyIds": ["tb1"],
            },
        )

        assert "Created boolean" in result[0].text
        assert "b1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_boolean",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "booleanType": "UNION",
                "toolBodyIds": ["tb1"],
            },
        )

        assert "Error" in result[0].text


class TestCreateMateConnector:
    """Test create_mate_connector tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "mc1"}})

        result = await call_tool(
            "create_mate_connector",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "faceId": "f1",
                "instanceId": "i1",
            },
        )

        assert "Created mate connector" in result[0].text
        assert "mc1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_mate_connector",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "faceId": "f1",
                "instanceId": "i1",
            },
        )

        assert "Error" in result[0].text


class TestCreateSketchCircle:
    """Test create_sketch_circle tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_plane_id = AsyncMock(return_value="front_id")
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "sk1"}})

        result = await call_tool(
            "create_sketch_circle",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "centerX": 0,
                "centerY": 0,
                "radius": 5,
            },
        )

        assert "Created sketch" in result[0].text
        assert "sk1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_plane_id = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_sketch_circle",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "centerX": 0,
                "centerY": 0,
                "radius": 5,
            },
        )

        assert "Error" in result[0].text


class TestOptimizeFeatureTreeHttpError:
    """Test optimize_feature_tree HTTPStatusError branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 400
        mock_mgr.optimize_feature_tree = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool(
            "optimize_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "400" in result[0].text


class TestCreateRevoluteMate:
    """Test create_revolute_mate tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool(
            "create_revolute_mate",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "firstInstanceId": "i1",
                "secondInstanceId": "i2",
                "firstFaceId": "f1",
                "secondFaceId": "f2",
            },
        )

        assert "Error" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 500
        mock_mgr.add_feature = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool(
            "create_revolute_mate",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "firstInstanceId": "i1",
                "secondInstanceId": "i2",
                "firstFaceId": "f1",
                "secondFaceId": "f2",
            },
        )

        assert "500" in result[0].text


class TestExtractVariableHttpError:
    """Test extract_variable HTTPStatusError branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_http_error(self, mock_mgr):
        import httpx

        resp = Mock()
        resp.status_code = 403
        mock_mgr.extract_variable = AsyncMock(
            side_effect=httpx.HTTPStatusError("err", request=Mock(), response=resp)
        )

        result = await call_tool(
            "extract_variable",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "variableName": "v",
                "variableExpression": "1",
                "featureId": "f1",
                "parameterId": "p",
            },
        )

        assert "403" in result[0].text


class TestCleanupFeatureTreeNoChanges:
    """Test cleanup_feature_tree 'no changes needed' branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_no_changes(self, mock_mgr):
        mock_mgr.cleanup_feature_tree = AsyncMock(
            return_value={
                "renamed": [],
                "suppressed": [],
            }
        )

        result = await call_tool(
            "cleanup_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No changes needed" in result[0].text


class TestFindRedundantFeaturesEmpty:
    """Test find_redundant_features 'no candidates' branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_no_candidates(self, mock_mgr):
        mock_mgr.find_redundant_features = AsyncMock(
            return_value={
                "total_candidates": 0,
                "safe_to_merge": 0,
                "candidates": [],
            }
        )

        result = await call_tool(
            "find_redundant_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No redundant features detected" in result[0].text


class TestOptimizeFeatureTreeBranches:
    """Test optimize_feature_tree remaining branches."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_well_optimized(self, mock_mgr):
        mock_mgr.optimize_feature_tree = AsyncMock(
            return_value={
                "summary": {
                    "features_renamed": 0,
                    "features_suppressed": 0,
                    "redundant_candidates": 0,
                    "safe_to_merge": 0,
                    "variable_candidates": 0,
                },
                "recommendations": {
                    "redundant_features": [],
                    "extract_variables": [],
                },
            }
        )

        result = await call_tool(
            "optimize_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "well-optimized" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_variable_candidates(self, mock_mgr):
        mock_mgr.optimize_feature_tree = AsyncMock(
            return_value={
                "summary": {
                    "features_renamed": 0,
                    "features_suppressed": 0,
                    "redundant_candidates": 0,
                    "safe_to_merge": 0,
                    "variable_candidates": 2,
                },
                "recommendations": {
                    "redundant_features": [],
                    "extract_variables": [
                        {
                            "expression": "10 mm",
                            "count": 3,
                            "occurrences": [
                                {"feature_name": "F1", "parameter_id": "depth"},
                                {"feature_name": "F2", "parameter_id": "depth"},
                                {"feature_name": "F3", "parameter_id": "depth"},
                                {"feature_name": "F4", "parameter_id": "depth"},
                            ],
                        },
                    ],
                },
            }
        )

        result = await call_tool(
            "optimize_feature_tree",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "10 mm" in result[0].text
        assert "1 more" in result[0].text


class TestGetBodyDetails:
    """Test get_body_details tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_enriched_rectangular_body(self, mock_mgr):
        # 6 planar faces forming a unit cube
        mock_mgr.get_body_details = AsyncMock(
            return_value={
                "bodies": [
                    {
                        "id": "body1",
                        "type": "solid",
                        "faces": [
                            {
                                "id": "f1",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": -1, "y": 0, "z": 0},
                                    "origin": {"x": -0.5, "y": 0, "z": 0},
                                },
                            },
                            {
                                "id": "f2",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 1, "y": 0, "z": 0},
                                    "origin": {"x": 0.5, "y": 0, "z": 0},
                                },
                            },
                            {
                                "id": "f3",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": -1, "z": 0},
                                    "origin": {"x": 0, "y": -0.5, "z": 0},
                                },
                            },
                            {
                                "id": "f4",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": 1, "z": 0},
                                    "origin": {"x": 0, "y": 0.5, "z": 0},
                                },
                            },
                            {
                                "id": "f5",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": 0, "z": -1},
                                    "origin": {"x": 0, "y": 0, "z": -0.5},
                                },
                            },
                            {
                                "id": "f6",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": 0, "z": 1},
                                    "origin": {"x": 0, "y": 0, "z": 0.5},
                                },
                            },
                        ],
                    }
                ],
            }
        )

        result = await call_tool(
            "get_body_details",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Body Details" in text
        assert "body1" in text
        assert "Bounding box" in text
        assert "Face" in text
        assert "MC axes" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_non_rectangular_body(self, mock_mgr):
        mock_mgr.get_body_details = AsyncMock(
            return_value={
                "bodies": [
                    {
                        "id": "body2",
                        "type": "solid",
                        "faces": [
                            {
                                "id": "f1",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": 0, "z": 1},
                                    "origin": {"x": 0, "y": 0, "z": 0},
                                },
                            },
                            {"id": "f2", "surface": {"type": "cylinder", "radius": 0.01}},
                        ],
                    }
                ],
            }
        )

        result = await call_tool(
            "get_body_details",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "body2" in text
        assert "cylinder" in text
        assert "radius=" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_empty_bodies(self, mock_mgr):
        mock_mgr.get_body_details = AsyncMock(return_value={"bodies": []})

        result = await call_tool(
            "get_body_details",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No bodies found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.get_body_details = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=500),
            )
        )

        result = await call_tool(
            "get_body_details",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "500" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_generic_error(self, mock_mgr):
        mock_mgr.get_body_details = AsyncMock(side_effect=ValueError("bad"))

        result = await call_tool(
            "get_body_details",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "bad" in result[0].text


class TestGetAssemblyFeatures:
    """Test get_assembly_features tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success_with_mate(self, mock_mgr):
        mock_mgr.get_features = AsyncMock(
            return_value={
                "features": [
                    {
                        "typeName": "mate",
                        "featureId": "m1",
                        "name": "Mate1",
                        "parameters": [{"parameterId": "mateType", "value": "REVOLUTE"}],
                    },
                    {"typeName": "mateConnector", "featureId": "mc1", "name": "MC1"},
                ],
                "featureStates": {"m1": {"featureStatus": "OK"}, "mc1": {"featureStatus": "OK"}},
            }
        )

        result = await call_tool(
            "get_assembly_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Mate1" in text
        assert "REVOLUTE" in text
        assert "MC1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_empty_features(self, mock_mgr):
        mock_mgr.get_features = AsyncMock(return_value={"features": [], "featureStates": {}})

        result = await call_tool(
            "get_assembly_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No features found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.get_features = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=404),
            )
        )

        result = await call_tool(
            "get_assembly_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "404" in result[0].text


class TestFindPartStudios:
    """Test find_part_studios tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success_with_pattern(self, mock_mgr):
        from onshape_mcp.api.documents import ElementInfo

        mock_mgr.find_part_studios = AsyncMock(
            return_value=[
                ElementInfo(id="e1", name="Bracket PS", element_type="PARTSTUDIO"),
            ]
        )

        result = await call_tool(
            "find_part_studios",
            {
                "documentId": "d",
                "workspaceId": "w",
                "namePattern": "bracket",
            },
        )

        text = result[0].text
        assert "Bracket PS" in text
        assert "bracket" in text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_empty_no_pattern(self, mock_mgr):
        mock_mgr.find_part_studios = AsyncMock(return_value=[])

        result = await call_tool(
            "find_part_studios",
            {
                "documentId": "d",
                "workspaceId": "w",
            },
        )

        assert "No Part Studios found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.find_part_studios = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=404),
            )
        )

        result = await call_tool(
            "find_part_studios",
            {
                "documentId": "d",
                "workspaceId": "w",
            },
        )

        assert "404" in result[0].text


class TestGetParts:
    """Test get_parts tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success_with_all_fields(self, mock_mgr):
        mock_mgr.get_parts = AsyncMock(
            return_value=[
                {"name": "PartA", "partId": "p1", "bodyType": "solid", "state": "ACTIVE"},
            ]
        )

        result = await call_tool(
            "get_parts",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "PartA" in text
        assert "p1" in text
        assert "solid" in text
        assert "ACTIVE" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.get_parts = AsyncMock(return_value=[])

        result = await call_tool(
            "get_parts",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No parts found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.get_parts = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=500),
            )
        )

        result = await call_tool(
            "get_parts",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "500" in result[0].text


class TestGetElements:
    """Test get_elements tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success_with_type_filter(self, mock_mgr):
        from onshape_mcp.api.documents import ElementInfo

        mock_mgr.get_elements = AsyncMock(
            return_value=[
                ElementInfo(
                    id="e1", name="PS1", element_type="PARTSTUDIO", data_type="onshape/partstudio"
                ),
            ]
        )

        result = await call_tool(
            "get_elements",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementType": "PARTSTUDIO",
            },
        )

        text = result[0].text
        assert "PS1" in text
        assert "onshape/partstudio" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_empty_with_type_filter(self, mock_mgr):
        mock_mgr.get_elements = AsyncMock(return_value=[])

        result = await call_tool(
            "get_elements",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementType": "ASSEMBLY",
            },
        )

        assert "No elements found" in result[0].text
        assert "ASSEMBLY" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.get_elements = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=403),
            )
        )

        result = await call_tool(
            "get_elements",
            {
                "documentId": "d",
                "workspaceId": "w",
            },
        )

        assert "403" in result[0].text


class TestCreateDocument:
    """Test create_document tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        from datetime import datetime, timezone
        from onshape_mcp.api.documents import DocumentInfo

        mock_mgr.create_document = AsyncMock(
            return_value=DocumentInfo(
                id="doc1",
                name="NewDoc",
                createdAt=datetime.now(timezone.utc),
                modifiedAt=datetime.now(timezone.utc),
                ownerId="u1",
            )
        )

        result = await call_tool("create_document", {"name": "NewDoc"})

        assert "NewDoc" in result[0].text
        assert "doc1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.create_document = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=401),
            )
        )

        result = await call_tool("create_document", {"name": "NewDoc"})

        assert "401" in result[0].text


class TestCreatePartStudio:
    """Test create_part_studio tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.create_part_studio = AsyncMock(return_value={"id": "ps1"})

        result = await call_tool(
            "create_part_studio",
            {
                "documentId": "d",
                "workspaceId": "w",
                "name": "MyPS",
            },
        )

        assert "MyPS" in result[0].text
        assert "ps1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.create_part_studio = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=404),
            )
        )

        result = await call_tool(
            "create_part_studio",
            {
                "documentId": "d",
                "workspaceId": "w",
                "name": "MyPS",
            },
        )

        assert "404" in result[0].text


class TestGetAssembly:
    """Test get_assembly tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success_with_instances(self, mock_mgr):
        mock_mgr.get_assembly_definition = AsyncMock(
            return_value={
                "rootAssembly": {
                    "instances": [
                        {
                            "name": "Inst1",
                            "id": "i1",
                            "type": "Part",
                            "partId": "p1",
                            "elementId": "e1",
                            "suppressed": False,
                        },
                    ],
                },
            }
        )

        result = await call_tool(
            "get_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "Inst1" in text
        assert "p1" in text
        assert "e1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_empty_instances(self, mock_mgr):
        mock_mgr.get_assembly_definition = AsyncMock(
            return_value={
                "rootAssembly": {"instances": []},
            }
        )

        result = await call_tool(
            "get_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No instances found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.get_assembly_definition = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=500),
            )
        )

        result = await call_tool(
            "get_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "500" in result[0].text


class TestEvalFeaturescript:
    """Test eval_featurescript tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.featurescript_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.evaluate = AsyncMock(return_value={"value": 42})

        result = await call_tool(
            "eval_featurescript",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "script": "return 42;",
            },
        )

        assert "FeatureScript result" in result[0].text
        assert "42" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.featurescript_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.evaluate = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=400),
            )
        )

        result = await call_tool(
            "eval_featurescript",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "script": "return 42;",
            },
        )

        assert "400" in result[0].text


class TestGetBoundingBox:
    """Test get_bounding_box tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.featurescript_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_bounding_box = AsyncMock(return_value={"min": [0, 0, 0], "max": [1, 1, 1]})

        result = await call_tool(
            "get_bounding_box",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Bounding box" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.featurescript_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.get_bounding_box = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=404),
            )
        )

        result = await call_tool(
            "get_bounding_box",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "404" in result[0].text


class TestAnalyzeAssemblyHandler:
    """Test analyze_assembly tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success_with_warnings(self, mock_mgr):
        mock_mgr.analyze_assembly = AsyncMock(
            return_value={
                "total_instances": 3,
                "total_mates": 1,
                "mate_type_summary": {"REVOLUTE": 1},
                "mated_count": 2,
                "unmated_count": 1,
                "unmated_parts": [{"name": "Float", "instance_id": "i3"}],
                "warnings": ["Part is floating"],
            }
        )

        result = await call_tool(
            "analyze_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "3 instances" in text
        assert "REVOLUTE" in text
        assert "Float" in text
        assert "floating" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success_no_warnings(self, mock_mgr):
        mock_mgr.analyze_assembly = AsyncMock(
            return_value={
                "total_instances": 2,
                "total_mates": 1,
                "mate_type_summary": {},
                "mated_count": 2,
                "unmated_count": 0,
                "unmated_parts": [],
                "warnings": [],
            }
        )

        result = await call_tool(
            "analyze_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "No constraint issues" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.analyze_assembly = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=500),
            )
        )

        result = await call_tool(
            "analyze_assembly",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "500" in result[0].text


class TestCreateSketchLine:
    """Test create_sketch_line tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    @patch("onshape_mcp.server.geometry_resolver")
    async def test_success(self, mock_resolver, mock_mgr):
        mock_resolver.resolve_plane_id = AsyncMock(return_value="pid")
        mock_resolver.verify_feature_state = AsyncMock(return_value=(["sk1"], []))
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "sk1"}})

        result = await call_tool(
            "create_sketch_line",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "plane": "FRONT",
                "startPoint": [0, 0],
                "endPoint": [1, 1],
            },
        )

        assert "sk1" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    @patch("onshape_mcp.server.geometry_resolver")
    async def test_error(self, mock_resolver, mock_mgr):
        mock_resolver.resolve_plane_id = AsyncMock(side_effect=Exception("fail"))

        result = await call_tool(
            "create_sketch_line",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "startPoint": [0, 0],
                "endPoint": [1, 1],
            },
        )

        assert "fail" in result[0].text


class TestCreateSketchArc:
    """Test create_sketch_arc tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    @patch("onshape_mcp.server.geometry_resolver")
    async def test_success(self, mock_resolver, mock_mgr):
        mock_resolver.resolve_plane_id = AsyncMock(return_value="pid")
        mock_resolver.verify_feature_state = AsyncMock(return_value=(["sk2"], []))
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "sk2"}})

        result = await call_tool(
            "create_sketch_arc",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "plane": "TOP",
                "radius": 0.5,
                "startAngle": 0,
                "endAngle": 90,
            },
        )

        assert "sk2" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    @patch("onshape_mcp.server.geometry_resolver")
    async def test_error(self, mock_resolver, mock_mgr):
        mock_resolver.resolve_plane_id = AsyncMock(side_effect=Exception("bad"))

        result = await call_tool(
            "create_sketch_arc",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "radius": 0.5,
            },
        )

        assert "bad" in result[0].text


class TestGetFaceCoordinateSystem:
    """Test get_face_coordinate_system tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        from onshape_mcp.analysis.face_cs import FaceCoordinateSystem

        with patch(
            "onshape_mcp.analysis.face_cs.query_face_coordinate_system", new_callable=AsyncMock
        ) as mock_q:
            mock_q.return_value = FaceCoordinateSystem(
                origin_meters=(0.1, 0.2, 0.3),
                origin_inches=(3.937, 7.874, 11.811),
                x_axis=(1, 0, 0),
                y_axis=(0, 1, 0),
                z_axis=(0, 0, 1),
            )

            result = await call_tool(
                "get_face_coordinate_system",
                {
                    "documentId": "d",
                    "workspaceId": "w",
                    "elementId": "e",
                    "instanceId": "i1",
                    "faceId": "f1",
                },
            )

            text = result[0].text
            assert "Face `f1`" in text
            assert "3.937" in text
            assert "Z-axis" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_runtime_error(self, mock_mgr):
        with patch(
            "onshape_mcp.analysis.face_cs.query_face_coordinate_system", new_callable=AsyncMock
        ) as mock_q:
            mock_q.side_effect = RuntimeError("Face not found")

            result = await call_tool(
                "get_face_coordinate_system",
                {
                    "documentId": "d",
                    "workspaceId": "w",
                    "elementId": "e",
                    "instanceId": "i1",
                    "faceId": "f1",
                },
            )

            assert "Face not found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_http_error(self, mock_mgr):
        with patch(
            "onshape_mcp.analysis.face_cs.query_face_coordinate_system", new_callable=AsyncMock
        ) as mock_q:
            mock_q.side_effect = httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=500),
            )

            result = await call_tool(
                "get_face_coordinate_system",
                {
                    "documentId": "d",
                    "workspaceId": "w",
                    "elementId": "e",
                    "instanceId": "i1",
                    "faceId": "f1",
                },
            )

            assert "500" in result[0].text


class TestCreateFilletVariableRadius:
    """Test create_fillet with variableRadius branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_variable_radius(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "f1"}})

        result = await call_tool(
            "create_fillet",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "edgeIds": ["e1"],
                "radius": 0.1,
                "variableRadius": "var_r",
            },
        )

        assert "f1" in result[0].text


class TestCreateChamferVariableDistance:
    """Test create_chamfer with variableDistance branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_variable_distance(self, mock_mgr):
        mock_mgr.add_feature = AsyncMock(return_value={"feature": {"featureId": "c1"}})

        result = await call_tool(
            "create_chamfer",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "edgeIds": ["e1"],
                "distance": 0.05,
                "variableDistance": "var_d",
            },
        )

        assert "c1" in result[0].text


class TestCreateFastenedMateErrorBody:
    """Test create_fastened_mate HTTP error with error body read failure."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server._create_mate")
    async def test_error_body_read_fails(self, mock_create):
        err = httpx.HTTPStatusError("err", request=Mock(), response=Mock())
        err.response.text = property(lambda self: (_ for _ in ()).throw(Exception("read fail")))
        mock_create.side_effect = err

        result = await call_tool(
            "create_fastened_mate",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "firstInstanceId": "i1",
                "secondInstanceId": "i2",
                "firstFaceId": "f1",
                "secondFaceId": "f2",
            },
        )

        assert "API returned" in result[0].text


class TestDrawingHandlers:
    """Test drawing tool handlers."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_health_check_with_warnings(self, mock_mgr):
        mock_mgr.health_check = AsyncMock(
            return_value={
                "health_score": 85,
                "total_views": 3,
                "total_sheets": 1,
                "view_types": ["projection"],
                "issues": [],
                "missing_dimensions": 1,
                "warnings": ["View outdated"],
                "info": ["Sheet 1 OK"],
            }
        )

        result = await call_tool(
            "drawing_health_check",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "View outdated" in text
        assert "Sheet 1 OK" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_compare_no_differences(self, mock_mgr):
        mock_mgr.compare_drawings = AsyncMock(
            return_value={
                "drawing_a": "A",
                "drawing_b": "B",
                "total_a": 2,
                "total_b": 2,
                "added_views": [],
                "removed_views": [],
                "modified_views": [],
            }
        )

        result = await call_tool(
            "compare_drawings",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementIdA": "a",
                "elementIdB": "b",
            },
        )

        assert "No differences" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_extract_dimensions(self, mock_mgr):
        mock_mgr.extract_dimensions = AsyncMock(
            return_value={
                "views_analyzed": 2,
                "dimension_summary": [
                    {
                        "view_name": "Front",
                        "view_type": "projection",
                        "linear_edges": 4,
                        "circular_edges": 1,
                        "suggested_dimensions": 3,
                    },
                ],
            }
        )

        result = await call_tool(
            "extract_drawing_dimensions",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Front" in result[0].text
        assert "projection" in result[0].text


class TestExportPartStudio:
    """Test export_part_studio tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.export_part_studio = AsyncMock(return_value={"id": "t1", "requestState": "DONE"})

        result = await call_tool(
            "export_part_studio",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "format": "STEP",
            },
        )

        assert "t1" in result[0].text
        assert "DONE" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_http_error(self, mock_mgr):
        mock_mgr.export_part_studio = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "err",
                request=Mock(),
                response=Mock(status_code=500),
            )
        )

        result = await call_tool(
            "export_part_studio",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "500" in result[0].text


class TestGetAssemblyPositions:
    """Test get_assembly_positions tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.get_assembly_positions")
    async def test_success(self, mock_get):
        mock_get.return_value = "Position report"

        result = await call_tool(
            "get_assembly_positions",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Position report" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.get_assembly_positions")
    async def test_http_error(self, mock_get):
        mock_get.side_effect = httpx.HTTPStatusError(
            "err",
            request=Mock(),
            response=Mock(status_code=404),
        )

        result = await call_tool(
            "get_assembly_positions",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "404" in result[0].text


class TestSetInstancePosition:
    """Test set_instance_position tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.set_absolute_position")
    async def test_success(self, mock_set):
        mock_set.return_value = "Position set"

        result = await call_tool(
            "set_instance_position",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "instanceId": "i1",
                "x": 1,
                "y": 2,
                "z": 3,
            },
        )

        assert "Position set" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.set_absolute_position")
    async def test_http_error(self, mock_set):
        mock_set.side_effect = httpx.HTTPStatusError(
            "err",
            request=Mock(),
            response=Mock(status_code=403),
        )

        result = await call_tool(
            "set_instance_position",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "instanceId": "i1",
                "x": 1,
                "y": 2,
                "z": 3,
            },
        )

        assert "403" in result[0].text


class TestAlignInstanceToFace:
    """Test align_instance_to_face tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.align_to_face")
    async def test_success(self, mock_align):
        mock_align.return_value = "Aligned"

        result = await call_tool(
            "align_instance_to_face",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "sourceInstanceId": "i1",
                "targetInstanceId": "i2",
                "face": "f1",
            },
        )

        assert "Aligned" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.align_to_face")
    async def test_value_error(self, mock_align):
        mock_align.side_effect = ValueError("Bad face")

        result = await call_tool(
            "align_instance_to_face",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "sourceInstanceId": "i1",
                "targetInstanceId": "i2",
                "face": "f1",
            },
        )

        assert "Bad face" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.align_to_face")
    async def test_http_error(self, mock_align):
        mock_align.side_effect = httpx.HTTPStatusError(
            "err",
            request=Mock(),
            response=Mock(status_code=500),
        )

        result = await call_tool(
            "align_instance_to_face",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
                "sourceInstanceId": "i1",
                "targetInstanceId": "i2",
                "face": "f1",
            },
        )

        assert "500" in result[0].text


class TestRunMacroNoSteps:
    """Test run_macro 'no steps' branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_no_steps(self, mock_rec):
        mock_rec.get_macro.return_value = {"name": "Empty", "steps": []}

        result = await call_tool("run_macro", {"name": "Empty"})

        assert "no steps" in result[0].text.lower()


class TestCleanDirectoryDeleteProjectError:
    """Test clean_directory delete project error branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_delete_project_error(self, mock_mgr):
        from onshape_mcp.api.documents import DocumentInfo

        mock_mgr.list_documents_in_project = AsyncMock(
            return_value=[
                DocumentInfo(
                    id="d1",
                    name="Doc1",
                    createdAt="2024-01-01",
                    modifiedAt="2024-01-01",
                    ownerId="u1",
                ),
            ]
        )
        mock_mgr.delete_document = AsyncMock(return_value=None)
        mock_mgr.delete_project = AsyncMock(side_effect=Exception("fail"))

        result = await call_tool(
            "clean_directory",
            {
                "projectId": "proj1",
                "deleteProject": True,
            },
        )

        assert "Could not delete folder" in result[0].text


class TestGetBodyDetailsMixedFaces:
    """Test get_body_details with enriched body that also has non-planar faces."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_enriched_with_extra_faces(self, mock_mgr):
        mock_mgr.get_body_details = AsyncMock(
            return_value={
                "bodies": [
                    {
                        "id": "body1",
                        "type": "solid",
                        "faces": [
                            {
                                "id": "f1",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": -1, "y": 0, "z": 0},
                                    "origin": {"x": -0.5, "y": 0, "z": 0},
                                },
                            },
                            {
                                "id": "f2",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 1, "y": 0, "z": 0},
                                    "origin": {"x": 0.5, "y": 0, "z": 0},
                                },
                            },
                            {
                                "id": "f3",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": -1, "z": 0},
                                    "origin": {"x": 0, "y": -0.5, "z": 0},
                                },
                            },
                            {
                                "id": "f4",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": 1, "z": 0},
                                    "origin": {"x": 0, "y": 0.5, "z": 0},
                                },
                            },
                            {
                                "id": "f5",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": 0, "z": -1},
                                    "origin": {"x": 0, "y": 0, "z": -0.5},
                                },
                            },
                            {
                                "id": "f6",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": 0, "z": 1},
                                    "origin": {"x": 0, "y": 0, "z": 0.5},
                                },
                            },
                            {"id": "f7", "surface": {"type": "cylinder", "radius": 0.01}},
                        ],
                    }
                ],
            }
        )

        result = await call_tool(
            "get_body_details",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        text = result[0].text
        assert "cylinder" in text


class TestGetTranslationStatusDoneNoUrl:
    """Test get_translation_status DONE state without result URL."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_done_no_url(self, mock_mgr):
        mock_mgr.get_translation_status = AsyncMock(
            return_value={
                "requestState": "DONE",
                "resultExternalDataIds": [],
            }
        )

        result = await call_tool("get_translation_status", {"translationId": "t1"})
        assert "Translation completed successfully" in result[0].text
        assert "Result URL" not in result[0].text


class TestImportFileGenericError:
    """Test import_file generic error branch."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.export_manager")
    async def test_generic_error(self, mock_mgr):
        mock_mgr.import_file = AsyncMock(side_effect=RuntimeError("disk full"))

        result = await call_tool(
            "import_file",
            {
                "documentId": "d",
                "workspaceId": "w",
                "filePath": "/tmp/part.step",
                "format": "STEP",
            },
        )

        assert "disk full" in result[0].text


class TestRunMacroStepError:
    """Test run_macro with steps that return errors or raise."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_step_returns_error(self, mock_rec):
        mock_rec.get_macro.return_value = {
            "name": "ErrMacro",
            "steps": [
                {"tool_name": "unknown_tool_xyz", "arguments": {}},
            ],
        }

        result = await call_tool("run_macro", {"name": "ErrMacro"})

        assert "ERROR" in result[0].text


class TestGetBodyDetailsUnknownSurface:
    """Test get_body_details with unknown surface type."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_unknown_surface(self, mock_mgr):
        mock_mgr.get_body_details = AsyncMock(
            return_value={
                "bodies": [
                    {
                        "id": "body3",
                        "type": "solid",
                        "faces": [
                            {
                                "id": "f1",
                                "surface": {
                                    "type": "plane",
                                    "normal": {"x": 0, "y": 0, "z": 1},
                                    "origin": {"x": 0, "y": 0, "z": 0},
                                },
                            },
                            {"id": "f2", "surface": {"type": "sphere"}},
                        ],
                    }
                ],
            }
        )

        result = await call_tool(
            "get_body_details",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "sphere" in result[0].text


class TestGetAssemblyFeaturesMateBranches:
    """Test get_assembly_features mate parameter branches."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_mate_no_mate_type_param(self, mock_mgr):
        mock_mgr.get_features = AsyncMock(
            return_value={
                "features": [
                    {
                        "typeName": "mate",
                        "featureId": "m1",
                        "name": "Mate1",
                        "parameters": [{"parameterId": "other", "value": "x"}],
                    },
                ],
                "featureStates": {"m1": {"featureStatus": "OK"}},
            }
        )

        result = await call_tool(
            "get_assembly_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "Mate1" in result[0].text
        assert "Type:" not in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_mate_second_param_is_mate_type(self, mock_mgr):
        mock_mgr.get_features = AsyncMock(
            return_value={
                "features": [
                    {
                        "typeName": "mate",
                        "featureId": "m1",
                        "name": "Mate1",
                        "parameters": [
                            {"parameterId": "other", "value": "x"},
                            {"parameterId": "mateType", "value": "SLIDER"},
                        ],
                    },
                ],
                "featureStates": {"m1": {"featureStatus": "OK"}},
            }
        )

        result = await call_tool(
            "get_assembly_features",
            {
                "documentId": "d",
                "workspaceId": "w",
                "elementId": "e",
            },
        )

        assert "SLIDER" in result[0].text
