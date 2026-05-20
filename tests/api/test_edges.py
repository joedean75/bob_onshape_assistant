"""Unit tests for edge query utilities."""

import pytest
from unittest.mock import AsyncMock

from onshape_mcp.api.edges import EdgeQuery


class TestEdgeQuery:
    """Test EdgeQuery operations."""

    @pytest.fixture
    def edge_query(self, onshape_client):
        """Provide an EdgeQuery instance."""
        return EdgeQuery(onshape_client)

    @pytest.mark.asyncio
    async def test_get_edges_success(self, edge_query, onshape_client, sample_document_ids):
        """Test getting all edges from a Part Studio."""
        expected = {
            "result": {
                "value": [
                    {"deterministicId": "e1", "geometryType": "LINE", "radius": None},
                    {"deterministicId": "e2", "geometryType": "CIRCLE", "radius": 0.125},
                ]
            }
        }
        onshape_client.post = AsyncMock(return_value=expected)

        result = await edge_query.get_edges(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == expected
        assert "/featurescript" in onshape_client.post.call_args[0][0]

    @pytest.mark.asyncio
    async def test_find_circular_edges_all(self, edge_query, onshape_client, sample_document_ids):
        """Test finding all circular edges."""
        expected = {
            "result": {
                "value": [
                    {"deterministicId": "e1", "geometryType": "CIRCLE", "radius": 0.125},
                    {"deterministicId": "e2", "geometryType": "CIRCLE", "radius": 0.25},
                    {"deterministicId": "e3", "geometryType": "LINE"},
                ]
            }
        }
        onshape_client.post = AsyncMock(return_value=expected)

        result = await edge_query.find_circular_edges(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert len(result) == 2
        assert "e1" in result
        assert "e2" in result

    @pytest.mark.asyncio
    async def test_find_circular_edges_filtered(self, edge_query, onshape_client, sample_document_ids):
        """Test finding circular edges filtered by radius."""
        expected = {
            "result": {
                "value": [
                    {"deterministicId": "e1", "geometryType": "CIRCLE", "radius": 0.125},
                    {"deterministicId": "e2", "geometryType": "CIRCLE", "radius": 0.250},
                ]
            }
        }
        onshape_client.post = AsyncMock(return_value=expected)

        result = await edge_query.find_circular_edges(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            radius=0.125,
            tolerance=0.001,
        )

        assert result == ["e1"]

    @pytest.mark.asyncio
    async def test_find_edges_by_feature_success(self, edge_query, onshape_client, sample_document_ids):
        """Test finding edges created by a specific feature."""
        expected = {"result": {"value": ["e1", "e2", "e3"]}}
        onshape_client.post = AsyncMock(return_value=expected)

        result = await edge_query.find_edges_by_feature(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "extrude_1",
        )

        assert result == ["e1", "e2", "e3"]
        assert "makeId(\"extrude_1\")" in onshape_client.post.call_args[1]["data"]["script"]
