"""Unit tests for Assembly manager."""

import pytest
from unittest.mock import AsyncMock

from onshape_mcp.api.assemblies import AssemblyManager


class TestAssemblyManager:
    """Test AssemblyManager operations."""

    @pytest.fixture
    def assembly_manager(self, onshape_client):
        """Provide an AssemblyManager instance."""
        return AssemblyManager(onshape_client)

    @pytest.mark.asyncio
    async def test_get_bom_basic(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test BOM generation with multiple instances of same part."""
        assembly_data = {
            "rootAssembly": {
                "instances": [
                    {
                        "id": "i1",
                        "name": "Bracket",
                        "documentId": "test_doc_123",
                        "elementId": "elem_bracket",
                        "partId": "part_bracket_1",
                        "type": "Part",
                    },
                    {
                        "id": "i2",
                        "name": "Bracket",
                        "documentId": "test_doc_123",
                        "elementId": "elem_bracket",
                        "partId": "part_bracket_1",
                        "type": "Part",
                    },
                    {
                        "id": "i3",
                        "name": "Bolt M6",
                        "documentId": "test_doc_123",
                        "elementId": "elem_bolt",
                        "partId": "part_bolt_1",
                        "type": "Part",
                    },
                ]
            }
        }
        massprops = {
            "bodies": [
                {
                    "partId": "part_bracket_1",
                    "mass": [0.5],
                    "volume": [0.0001],
                    "material": {"name": "Aluminum 6061"},
                }
            ],
            "massUnits": "kg",
            "volumeUnits": "m^3",
        }

        async def mock_get(path, **kwargs):
            if "massproperties" in path:
                return massprops
            return assembly_data

        onshape_client.get = AsyncMock(side_effect=mock_get)

        result = await assembly_manager.get_bom(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_instances"] == 3
        assert result["unique_parts"] == 2

        bracket = next(p for p in result["bom"] if p["name"] == "Bracket")
        assert bracket["quantity"] == 2
        assert bracket["part_id"] == "part_bracket_1"
        assert bracket["mass"] == 0.5
        assert bracket["material"] == "Aluminum 6061"

        bolt = next(p for p in result["bom"] if p["name"] == "Bolt M6")
        assert bolt["quantity"] == 1
        assert bolt["part_id"] == "part_bolt_1"

    @pytest.mark.asyncio
    async def test_get_bom_empty_assembly(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test BOM generation for an empty assembly."""
        assembly_data = {"rootAssembly": {"instances": []}}
        onshape_client.get = AsyncMock(return_value=assembly_data)

        result = await assembly_manager.get_bom(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_instances"] == 0
        assert result["unique_parts"] == 0
        assert result["bom"] == []

    @pytest.mark.asyncio
    async def test_get_bom_missing_massprops(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test BOM when mass properties API fails for some parts."""
        assembly_data = {
            "rootAssembly": {
                "instances": [
                    {
                        "id": "i1",
                        "name": "Widget",
                        "documentId": "test_doc_123",
                        "elementId": "elem_widget",
                        "partId": "part_widget",
                        "type": "Part",
                    },
                ]
            }
        }

        async def mock_get(path, **kwargs):
            if "massproperties" in path:
                raise Exception("API error")
            return assembly_data

        onshape_client.get = AsyncMock(side_effect=mock_get)

        result = await assembly_manager.get_bom(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_instances"] == 1
        assert result["unique_parts"] == 1
        part = result["bom"][0]
        assert part["name"] == "Widget"
        assert part["quantity"] == 1
        assert "mass" not in part
