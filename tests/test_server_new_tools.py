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


class TestGetFeatureDetails:
    """Test get_feature_details tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_feature_details = AsyncMock(return_value={
            "name": "Extrude 1",
            "featureType": "extrude",
            "featureId": "f1",
            "parameters": [
                {"parameterId": "depth", "value": 10.0},
            ],
        })

        result = await call_tool("get_feature_details", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1",
        })

        text = result[0].text
        assert "Extrude 1" in text
        assert "extrude" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_feature_details = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_feature_details", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1",
        })

        assert "Error" in result[0].text


class TestGetPartMetadata:
    """Test get_part_metadata tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_part_metadata = AsyncMock(return_value={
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
        })

        result = await call_tool("get_part_metadata", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Bracket" in text
        assert "Aluminum 6061" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.get_part_metadata = AsyncMock(return_value={"bodies": []})

        result = await call_tool("get_part_metadata", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "No parts found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_part_metadata = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_part_metadata", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestGetConfigurations:
    """Test get_configurations tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_configurations = AsyncMock(return_value={
            "configuration": "Length=10",
            "configurationParameters": [
                {"parameterId": "length", "type": "LENGTH", "name": "Length", "options": [10, 20, 30], "defaultValue": 10},
            ],
        })

        result = await call_tool("get_configurations", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Length" in text
        assert "length" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_configurations = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_configurations", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestSetConfiguration:
    """Test set_configuration tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.set_configuration = AsyncMock(return_value={
            "configuration": "Length=20",
        })

        result = await call_tool("set_configuration", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "configuration": "Length=20",
        })

        text = result[0].text
        assert "Configuration set successfully" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.set_configuration = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("set_configuration", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "configuration": "",
        })

        assert "Error" in result[0].text


class TestRenameFeature:
    """Test rename_feature tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.rename_feature = AsyncMock(return_value={
            "feature": {"featureId": "f1", "name": "New Name"},
        })

        result = await call_tool("rename_feature", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1", "newName": "New Name",
        })

        text = result[0].text
        assert "New Name" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.rename_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("rename_feature", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1", "newName": "X",
        })

        assert "Error" in result[0].text


class TestSuppressFeature:
    """Test suppress_feature tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.suppress_feature = AsyncMock(return_value={
            "feature": {"featureId": "f1", "suppressed": True},
        })

        result = await call_tool("suppress_feature", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1",
        })

        text = result[0].text
        assert "suppressed" in text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.suppress_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("suppress_feature", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1",
        })

        assert "Error" in result[0].text


class TestUnsuppressFeature:
    """Test unsuppress_feature tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.suppress_feature = AsyncMock(return_value={
            "feature": {"featureId": "f1", "suppressed": False},
        })

        result = await call_tool("unsuppress_feature", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1",
        })

        text = result[0].text
        assert "Unsuppressed feature f1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.suppress_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("unsuppress_feature", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1",
        })

        assert "Error" in result[0].text


class TestReorderFeatures:
    """Test reorder_features tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.reorder_features = AsyncMock(return_value={
            "features": [{"featureId": "f2"}, {"featureId": "f1"}],
        })

        result = await call_tool("reorder_features", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "orderedFeatureIds": ["f2", "f1"],
        })

        text = result[0].text
        assert "reordered" in text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.reorder_features = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("reorder_features", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "orderedFeatureIds": ["f1"],
        })

        assert "Error" in result[0].text


class TestDeleteFeature:
    """Test delete_feature tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.delete_feature = AsyncMock(return_value={"success": True})

        result = await call_tool("delete_feature", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1",
        })

        text = result[0].text
        assert "deleted" in text.lower() or "Deleted" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.delete_feature = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("delete_feature", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featureId": "f1",
        })

        assert "Error" in result[0].text


class TestExecuteFeaturescript:
    """Test execute_featurescript tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.execute_featurescript = AsyncMock(return_value={
            "feature": {"featureId": "fs_1"},
            "feature_name": "Custom Feature",
        })

        result = await call_tool("execute_featurescript", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featurescriptCode": "function(context) {}",
        })

        text = result[0].text
        assert "Custom Feature" in text or "FeatureScript" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.partstudio_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.execute_featurescript = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("execute_featurescript", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "featurescriptCode": "bad",
        })

        assert "Error" in result[0].text


class TestGetAuditLog:
    """Test get_audit_log tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.audit_logger")
    async def test_success(self, mock_audit):
        mock_audit.get_entries = Mock(return_value=[
            {"timestamp": "2024-01-01", "tool_name": "create_sketch", "success": True, "arguments": {"documentId": "d"}},
        ])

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


class TestClearAuditLog:
    """Test clear_audit_log tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.audit_logger")
    async def test_success(self, mock_audit):
        mock_audit.clear = Mock(return_value=None)

        result = await call_tool("clear_audit_log", {})

        text = result[0].text
        assert "cleared" in text.lower()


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


class TestStopRecording:
    """Test stop_recording tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.macro_recorder")
    async def test_success(self, mock_rec):
        mock_rec.stop_recording = Mock(return_value={
            "name": "My Recording",
            "description": "A test",
            "step_count": 3,
            "steps": [
                {"tool_name": "create_sketch", "arguments": {"documentId": "d"}}
            ]
        })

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


class TestListVersions:
    """Test list_versions tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.list_versions = AsyncMock(return_value=[
            {"id": "v1", "name": "Version 1", "description": "Initial"},
        ])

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
        mock_mgr.create_version = AsyncMock(return_value={
            "id": "v2", "name": "Release 1.0",
        })

        result = await call_tool("create_version", {
            "documentId": "d", "workspaceId": "w", "name": "Release 1.0",
        })

        text = result[0].text
        assert "Release 1.0" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.create_version = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("create_version", {
            "documentId": "d", "workspaceId": "w", "name": "Bad",
        })

        assert "Error" in result[0].text


class TestGetBomAssembly:
    """Test get_bom tool handler for assemblies."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_bom = AsyncMock(return_value={
            "total_instances": 10,
            "unique_parts": 2,
            "bom": [
                {"name": "Bracket", "quantity": 2, "part_id": "p1", "material": "Aluminum"},
                {"name": "Bolt", "quantity": 8, "part_id": "p2"},
            ]
        })

        result = await call_tool("get_bom", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Bracket" in text
        assert "Bolt" in text
        assert "10" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_bom = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_bom", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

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

        result = await call_tool("check_assembly_interference", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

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

        result = await call_tool("check_assembly_interference", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Part A" in text
        assert "Part B" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.check_assembly_interference")
    async def test_error(self, mock_check):
        mock_check.side_effect = Exception("API error")

        result = await call_tool("check_assembly_interference", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestExportAssembly:
    """Test export_assembly tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.export_assembly = AsyncMock(return_value={
            "download_url": "https://example.com/file.step",
            "format": "STEP",
        })

        result = await call_tool("export_assembly", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "format": "STEP",
        })

        text = result[0].text
        assert "STEP" in text or "export" in text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.export_assembly = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("export_assembly", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
            "format": "STEP",
        })

        assert "Error" in result[0].text


class TestImportFile:
    """Test import_file tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.import_file = AsyncMock(return_value={
            "translationId": "t1",
            "documentId": "d",
        })

        result = await call_tool("import_file", {
            "documentId": "d", "workspaceId": "w",
            "fileUrl": "https://example.com/part.step",
            "fileName": "part.step",
        })

        text = result[0].text
        assert "import" in text.lower() or "t1" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.import_file = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("import_file", {
            "documentId": "d", "workspaceId": "w",
            "fileUrl": "bad", "fileName": "bad",
        })

        assert "Error" in result[0].text


class TestGetTranslationStatus:
    """Test get_translation_status tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_translation_status = AsyncMock(return_value={
            "requestState": "DONE",
            "id": "t1",
        })

        result = await call_tool("get_translation_status", {
            "documentId": "d", "workspaceId": "w", "translationId": "t1",
        })

        text = result[0].text
        assert "DONE" in text or "translation" in text.lower()

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_translation_status = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_translation_status", {
            "documentId": "d", "workspaceId": "w", "translationId": "t1",
        })

        assert "Error" in result[0].text


class TestAnalyzeAssembly:
    """Test analyze_assembly tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.analyze_assembly = AsyncMock(return_value={
            "total_instances": 5,
            "total_mates": 4,
            "mate_type_summary": {"FASTENED": 3, "REVOLUTE": 1},
            "mated_count": 4,
            "unmated_count": 1,
            "unmated_parts": [{"name": "FloatingPart", "instance_id": "i1"}],
            "warnings": ["Check mate alignment"],
        })

        result = await call_tool("analyze_assembly", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "5" in text
        assert "FASTENED" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.analyze_assembly = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("analyze_assembly", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestDrawingHealthCheck:
    """Test drawing_health_check tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.health_check = AsyncMock(return_value={
            "health_score": 85,
            "total_views": 4,
            "total_sheets": 1,
            "view_types": ["ORTHOGRAPHIC", "DETAIL"],
            "issues": ["Missing section view"],
            "warnings": [],
            "info": ["All dimensions present"],
        })

        result = await call_tool("drawing_health_check", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "85" in text
        assert "Missing section view" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.health_check = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("drawing_health_check", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestGetDrawingViews:
    """Test get_drawing_views tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_drawing_views = AsyncMock(return_value={
            "views": [
                {"name": "Front", "viewType": "ORTHOGRAPHIC", "scale": "1:1"},
                {"name": "Detail A", "viewType": "DETAIL", "scale": "2:1"},
            ]
        })

        result = await call_tool("get_drawing_views", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Front" in text
        assert "Detail A" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.get_drawing_views = AsyncMock(return_value={"views": []})

        result = await call_tool("get_drawing_views", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "No views found" in result[0].text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.document_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_drawing_views = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_drawing_views", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestCompareDrawings:
    """Test compare_drawings tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.compare_drawings = AsyncMock(return_value={
            "drawing_a": "Drawing A",
            "drawing_b": "Drawing B",
            "total_a": 3,
            "total_b": 4,
            "added_views": [{"name": "Top", "type": "ORTHOGRAPHIC"}],
            "removed_views": [],
            "modified_views": [],
        })

        result = await call_tool("compare_drawings", {
            "documentId": "d", "workspaceId": "w",
            "elementIdA": "e1", "elementIdB": "e2",
        })

        text = result[0].text
        assert "Top" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.compare_drawings = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("compare_drawings", {
            "documentId": "d", "workspaceId": "w",
            "elementIdA": "e1", "elementIdB": "e2",
        })

        assert "Error" in result[0].text


class TestExtractDrawingDimensions:
    """Test extract_drawing_dimensions tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.extract_dimensions = AsyncMock(return_value={
            "views_analyzed": 2,
            "dimension_summary": [
                {"view_name": "Front", "view_type": "ORTHOGRAPHIC", "linear_edges": 4, "circular_edges": 0, "suggested_dimensions": 4},
            ]
        })

        result = await call_tool("extract_drawing_dimensions", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Front" in text
        assert "2" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_empty(self, mock_mgr):
        mock_mgr.extract_dimensions = AsyncMock(return_value={
            "views_analyzed": 0,
            "dimension_summary": [],
        })

        result = await call_tool("extract_drawing_dimensions", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "0" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.drawing_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.extract_dimensions = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("extract_drawing_dimensions", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestBomExportCsv:
    """Test bom_export_csv tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.bom_export_csv = AsyncMock(return_value="Part,Qty\nBracket,2\n")

        result = await call_tool("bom_export_csv", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Bracket" in text or "CSV" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.bom_export_csv = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("bom_export_csv", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text


class TestGetBomWithMaterials:
    """Test get_bom_with_materials tool handler."""

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_success(self, mock_mgr):
        mock_mgr.get_bom_with_materials = AsyncMock(return_value={
            "unique_parts": 1,
            "total_instances": 2,
            "material_used": "Aluminum 7075",
            "total_mass_kg": 1.0,
            "total_cost_usd": 50.0,
            "bom": [
                {"name": "Bracket", "quantity": 2, "mass_kg": 1.0, "total_cost_usd": 50.0, "yield_strength_mpa": 570},
            ]
        })

        result = await call_tool("get_bom_with_materials", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        text = result[0].text
        assert "Bracket" in text
        assert "Aluminum 7075" in text

    @pytest.mark.asyncio
    @patch("onshape_mcp.server.assembly_manager")
    async def test_error(self, mock_mgr):
        mock_mgr.get_bom_with_materials = AsyncMock(side_effect=Exception("API error"))

        result = await call_tool("get_bom_with_materials", {
            "documentId": "d", "workspaceId": "w", "elementId": "e",
        })

        assert "Error" in result[0].text
