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
