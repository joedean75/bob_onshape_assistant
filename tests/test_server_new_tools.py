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
        mock_dfm.check_overhangs = AsyncMock(return_value={
            "check": "overhangs",
            "max_overhang_degrees": 45,
            "faces_analyzed": 10,
            "faces_needing_support": 0,
            "pass": True,
            "issues": [],
            "note": "All good",
        })

        result = await call_tool("analyze_overhangs", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "maxOverhangDegrees": 45,
        })

        text = result[0].text
        assert "Overhang Analysis" in text
        assert "10 faces" in text
        assert "All faces are within overhang limits" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.dfm_manager")
    async def test_with_issues(self, mock_dfm):
        mock_dfm.check_overhangs = AsyncMock(return_value={
            "check": "overhangs",
            "max_overhang_degrees": 45,
            "faces_analyzed": 10,
            "faces_needing_support": 2,
            "pass": False,
            "issues": [
                {"detail": "Face overhang angle 60.0° exceeds 45°", "suggestion": "Add supports"}
            ],
            "note": "Supports needed",
        })

        result = await call_tool("analyze_overhangs", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Overhang issues found" in text
        assert "60.0°" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.dfm_manager")
    async def test_error(self, mock_dfm):
        mock_dfm.check_overhangs = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("analyze_overhangs", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestCreateSketchOnGeometry:
    """Test create_sketch_on_geometry tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.create_sketch_on_geometry = AsyncMock(return_value={
            "feature": {"featureId": "sketch_geom_1"},
            "source_feature_id": "extrude_1",
            "face_query": "FACE_QUERY",
            "face_area": 0.05,
        })

        result = await call_tool("create_sketch_on_geometry", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "name": "Sketch on Face",
            "sourceFeatureId": "extrude_1",
            "sketchData": {"entities": [], "constraints": []},
        })

        text = result[0].text
        assert "Sketch on Face" in text
        assert "extrude_1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.create_sketch_on_geometry = AsyncMock(side_effect=ValueError("No faces found"))

        result = await call_tool("create_sketch_on_geometry", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "name": "Sketch",
            "sourceFeatureId": "missing",
            "sketchData": {},
        })

        assert "Error" in result[0].text
        assert "No faces found" in result[0].text


class TestGroupFeatures:
    """Test group_features tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.group_features = AsyncMock(return_value={
            "feature": {"featureId": "group_1"}
        })

        result = await call_tool("group_features", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "name": "My Group",
            "featureIds": ["f1", "f2", "f3"],
        })

        text = result[0].text
        assert "My Group" in text
        assert "3 feature(s)" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.group_features = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("group_features", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "name": "Group",
            "featureIds": ["f1"],
        })

        assert "Error" in result[0].text


class TestMakeFolder:
    """Test make_folder tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.create_project = AsyncMock(return_value={"id": "proj_123", "name": "My Folder"})

        result = await call_tool("make_folder", {
            "name": "My Folder",
            "description": "A test folder",
        })

        text = result[0].text
        assert "Created folder" in text
        assert "proj_123" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_http_error(self, mock_mgr):
        resp = Mock()
        resp.status_code = 403
        mock_mgr.create_project = AsyncMock(side_effect=httpx.HTTPStatusError(
            "Forbidden", request=Mock(), response=resp
        ))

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

        result = await call_tool("clean_directory", {
            "projectId": "proj_123",
            "dryRun": True,
        })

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

        result = await call_tool("clean_directory", {
            "projectId": "proj_123",
            "namePattern": "old",
        })

        text = result[0].text
        assert "Deleted 1/1 document" in text
        mock_mgr.delete_document.assert_called_once_with("doc_1")

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_no_matches(self, mock_mgr):
        mock_mgr.list_documents_in_project = AsyncMock(return_value=[])

        result = await call_tool("clean_directory", {
            "projectId": "proj_123",
            "namePattern": "nonexistent",
        })

        assert "No documents found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_delete_project_too(self, mock_mgr):
        mock_mgr.list_documents_in_project = AsyncMock(return_value=[])
        mock_mgr.delete_project = AsyncMock(return_value={"success": True})

        result = await call_tool("clean_directory", {
            "projectId": "proj_123",
            "deleteProject": True,
        })

        assert "deleted" in result[0].text.lower()


class TestAddFeatureFromPrompt:
    """Test add_feature_from_prompt tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_hole(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(return_value={
            "feature_type": "hole",
            "feature_id": "hole_1",
            "diameter": 10.0,
            "plane": "XY",
            "depth_type": "through",
        })

        result = await call_tool("add_feature_from_prompt", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "description": "Create a 10mm hole",
        })

        text = result[0].text
        assert "Created hole feature" in text
        assert "Diameter: 10.0" in text
        assert "hole_1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_fillet(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(return_value={
            "feature_type": "fillet",
            "feature_id": "fillet_1",
            "radius": 2.0,
            "edges_count": 4,
        })

        result = await call_tool("add_feature_from_prompt", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "description": "Fillet edges",
        })

        text = result[0].text
        assert "Created fillet feature" in text
        assert "Radius: 2.0" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_chamfer(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(return_value={
            "feature_type": "chamfer",
            "feature_id": "chamfer_1",
            "distance": 1.5,
            "edges_count": 2,
        })

        result = await call_tool("add_feature_from_prompt", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "description": "Chamfer edges",
        })

        text = result[0].text
        assert "Created chamfer feature" in text
        assert "Distance: 1.5" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_extrude(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(return_value={
            "feature_type": "extrude",
            "feature_id": "extrude_1",
            "depth": 25.0,
            "sketch_feature_id": "sketch_1",
        })

        result = await call_tool("add_feature_from_prompt", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "description": "Extrude 25mm",
        })

        text = result[0].text
        assert "Created extrude feature" in text
        assert "Depth: 25.0" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_value_error(self, mock_mgr):
        mock_mgr.add_feature_from_prompt = AsyncMock(side_effect=ValueError("Unsupported feature"))

        result = await call_tool("add_feature_from_prompt", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "description": "Something weird",
        })

        assert "Error: Unsupported feature" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_http_error(self, mock_mgr):
        resp = Mock()
        resp.status_code = 400
        mock_mgr.add_feature_from_prompt = AsyncMock(side_effect=httpx.HTTPStatusError(
            "Bad request", request=Mock(), response=resp
        ))

        result = await call_tool("add_feature_from_prompt", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "description": "Bad",
        })

        assert "400" in result[0].text


class TestGetFeatureTree:
    """Test get_feature_tree tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_feature_tree = AsyncMock(return_value={
            "features": [
                {"name": "Sketch 1", "typeName": "sketch", "featureId": "f1", "suppressed": False},
                {"name": "Extrude 1", "typeName": "extrude", "featureId": "f2", "suppressed": False},
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
            }
        })

        result = await call_tool("get_feature_tree", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Feature Tree" in text
        assert "Sketch 1" in text
        assert "Extrude 1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.get_feature_tree = AsyncMock(return_value={"features": [], "featureStates": {}})

        result = await call_tool("get_feature_tree", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "No features found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_feature_tree = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_feature_tree", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestEnhancedBom:
    """Test enhanced_bom tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.enhanced_bom = AsyncMock(return_value={
            "unique_parts": 2,
            "total_instances": 10,
            "bom": [
                {"name": "Bracket", "quantity": 2, "material": "Aluminum", "mass_kg": 0.5},
                {"name": "Bolt", "quantity": 8, "material": "Steel"},
            ],
        })

        result = await call_tool("enhanced_bom", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Enhanced BOM" in text
        assert "Bracket" in text
        assert "Bolt" in text
        assert "2" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.enhanced_bom = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("enhanced_bom", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestSaveMacro:
    """Test save_macro tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.save_macro = Mock(return_value="/path/to/macro.json")

        result = await call_tool("save_macro", {
            "name": "Test Macro",
            "steps": [{"tool_name": "create_sketch", "arguments": {}}],
        })

        text = result[0].text
        assert "Test Macro" in text
        assert "saved" in text.lower()
        mock_rec.save_macro.assert_called_once()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_no_steps_no_recording(self, mock_rec):
        mock_rec.is_recording = Mock(return_value=False)

        result = await call_tool("save_macro", {
            "name": "Bad",
        })

        assert "No recording in progress" in result[0].text


class TestListMacros:
    """Test list_macros tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.list_macros = Mock(return_value=[
            {"name": "Macro 1", "description": "Desc 1", "step_count": 3, "created_at": "2024-01-01"},
            {"name": "Macro 2", "description": "Desc 2", "step_count": 5, "created_at": "2024-01-02"},
        ])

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


class TestRunMacro:
    """Test run_macro tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.get_macro = Mock(return_value={
            "name": "Test",
            "steps": [
                {"tool_name": "create_sketch", "arguments": {"documentId": "d"}}
            ]
        })

        result = await call_tool("run_macro", {"name": "Test"})

        text = result[0].text
        assert "Test" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_not_found(self, mock_rec):
        mock_rec.get_macro = Mock(return_value=None)

        result = await call_tool("run_macro", {"name": "Missing"})

        assert "not found" in result[0].text.lower()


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


class TestDfmCheck:
    """Test dfm_check tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.dfm_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.full_dfm_report = AsyncMock(return_value={
            "rating": "good",
            "overall_score": 85,
            "summary": {"errors": 0, "warnings": 2},
            "checks": {
                "wall_thickness": {"pass": True},
                "overhangs": {"pass": False, "issues": [
                    {"detail": "Overhang too steep", "suggestion": "Add supports", "severity": "warning"}
                ]},
            },
            "recommendations": ["Add support structures"],
        })

        result = await call_tool("dfm_check", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "DFM Report" in text
        assert "85" in text
        assert "Wall Thickness" in text
        assert "Overhangs" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.dfm_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.full_dfm_report = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("dfm_check", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text
