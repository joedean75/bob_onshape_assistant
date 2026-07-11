"""Unit tests for assembly mate analysis."""

import pytest
from unittest.mock import AsyncMock

from onshape_mcp.api.assemblies import AssemblyManager


class TestAssemblyAnalysis:
    """Test AssemblyManager.analyze_assembly."""

    @pytest.fixture
    def assembly_manager(self, onshape_client):
        """Provide an AssemblyManager instance."""
        return AssemblyManager(onshape_client)

    @pytest.mark.asyncio
    async def test_analyze_assembly_with_mates_and_unmated(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test analysis finds mates, types, and unmated parts."""
        assembly_def = {
            "rootAssembly": {
                "instances": [
                    {"id": "i1", "name": "Base", "documentId": "d1", "elementId": "e1", "partId": "p1"},
                    {"id": "i2", "name": "Arm", "documentId": "d1", "elementId": "e2", "partId": "p2"},
                    {"id": "i3", "name": "Floating_Part", "documentId": "d1", "elementId": "e3", "partId": "p3"},
                ],
                "features": [
                    {
                        "featureId": "mate1",
                        "name": "Base-Arm",
                        "typeName": "mate",
                        "matedEntities": [
                            {"matedOccurrence": ["i1"]},
                            {"matedOccurrence": ["i2"]},
                        ],
                    },
                ],
            }
        }
        feature_detail = {
            "features": [
                {
                    "featureId": "mate1",
                    "parameters": [
                        {"parameterId": "mateType", "value": "FASTENED"},
                    ],
                },
            ]
        }

        onshape_client.get = AsyncMock(side_effect=[assembly_def, feature_detail])

        result = await assembly_manager.analyze_assembly(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_instances"] == 3
        assert result["total_mates"] == 1
        assert result["mate_type_summary"]["FASTENED"] == 1
        assert result["mated_count"] == 2
        assert result["unmated_count"] == 1
        assert len(result["unmated_parts"]) == 1
        assert result["unmated_parts"][0]["instance_id"] == "i3"
        assert result["unmated_parts"][0]["name"] == "Floating_Part"
        assert len(result["warnings"]) >= 1
        assert any("unmated" in w.lower() for w in result["warnings"])

    @pytest.mark.asyncio
    async def test_analyze_assembly_fully_mated(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test analysis when all parts have at least one mate."""
        assembly_def = {
            "rootAssembly": {
                "instances": [
                    {"id": "i1", "name": "A", "documentId": "d1", "elementId": "e1", "partId": "p1"},
                    {"id": "i2", "name": "B", "documentId": "d1", "elementId": "e2", "partId": "p2"},
                ],
                "features": [
                    {
                        "featureId": "mate1",
                        "name": "A-B",
                        "typeName": "mate",
                        "matedEntities": [
                            {"matedOccurrence": ["i1"]},
                            {"matedOccurrence": ["i2"]},
                        ],
                    },
                ],
            }
        }
        feature_detail = {
            "features": [
                {
                    "featureId": "mate1",
                    "parameters": [
                        {"parameterId": "mateType", "value": "REVOLUTE"},
                    ],
                },
            ]
        }

        onshape_client.get = AsyncMock(side_effect=[assembly_def, feature_detail])

        result = await assembly_manager.analyze_assembly(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_instances"] == 2
        assert result["total_mates"] == 1
        assert result["mate_type_summary"]["REVOLUTE"] == 1
        assert result["mated_count"] == 2
        assert result["unmated_count"] == 0
        assert result["unmated_parts"] == []

    @pytest.mark.asyncio
    async def test_analyze_assembly_no_mates(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test analysis when there are no mates at all."""
        assembly_def = {
            "rootAssembly": {
                "instances": [
                    {"id": "i1", "name": "Solo", "documentId": "d1", "elementId": "e1", "partId": "p1"},
                ],
                "features": [],
            }
        }
        feature_detail = {"features": []}

        onshape_client.get = AsyncMock(side_effect=[assembly_def, feature_detail])

        result = await assembly_manager.analyze_assembly(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_instances"] == 1
        assert result["total_mates"] == 0
        assert result["mated_count"] == 0
        assert result["unmated_count"] == 1
        assert len(result["unmated_parts"]) == 1
        assert result["unmated_parts"][0]["name"] == "Solo"

    @pytest.mark.asyncio
    async def test_analyze_assembly_multiple_mate_types(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test correct counting of multiple mate types."""
        assembly_def = {
            "rootAssembly": {
                "instances": [
                    {"id": "i1", "name": "Base", "documentId": "d1", "elementId": "e1", "partId": "p1"},
                    {"id": "i2", "name": "Slider", "documentId": "d1", "elementId": "e2", "partId": "p2"},
                    {"id": "i3", "name": "Hinge", "documentId": "d1", "elementId": "e3", "partId": "p3"},
                ],
                "features": [
                    {
                        "featureId": "mate1",
                        "name": "Slider",
                        "typeName": "mate",
                        "matedEntities": [
                            {"matedOccurrence": ["i1"]},
                            {"matedOccurrence": ["i2"]},
                        ],
                    },
                    {
                        "featureId": "mate2",
                        "name": "Hinge",
                        "typeName": "mate",
                        "matedEntities": [
                            {"matedOccurrence": ["i1"]},
                            {"matedOccurrence": ["i3"]},
                        ],
                    },
                ],
            }
        }
        feature_detail = {
            "features": [
                {
                    "featureId": "mate1",
                    "parameters": [
                        {"parameterId": "mateType", "value": "SLIDER"},
                    ],
                },
                {
                    "featureId": "mate2",
                    "parameters": [
                        {"parameterId": "mateType", "value": "REVOLUTE"},
                    ],
                },
            ]
        }

        onshape_client.get = AsyncMock(side_effect=[assembly_def, feature_detail])

        result = await assembly_manager.analyze_assembly(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_mates"] == 2
        assert result["mate_type_summary"]["SLIDER"] == 1
        assert result["mate_type_summary"]["REVOLUTE"] == 1
        assert result["mated_count"] == 3
        assert result["unmated_count"] == 0
        assert len(result["connectivity"]["i1"]) == 2
        assert "i2" in result["connectivity"]["i1"]
        assert "i3" in result["connectivity"]["i1"]

    @pytest.mark.asyncio
    async def test_analyze_assembly_isolated_subgraphs_branch(
        self, assembly_manager, onshape_client, sample_document_ids
    ):
        """Test the isolated sub-graphs check path (outer condition hit, inner is unreachable)."""
        assembly_def = {
            "rootAssembly": {
                "instances": [
                    {"id": "i1", "name": "Base", "documentId": "d1", "elementId": "e1", "partId": "p1"},
                    {"id": "i2", "name": "Arm", "documentId": "d1", "elementId": "e2", "partId": "p2"},
                    {"id": "i3", "name": "Floater", "documentId": "d1", "elementId": "e3", "partId": "p3"},
                ],
                "features": [
                    {
                        "featureId": "mate1",
                        "name": "Base-Arm",
                        "typeName": "mate",
                        "matedEntities": [
                            {"matedOccurrence": ["i1"]},
                            {"matedOccurrence": ["i2"]},
                        ],
                    },
                ],
            }
        }
        feature_detail = {
            "features": [
                {
                    "featureId": "mate1",
                    "parameters": [
                        {"parameterId": "mateType", "value": "FASTENED"},
                    ],
                },
            ]
        }

        onshape_client.get = AsyncMock(side_effect=[assembly_def, feature_detail])

        result = await assembly_manager.analyze_assembly(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        # i1 and i2 are connected, i3 is unmated — no instance is both mated and not in connectivity,
        # so the isolated warning should not appear.
        assert result["mated_count"] == 2
        assert result["unmated_count"] == 1
        assert not any("isolated" in w.lower() for w in result["warnings"])
