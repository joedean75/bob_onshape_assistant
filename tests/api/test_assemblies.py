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

    @pytest.mark.asyncio
    async def test_delete_instance(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test deleting an instance from an assembly."""
        onshape_client.delete = AsyncMock(return_value={"success": True})

        result = await assembly_manager.delete_instance(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "instance_123",
        )

        assert result == {"success": True}
        call_args = onshape_client.delete.call_args
        assert "/instance/nodeid/" in call_args[0][0]
        assert "instance_123" in call_args[0][0]

    @pytest.mark.asyncio
    async def test_transform_occurrences(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test transforming occurrences in an assembly."""
        onshape_client.post = AsyncMock(return_value={"transforms": []})

        occurrences = [
            {
                "path": ["i1"],
                "transform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1, 2, 3, 1],
            }
        ]
        result = await assembly_manager.transform_occurrences(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            occurrences,
        )

        assert result == {"transforms": []}
        call_args = onshape_client.post.call_args
        assert "/occurrencetransforms" in call_args[0][0]
        assert call_args[1]["data"]["isRelative"] is True

    @pytest.mark.asyncio
    async def test_add_feature(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test adding a feature to an assembly."""
        expected = {"feature": {"featureId": "feat_123"}}
        onshape_client.post = AsyncMock(return_value=expected)

        feature_data = {"feature": {"featureType": "mate", "name": "Mate 1"}}
        result = await assembly_manager.add_feature(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_data,
        )

        assert result == expected
        call_args = onshape_client.post.call_args
        assert "/features" in call_args[0][0]
        assert call_args[1]["data"] == feature_data

    @pytest.mark.asyncio
    async def test_delete_feature(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test deleting a feature from an assembly."""
        onshape_client.delete = AsyncMock(return_value={"success": True})

        result = await assembly_manager.delete_feature(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "feat_123",
        )

        assert result == {"success": True}
        call_args = onshape_client.delete.call_args
        assert "/features/" in call_args[0][0]
        assert "feat_123" in call_args[0][0]

    @pytest.mark.asyncio
    async def test_get_features(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test getting assembly features."""
        expected = {
            "features": [
                {"featureId": "f1", "featureType": "mate", "name": "Mate1"},
                {"featureId": "f2", "featureType": "mate", "name": "Mate2"},
            ]
        }
        onshape_client.get = AsyncMock(return_value=expected)

        result = await assembly_manager.get_features(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == expected
        call_args = onshape_client.get.call_args
        assert "/features" in call_args[0][0]

    @pytest.mark.asyncio
    async def test_analyze_assembly(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test assembly analysis."""
        assembly_data = {
            "rootAssembly": {
                "instances": [
                    {"id": "i1", "name": "Part A", "type": "Part"},
                    {"id": "i2", "name": "Part B", "type": "Part"},
                ],
                "features": [
                    {"featureId": "f1", "typeName": "mate", "name": "Mate1", "matedEntities": [{"matedOccurrence": ["i1"]}, {"matedOccurrence": ["i2"]}]},
                ],
            }
        }
        features_data = {
            "features": [
                {"featureId": "f1", "parameters": [{"parameterId": "mateType", "value": "FASTENED"}]},
            ]
        }

        call_count = [0]
        async def mock_get(path, **kwargs):
            call_count[0] += 1
            if "features" in path and "featureid" not in path:
                return features_data
            return assembly_data

        onshape_client.get = AsyncMock(side_effect=mock_get)

        result = await assembly_manager.analyze_assembly(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_instances"] == 2
        assert result["total_mates"] == 1
        assert result["mate_type_summary"]["FASTENED"] == 1
        assert len(result["unmated_parts"]) == 0

    @pytest.mark.asyncio
    async def test_analyze_assembly_unmated_parts(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test analyze_assembly identifies unmated parts."""
        assembly_data = {
            "rootAssembly": {
                "instances": [
                    {"id": "i1", "name": "Part A", "type": "Part"},
                    {"id": "i2", "name": "Part B", "type": "Part"},
                ],
                "features": [],
            }
        }
        features_data = {"features": []}

        async def mock_get(path, **kwargs):
            if "features" in path and "featureid" not in path:
                return features_data
            return assembly_data

        onshape_client.get = AsyncMock(side_effect=mock_get)

        result = await assembly_manager.analyze_assembly(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_instances"] == 2
        assert result["total_mates"] == 0
        assert len(result["unmated_parts"]) == 2
        assert len(result["warnings"]) > 0

    @pytest.mark.asyncio
    async def test_get_bom_non_dict_response(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test get_bom handles non-dict assembly response gracefully."""
        onshape_client.get = AsyncMock(return_value="error: not found")

        result = await assembly_manager.get_bom(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert "error" in result
        assert result["total_instances"] == 0
        assert result["bom"] == []


    @pytest.mark.asyncio
    async def test_get_assembly_definition(self, assembly_manager, onshape_client, sample_document_ids):
        """Test getting assembly definition."""
        onshape_client.get = AsyncMock(return_value={
            "rootAssembly": {"instances": [], "features": []}
        })

        doc_id, ws_id, elem_id = sample_document_ids
        result = await assembly_manager.get_assembly_definition(doc_id, ws_id, elem_id)

        assert "rootAssembly" in result
        onshape_client.get.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_assembly(self, assembly_manager, onshape_client, sample_document_ids):
        """Test creating a new assembly."""
        onshape_client.post = AsyncMock(return_value={"id": "new_asm_1", "name": "Test Assembly"})

        doc_id, ws_id, _ = sample_document_ids
        result = await assembly_manager.create_assembly(doc_id, ws_id, "Test Assembly")

        assert result["id"] == "new_asm_1"
        onshape_client.post.assert_called_once()

    @pytest.mark.asyncio
    async def test_add_instance_part_studio(self, assembly_manager, onshape_client, sample_document_ids):
        """Test adding a Part Studio instance to an assembly."""
        onshape_client.post = AsyncMock(return_value={"success": True})

        doc_id, ws_id, elem_id = sample_document_ids
        result = await assembly_manager.add_instance(
            doc_id, ws_id, elem_id, "ps_elem_1", part_id=None, is_assembly=False
        )

        assert result["success"] is True
        call_args = onshape_client.post.call_args[1]["data"]
        assert call_args["isWholePartStudio"] is True

    @pytest.mark.asyncio
    async def test_add_instance_assembly(self, assembly_manager, onshape_client, sample_document_ids):
        """Test adding an Assembly instance to an assembly."""
        onshape_client.post = AsyncMock(return_value={"success": True})

        doc_id, ws_id, elem_id = sample_document_ids
        result = await assembly_manager.add_instance(
            doc_id, ws_id, elem_id, "asm_elem_1", is_assembly=True
        )

        assert result["success"] is True
        call_args = onshape_client.post.call_args[1]["data"]
        assert call_args["isAssembly"] is True

    @pytest.mark.asyncio
    async def test_enhanced_bom(self, assembly_manager, onshape_client, sample_document_ids):
        """Test enhanced BOM with metadata."""
        onshape_client.get = AsyncMock(return_value={
            "properties": [
                {"name": "part number", "value": "PN-12345"},
                {"name": "supplier", "value": "Acme Corp"},
                {"name": "cost", "value": "5.50"},
                {"name": "lead time", "value": "14"},
            ]
        })

        # We need to mock get_bom since enhanced_bom calls it
        assembly_manager.get_bom = AsyncMock(return_value={
            "bom": [
                {
                    "name": "Bracket",
                    "quantity": 2,
                    "part_id": "p1",
                    "material": "Aluminum",
                    "mass": 0.5,
                    "document_id": "test_doc_123",
                    "element_id": "elem_bracket",
                }
            ],
            "total_instances": 2,
            "unique_parts": 1,
        })

        doc_id, ws_id, elem_id = sample_document_ids
        result = await assembly_manager.enhanced_bom(doc_id, ws_id, elem_id, include_costs=True)

        assert result["unique_parts"] == 1
        assert len(result["bom"]) == 1
        item = result["bom"][0]
        assert item["part_number"] == "PN-12345"
        assert item["supplier"] == "Acme Corp"
        assert item["cost_per_unit"] == 5.50
        assert item["lead_time_days"] == 14

    @pytest.mark.asyncio
    async def test_bom_export_csv(self, assembly_manager, onshape_client, sample_document_ids):
        """Test BOM CSV export."""
        assembly_manager.get_bom = AsyncMock(return_value={
            "bom": [
                {"name": "Bracket", "quantity": 2, "part_id": "p1", "material": "Aluminum"},
                {"name": "Bolt", "quantity": 8, "part_id": "p2"},
            ],
            "total_instances": 10,
            "unique_parts": 2,
        })

        doc_id, ws_id, elem_id = sample_document_ids
        csv = await assembly_manager.bom_export_csv(doc_id, ws_id, elem_id)

        assert "Bracket" in csv
        assert "Bolt" in csv
        assert "2" in csv
