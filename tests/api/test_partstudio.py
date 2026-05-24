"""Unit tests for Part Studio manager."""

import pytest
from unittest.mock import AsyncMock

from onshape_mcp.api.partstudio import PartStudioManager


class TestPartStudioManager:
    """Test PartStudioManager operations."""

    @pytest.fixture
    def partstudio_manager(self, onshape_client):
        """Provide a PartStudioManager instance."""
        return PartStudioManager(onshape_client)

    @pytest.mark.asyncio
    async def test_get_features_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test getting features from a Part Studio."""
        expected_features = {
            "features": [{"id": "feat1", "type": "sketch"}, {"id": "feat2", "type": "extrude"}]
        }

        onshape_client.get = AsyncMock(return_value=expected_features)

        result = await partstudio_manager.get_features(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == expected_features
        onshape_client.get.assert_called_once()

        # Verify correct path construction
        call_args = onshape_client.get.call_args
        path = call_args[0][0]
        assert sample_document_ids["document_id"] in path
        assert sample_document_ids["workspace_id"] in path
        assert sample_document_ids["element_id"] in path
        assert "/features" in path

    @pytest.mark.asyncio
    async def test_add_feature_success(
        self, partstudio_manager, onshape_client, sample_document_ids, sample_feature_response
    ):
        """Test adding a feature to a Part Studio."""
        feature_data = {
            "btType": "BTMFeature-134",
            "feature": {"name": "Test Sketch", "type": "sketch"},
        }

        onshape_client.post = AsyncMock(return_value=sample_feature_response)

        result = await partstudio_manager.add_feature(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_data,
        )

        assert result == sample_feature_response
        onshape_client.post.assert_called_once()

        # Verify feature data was passed correctly
        call_args = onshape_client.post.call_args
        assert call_args[1]["data"] == feature_data

    @pytest.mark.asyncio
    async def test_update_feature_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test updating an existing feature."""
        feature_id = "feat_123"
        updated_data = {"btType": "BTMFeature-134", "feature": {"name": "Updated Feature"}}

        onshape_client.post = AsyncMock(return_value={"updated": True})

        result = await partstudio_manager.update_feature(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_id,
            updated_data,
        )

        assert result == {"updated": True}

        # Verify feature ID is in the path
        call_args = onshape_client.post.call_args
        path = call_args[0][0]
        assert feature_id in path

    @pytest.mark.asyncio
    async def test_delete_feature_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test deleting a feature."""
        feature_id = "feat_to_delete"

        onshape_client.delete = AsyncMock(return_value={"deleted": True})

        result = await partstudio_manager.delete_feature(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_id,
        )

        assert result == {"deleted": True}

        # Verify feature ID is in the path
        call_args = onshape_client.delete.call_args
        path = call_args[0][0]
        assert feature_id in path

    @pytest.mark.asyncio
    async def test_get_parts_success(self, partstudio_manager, onshape_client, sample_document_ids):
        """Test getting parts from a Part Studio."""
        expected_parts = [
            {"name": "Part 1", "partId": "part1"},
            {"name": "Part 2", "partId": "part2"},
        ]

        onshape_client.get = AsyncMock(return_value=expected_parts)

        result = await partstudio_manager.get_parts(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == expected_parts

        # Verify path includes /parts
        call_args = onshape_client.get.call_args
        path = call_args[0][0]
        assert "/parts/" in path

    @pytest.mark.asyncio
    async def test_create_part_studio_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test creating a new Part Studio."""
        name = "New Part Studio"
        expected_response = {"id": "new_ps_id", "name": name}

        onshape_client.post = AsyncMock(return_value=expected_response)

        result = await partstudio_manager.create_part_studio(
            sample_document_ids["document_id"], sample_document_ids["workspace_id"], name
        )

        assert result == expected_response

        # Verify name was passed in the data
        call_args = onshape_client.post.call_args
        assert call_args[1]["data"] == {"name": name}

    @pytest.mark.asyncio
    async def test_api_error_handling(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test that API errors are propagated correctly."""
        onshape_client.get = AsyncMock(side_effect=Exception("API Error"))

        with pytest.raises(Exception) as exc_info:
            await partstudio_manager.get_features(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
            )

        assert "API Error" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_get_plane_id_front(self, partstudio_manager, sample_document_ids):
        """Test getting Front plane ID."""
        plane_id = await partstudio_manager.get_plane_id(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "Front",
        )

        assert plane_id == "JCC"

    @pytest.mark.asyncio
    async def test_get_plane_id_top(self, partstudio_manager, sample_document_ids):
        """Test getting Top plane ID."""
        plane_id = await partstudio_manager.get_plane_id(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "Top",
        )

        assert plane_id == "JDC"

    @pytest.mark.asyncio
    async def test_get_plane_id_right(self, partstudio_manager, sample_document_ids):
        """Test getting Right plane ID."""
        plane_id = await partstudio_manager.get_plane_id(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "Right",
        )

        assert plane_id == "JEC"

    @pytest.mark.asyncio
    async def test_get_plane_id_caching(self, partstudio_manager, sample_document_ids):
        """Test that plane IDs are cached."""
        # First call - should compute and cache
        plane_id1 = await partstudio_manager.get_plane_id(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "Front",
        )

        # Second call - should return cached value
        plane_id2 = await partstudio_manager.get_plane_id(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "Front",
        )

        assert plane_id1 == plane_id2 == "JCC"

        # Verify cache is populated
        cache_key = f"{sample_document_ids['document_id']}_{sample_document_ids['workspace_id']}_{sample_document_ids['element_id']}_Front"
        assert cache_key in partstudio_manager._plane_id_cache

    @pytest.mark.asyncio
    async def test_get_plane_id_invalid_plane(self, partstudio_manager, sample_document_ids):
        """Test that invalid plane name raises ValueError."""
        with pytest.raises(ValueError, match="Invalid plane name"):
            await partstudio_manager.get_plane_id(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
                "InvalidPlane",
            )

    @pytest.mark.asyncio
    async def test_get_part_bounding_box_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test getting bounding box for a specific part."""
        part_id = "JHD"
        expected_bbox = {
            "lowX": -0.01, "lowY": -0.02, "lowZ": -0.03,
            "highX": 0.01, "highY": 0.02, "highZ": 0.03,
        }

        onshape_client.get = AsyncMock(return_value=expected_bbox)

        result = await partstudio_manager.get_part_bounding_box(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            part_id,
        )

        assert result == expected_bbox
        onshape_client.get.assert_called_once()

        call_args = onshape_client.get.call_args
        path = call_args[0][0]
        assert part_id in path
        assert "/boundingboxes" in path

    @pytest.mark.asyncio
    async def test_get_plane_id_cache_different_contexts(self, partstudio_manager):
        """Test that different documents/workspaces get different cache entries."""
        # Different document
        plane_id1 = await partstudio_manager.get_plane_id("doc1", "ws1", "elem1", "Front")

        # Different workspace
        plane_id2 = await partstudio_manager.get_plane_id("doc1", "ws2", "elem1", "Front")

        # Both should be same value but cached separately
        assert plane_id1 == plane_id2 == "JCC"
        assert len(partstudio_manager._plane_id_cache) == 2

    @pytest.mark.asyncio
    async def test_get_body_details_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test getting body details from a Part Studio."""
        expected_response = {
            "bodies": [
                {
                    "id": "JHD",
                    "type": "solid",
                    "faces": [
                        {"id": "JHW", "surface": {"type": "plane", "normal": {"x": 1, "y": 0, "z": 0}}},
                    ],
                }
            ]
        }

        onshape_client.get = AsyncMock(return_value=expected_response)

        result = await partstudio_manager.get_body_details(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == expected_response
        onshape_client.get.assert_called_once()

        call_args = onshape_client.get.call_args
        path = call_args[0][0]
        assert "/bodydetails" in path

    @pytest.mark.asyncio
    async def test_get_feature_tree_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test getting structured feature tree."""
        expected = {
            "features": [
                {"featureId": "f1", "name": "Sketch 1", "featureType": "sketch"},
                {"featureId": "f2", "name": "Extrude 1", "featureType": "extrude"},
            ],
            "featureStates": {"f1": {"featureStatus": "OK"}},
        }
        onshape_client.get = AsyncMock(return_value=expected)

        result = await partstudio_manager.get_feature_tree(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == expected
        assert "/features" in onshape_client.get.call_args[0][0]

    @pytest.mark.asyncio
    async def test_get_feature_details_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test getting details for a single feature."""
        expected = {"featureId": "f1", "name": "Sketch 1", "parameters": []}
        onshape_client.get = AsyncMock(return_value=expected)

        result = await partstudio_manager.get_feature_details(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "f1",
        )

        assert result == expected
        assert "/features/featureid/f1" in onshape_client.get.call_args[0][0]

    @pytest.mark.asyncio
    async def test_get_part_metadata_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test getting part mass properties."""
        expected = {"bodies": [{"id": "JHD", "mass": [{"value": 0.5}]}]}
        onshape_client.get = AsyncMock(return_value=expected)

        result = await partstudio_manager.get_part_metadata(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == expected
        assert "/massproperties" in onshape_client.get.call_args[0][0]

    @pytest.mark.asyncio
    async def test_rename_feature_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test renaming a feature."""
        feature_id = "f1"
        existing = {"featureId": feature_id, "name": "Old Name", "parameters": []}
        onshape_client.get = AsyncMock(return_value=existing)
        onshape_client.post = AsyncMock(return_value={"updated": True})

        result = await partstudio_manager.rename_feature(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_id,
            "New Name",
        )

        assert result == {"updated": True}
        call_args = onshape_client.post.call_args
        assert call_args[1]["data"]["name"] == "New Name"

    @pytest.mark.asyncio
    async def test_suppress_feature_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test suppressing a feature."""
        feature_id = "f1"
        existing = {"featureId": feature_id, "name": "Sketch 1", "suppressed": False}
        onshape_client.get = AsyncMock(return_value=existing)
        onshape_client.post = AsyncMock(return_value={"updated": True})

        result = await partstudio_manager.suppress_feature(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_id,
            suppressed=True,
        )

        assert result == {"updated": True}
        assert onshape_client.post.call_args[1]["data"]["suppressed"] is True

    @pytest.mark.asyncio
    async def test_reorder_features_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test reordering features."""
        all_features = {
            "features": [
                {"featureId": "f1", "name": "A"},
                {"featureId": "f2", "name": "B"},
                {"featureId": "f3", "name": "C"},
            ]
        }
        onshape_client.get = AsyncMock(return_value=all_features)
        onshape_client.post = AsyncMock(return_value={"reordered": True})

        result = await partstudio_manager.reorder_features(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            ["f3", "f1", "f2"],
        )

        assert result == {"reordered": True}
        posted = onshape_client.post.call_args[1]["data"]
        assert posted["btType"] == "BTFeatureDefinitionCall-1406"
        assert [f["featureId"] for f in posted["features"]] == ["f3", "f1", "f2"]

    @pytest.mark.asyncio
    async def test_update_feature_parameters_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test updating feature parameters."""
        feature_id = "f1"
        existing = {
            "featureId": feature_id,
            "parameters": [
                {"parameterId": "depth", "value": 1.0},
                {"parameterId": "radius", "value": 0.1},
            ],
        }
        onshape_client.get = AsyncMock(return_value=existing)
        onshape_client.post = AsyncMock(return_value={"updated": True})

        result = await partstudio_manager.update_feature_parameters(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_id,
            {"depth": 2.0},
        )

        assert result == {"updated": True}
        params = onshape_client.post.call_args[1]["data"]["parameters"]
        depth_param = next(p for p in params if p["parameterId"] == "depth")
        assert depth_param["value"] == 2.0

    @pytest.mark.asyncio
    async def test_cleanup_feature_tree_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test cleaning up feature tree."""
        tree = {
            "features": [
                {"featureId": "f1", "name": "Sketch 1", "featureType": "sketch"},
                {"featureId": "f2", "name": "Extrude 1", "featureType": "extrude"},
                {"featureId": "f3", "name": "Custom Name", "featureType": "fillet"},
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "ERROR"},
                "f3": {"featureStatus": "OK"},
            },
        }
        onshape_client.get = AsyncMock(return_value=tree)
        onshape_client.post = AsyncMock(return_value={"updated": True})

        result = await partstudio_manager.cleanup_feature_tree(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert len(result["renamed"]) == 1  # Sketch 1 renamed
        assert result["renamed"][0]["old"] == "Sketch 1"
        assert len(result["suppressed"]) == 1  # Extrude 1 suppressed (ERROR)

    @pytest.mark.asyncio
    async def test_extract_variable_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test extracting a parameter into a variable."""
        feature_id = "f1"
        existing = {
            "featureId": feature_id,
            "parameters": [
                {"parameterId": "depth", "value": 1.0},
            ],
        }
        onshape_client.get = AsyncMock(return_value=existing)
        onshape_client.post = AsyncMock(return_value={"updated": True})

        result = await partstudio_manager.extract_variable(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_id,
            "depth",
            "wall_thickness",
            "0.5 in",
        )

        assert result["variable"] == "wall_thickness"
        assert result["expression"] == "0.5 in"
        assert result["feature"] == feature_id
        assert result["parameter"] == "depth"

    @pytest.mark.asyncio
    async def test_find_redundant_features_fillets(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test finding redundant adjacent fillets with same radius."""
        tree = {
            "features": [
                {
                    "featureId": "f1",
                    "name": "Fillet 1",
                    "featureType": "fillet",
                    "parameters": [
                        {
                            "parameterId": "radius",
                            "expression": "2 mm",
                            "value": 0.002,
                        },
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e1"]}
                            ],
                        },
                    ],
                },
                {
                    "featureId": "f2",
                    "name": "Fillet 2",
                    "featureType": "fillet",
                    "parameters": [
                        {
                            "parameterId": "radius",
                            "expression": "2 mm",
                            "value": 0.002,
                        },
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e2"]}
                            ],
                        },
                    ],
                },
                {
                    "featureId": "f3",
                    "name": "Chamfer 1",
                    "featureType": "chamfer",
                    "parameters": [],
                },
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
                "f3": {"featureStatus": "OK"},
            },
        }
        onshape_client.get = AsyncMock(return_value=tree)

        result = await partstudio_manager.find_redundant_features(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_candidates"] == 1
        assert result["safe_to_merge"] == 1
        cand = result["candidates"][0]
        assert cand["feature_a"]["id"] == "f1"
        assert cand["feature_b"]["id"] == "f2"
        assert cand["similarity"]["match"] is True
        assert cand["safe_to_merge"] is True

    @pytest.mark.asyncio
    async def test_find_redundant_features_downstream_refs(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test that downstream references make merge unsafe."""
        tree = {
            "features": [
                {
                    "featureId": "f1",
                    "name": "Fillet 1",
                    "featureType": "fillet",
                    "parameters": [
                        {"parameterId": "radius", "expression": "2 mm", "value": 0.002},
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e1"]}
                            ],
                        },
                    ],
                },
                {
                    "featureId": "f2",
                    "name": "Fillet 2",
                    "featureType": "fillet",
                    "parameters": [
                        {"parameterId": "radius", "expression": "2 mm", "value": 0.002},
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e2"]}
                            ],
                        },
                    ],
                },
                {
                    "featureId": "f3",
                    "name": "Extrude 3",
                    "featureType": "extrude",
                    "parameters": [
                        # References f2 in its parameters
                        {"parameterId": "sketch", "featureId": "f2"}
                    ],
                },
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
                "f3": {"featureStatus": "OK"},
            },
        }
        onshape_client.get = AsyncMock(return_value=tree)

        result = await partstudio_manager.find_redundant_features(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_candidates"] == 1
        assert result["safe_to_merge"] == 0
        cand = result["candidates"][0]
        assert cand["safe_to_merge"] is False
        assert len(cand["downstream_references"]) == 1

    @pytest.mark.asyncio
    async def test_find_redundant_features_no_match(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test that different radii are not flagged as redundant."""
        tree = {
            "features": [
                {
                    "featureId": "f1",
                    "name": "Fillet 1",
                    "featureType": "fillet",
                    "parameters": [
                        {"parameterId": "radius", "expression": "2 mm", "value": 0.002}
                    ],
                },
                {
                    "featureId": "f2",
                    "name": "Fillet 2",
                    "featureType": "fillet",
                    "parameters": [
                        {"parameterId": "radius", "expression": "3 mm", "value": 0.003}
                    ],
                },
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
            },
        }
        onshape_client.get = AsyncMock(return_value=tree)

        result = await partstudio_manager.find_redundant_features(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["total_candidates"] == 0

    @pytest.mark.asyncio
    async def test_merge_redundant_features_dry_run(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test merge_redundant_features in dry-run mode."""
        tree = {
            "features": [
                {
                    "featureId": "f1",
                    "name": "Fillet 1",
                    "featureType": "fillet",
                    "parameters": [
                        {"parameterId": "radius", "expression": "2 mm", "value": 0.002},
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e1"]}
                            ],
                        },
                    ],
                },
                {
                    "featureId": "f2",
                    "name": "Fillet 2",
                    "featureType": "fillet",
                    "parameters": [
                        {"parameterId": "radius", "expression": "2 mm", "value": 0.002},
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e2"]}
                            ],
                        },
                    ],
                },
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
            },
        }
        onshape_client.get = AsyncMock(return_value=tree)

        result = await partstudio_manager.merge_redundant_features(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            dry_run=True,
        )

        assert result["dry_run"] is True
        assert result["analysis"]["total_candidates"] == 1
        assert len(result["merged"]) == 0

    @pytest.mark.asyncio
    async def test_merge_redundant_features_actual_merge(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test actual merge of two fillets."""
        tree = {
            "features": [
                {
                    "featureId": "f1",
                    "name": "Fillet 1",
                    "featureType": "fillet",
                    "parameters": [
                        {"parameterId": "radius", "expression": "2 mm", "value": 0.002},
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e1"]}
                            ],
                        },
                    ],
                },
                {
                    "featureId": "f2",
                    "name": "Fillet 2",
                    "featureType": "fillet",
                    "parameters": [
                        {"parameterId": "radius", "expression": "2 mm", "value": 0.002},
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e2"]}
                            ],
                        },
                    ],
                },
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
            },
        }

        # Return tree for feature tree query, individual features for details
        async def mock_get(path, **kwargs):
            if "featureid" in path:
                if "f1" in path:
                    return tree["features"][0]
                elif "f2" in path:
                    return tree["features"][1]
            return tree

        onshape_client.get = AsyncMock(side_effect=mock_get)
        onshape_client.post = AsyncMock(return_value={"updated": True})
        onshape_client.delete = AsyncMock(return_value={"deleted": True})

        result = await partstudio_manager.merge_redundant_features(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            dry_run=False,
        )

        assert result["dry_run"] is False
        assert len(result["merged"]) == 1
        assert result["merged"][0]["type"] == "fillet"
        assert len(result["skipped"]) == 0
        assert len(result["errors"]) == 0
        # Should have updated f1 and deleted f2
        onshape_client.post.assert_called()
        onshape_client.delete.assert_called_once()

    @pytest.mark.asyncio
    async def test_optimize_feature_tree(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test comprehensive feature tree optimization."""
        tree = {
            "features": [
                {
                    "featureId": "f1",
                    "name": "Sketch 1",
                    "featureType": "sketch",
                    "parameters": [],
                },
                {
                    "featureId": "f2",
                    "name": "Extrude 1",
                    "featureType": "extrude",
                    "parameters": [
                        {
                            "btType": "BTMParameterQuantity-147",
                            "parameterId": "depth",
                            "expression": "10 mm",
                            "value": 0.01,
                        }
                    ],
                },
                {
                    "featureId": "f3",
                    "name": "Fillet 1",
                    "featureType": "fillet",
                    "parameters": [
                        {"btType": "BTMParameterQuantity-147", "parameterId": "radius", "expression": "2 mm", "value": 0.002},
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e1"]}
                            ],
                        },
                    ],
                },
                {
                    "featureId": "f4",
                    "name": "Fillet 2",
                    "featureType": "fillet",
                    "parameters": [
                        {"btType": "BTMParameterQuantity-147", "parameterId": "radius", "expression": "2 mm", "value": 0.002},
                        {
                            "parameterId": "entities",
                            "queries": [
                                {"btType": "BTMIndividualQuery-138", "deterministicIds": ["e2"]}
                            ],
                        },
                    ],
                },
                {
                    "featureId": "f5",
                    "name": "Chamfer 1",
                    "featureType": "chamfer",
                    "parameters": [
                        {"btType": "BTMParameterQuantity-147", "parameterId": "width", "expression": "2 mm", "value": 0.002},
                    ],
                },
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
                "f3": {"featureStatus": "OK"},
                "f4": {"featureStatus": "OK"},
                "f5": {"featureStatus": "OK"},
            },
        }
        onshape_client.get = AsyncMock(return_value=tree)
        onshape_client.post = AsyncMock(return_value={"updated": True})

        result = await partstudio_manager.optimize_feature_tree(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        # Should have renamed all generic names: Sketch 1, Extrude 1, Fillet 1, Fillet 2, Chamfer 1
        assert result["summary"]["features_renamed"] == 5
        # Should have found 1 redundant pair (Fillet 1 + Fillet 2)
        assert result["summary"]["redundant_candidates"] == 1
        # Should have found 1 hardcoded value candidate (2 mm appears 3 times: radius, radius, width)
        assert result["summary"]["variable_candidates"] == 1
        assert result["recommendations"]["extract_variables"][0]["expression"] == "2 mm"
        assert result["recommendations"]["extract_variables"][0]["count"] == 3

    @pytest.mark.asyncio
    async def test_optimize_feature_tree_already_clean(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test optimization on an already clean tree."""
        tree = {
            "features": [
                {
                    "featureId": "f1",
                    "name": "Base Profile",
                    "featureType": "sketch",
                    "parameters": [],
                },
                {
                    "featureId": "f2",
                    "name": "Main Extrude",
                    "featureType": "extrude",
                    "parameters": [
                        {
                            "btType": "BTMParameterQuantity-147",
                            "parameterId": "depth",
                            "expression": "#length",
                            "value": 0.01,
                        }
                    ],
                },
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
            },
        }
        onshape_client.get = AsyncMock(return_value=tree)
        onshape_client.post = AsyncMock(return_value={"updated": True})

        result = await partstudio_manager.optimize_feature_tree(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["summary"]["features_renamed"] == 0
        assert result["summary"]["redundant_candidates"] == 0
        assert result["summary"]["variable_candidates"] == 0

    @pytest.mark.asyncio
    async def test_add_feature_from_prompt_hole(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test adding a hole from a natural language prompt."""
        tree = {
            "features": [
                {"featureId": "f1", "name": "Sketch 1", "featureType": "sketch"},
            ]
        }
        onshape_client.get = AsyncMock(return_value=tree)
        onshape_client.post = AsyncMock(return_value={"feature": {"featureId": "new_feat"}})

        result = await partstudio_manager.add_feature_from_prompt(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "Add a 10mm hole on the top face",
        )

        assert result["feature_type"] == "hole"
        assert result["diameter"] == "10.0 mm"
        assert result["plane"] == "Top"
        assert result["feature_id"] == "new_feat"

    @pytest.mark.asyncio
    async def test_add_feature_from_prompt_fillet(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test adding a fillet from a natural language prompt."""
        body_details = {
            "bodies": [
                {
                    "faces": [
                        {
                            "edges": [
                                {"id": "e1"},
                                {"id": "e2"},
                            ]
                        }
                    ]
                }
            ]
        }
        onshape_client.get = AsyncMock(return_value=body_details)
        onshape_client.post = AsyncMock(return_value={"feature": {"featureId": "fillet_feat"}})

        result = await partstudio_manager.add_feature_from_prompt(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "Fillet all edges with 2mm radius",
        )

        assert result["feature_type"] == "fillet"
        assert result["radius"] == "2.0 mm"
        assert result["edges_count"] == 2
        assert result["feature_id"] == "fillet_feat"

    @pytest.mark.asyncio
    async def test_add_feature_from_prompt_unsupported(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test that unsupported descriptions raise an error."""
        with pytest.raises(ValueError) as exc_info:
            await partstudio_manager.add_feature_from_prompt(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
                "Make a 5mm feature",
            )
        assert "Could not determine feature type" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_feature_from_prompt_no_dimension(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test that descriptions without dimensions raise an error."""
        with pytest.raises(ValueError) as exc_info:
            await partstudio_manager.add_feature_from_prompt(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
                "Add a hole",
            )
        assert "No dimension found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_feature_from_prompt_chamfer(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test adding a chamfer from a natural language prompt."""
        body_details = {
            "bodies": [
                {
                    "faces": [
                        {
                            "edges": [
                                {"id": "e1"},
                                {"id": "e2"},
                                {"id": "e3"},
                            ]
                        }
                    ]
                }
            ]
        }
        onshape_client.get = AsyncMock(return_value=body_details)
        onshape_client.post = AsyncMock(return_value={"feature": {"featureId": "chamfer_feat"}})

        result = await partstudio_manager.add_feature_from_prompt(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "Chamfer all edges with 1.5mm distance",
        )

        assert result["feature_type"] == "chamfer"
        assert result["distance"] == "1.5 mm"
        assert result["edges_count"] == 3
        assert result["feature_id"] == "chamfer_feat"

    @pytest.mark.asyncio
    async def test_add_feature_from_prompt_extrude(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test adding an extrude from a natural language prompt."""
        tree = {
            "features": [
                {"featureId": "f1", "name": "Sketch 1", "featureType": "sketch"},
            ]
        }
        onshape_client.get = AsyncMock(return_value=tree)
        onshape_client.post = AsyncMock(return_value={"feature": {"featureId": "extrude_feat"}})

        result = await partstudio_manager.add_feature_from_prompt(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "Extrude 25mm",
        )

        assert result["feature_type"] == "extrude"
        assert result["depth"] == "25.0 mm"
        assert result["sketch_feature_id"] == "f1"
        assert result["feature_id"] == "extrude_feat"

    @pytest.mark.asyncio
    async def test_add_feature_from_prompt_no_edges(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test chamfer when no edges are found."""
        body_details = {"bodies": []}
        onshape_client.get = AsyncMock(return_value=body_details)

        with pytest.raises(ValueError, match="No edges found"):
            await partstudio_manager.add_feature_from_prompt(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
                "Chamfer all edges with 1mm",
            )

    @pytest.mark.asyncio
    async def test_add_feature_from_prompt_no_sketch(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test extrude when no sketch is found."""
        tree = {"features": []}
        onshape_client.get = AsyncMock(return_value=tree)

        with pytest.raises(ValueError, match="No sketch found"):
            await partstudio_manager.add_feature_from_prompt(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
                "Extrude 10mm",
            )


    @pytest.mark.asyncio
    async def test_get_configurations_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test getting configurations from a Part Studio."""
        expected_config = {
            "configuration": "List_xSRb1ZP4Dcr7fZ=Default",
            "configurationParameters": [
                {
                    "parameterId": "List_xSRb1ZP4Dcr7fZ",
                    "type": "LIST",
                    "name": "Size",
                    "options": ["Default", "Small", "Large"],
                    "defaultValue": "Default",
                },
                {
                    "parameterId": "Length_Bx4",
                    "type": "LENGTH",
                    "name": "Length",
                    "defaultValue": "0.1 m",
                },
            ],
        }

        onshape_client.get = AsyncMock(return_value=expected_config)

        result = await partstudio_manager.get_configurations(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result == expected_config
        onshape_client.get.assert_called_once()

        call_args = onshape_client.get.call_args
        path = call_args[0][0]
        assert "/configurations" in path
        assert sample_document_ids["document_id"] in path
        assert sample_document_ids["workspace_id"] in path
        assert sample_document_ids["element_id"] in path

    @pytest.mark.asyncio
    async def test_set_configuration_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test setting a configuration on a Part Studio."""
        expected_response = {"configuration": "List_xSRb1ZP4Dcr7fZ=Small"}

        onshape_client.post = AsyncMock(return_value=expected_response)

        result = await partstudio_manager.set_configuration(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "List_xSRb1ZP4Dcr7fZ=Small",
        )

        assert result == expected_response
        onshape_client.post.assert_called_once()

        call_args = onshape_client.post.call_args
        path = call_args[0][0]
        data = call_args[1].get("data") or call_args[1].get("kwargs", {}).get("data", {})
        assert "/configurations" in path
        assert sample_document_ids["document_id"] in path
        assert data == {"configuration": "List_xSRb1ZP4Dcr7fZ=Small"}

    @pytest.mark.asyncio
    async def test_get_configurations_no_parameters(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test getting configurations when no parameters exist."""
        expected_config = {"configuration": "", "configurationParameters": []}

        onshape_client.get = AsyncMock(return_value=expected_config)

        result = await partstudio_manager.get_configurations(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["configurationParameters"] == []
        assert result["configuration"] == ""


    @pytest.mark.asyncio
    async def test_analyze_feature_tree_healthy(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test health analysis on a clean feature tree."""
        tree_data = {
            "features": [
                {"featureId": "f1", "name": "Sketch1", "typeName": "sketch", "parameters": []},
                {"featureId": "f2", "name": "Extrude1", "typeName": "extrude", "parameters": [
                    {"btType": "BTMParameterQuantity-147", "parameterId": "depth", "expression": "#height", "value": 10},
                ]},
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
            },
        }
        metadata = {
            "bodies": [
                {"id": "b1", "name": "Part1", "mass": [{"value": 0.5}]},
            ]
        }
        variables = [{"name": "height", "expression": "10 mm"}]

        onshape_client.get = AsyncMock(side_effect=[tree_data, metadata, variables, tree_data])

        result = await partstudio_manager.analyze_feature_tree(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["feature_count"] == 2
        assert result["score"] == 100
        assert result["parts_count"] == 1
        assert result["variables_count"] == 1
        assert result["error_features"] == []
        assert result["suppressed_features"] == []
        assert result["hardcoded_values"] == []
        assert any("healthy" in w.lower() for w in result["warnings"])

    @pytest.mark.asyncio
    async def test_analyze_feature_tree_with_issues(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test health analysis finds errors, redundancies, and hardcoded values."""
        tree_data = {
            "features": [
                {"featureId": "f1", "name": "Fillet1", "typeName": "fillet", "parameters": [
                    {"btType": "BTMParameterQuantity-147", "parameterId": "radius", "expression": "2 mm", "value": 0.002},
                ]},
                {"featureId": "f2", "name": "Fillet2", "typeName": "fillet", "parameters": [
                    {"btType": "BTMParameterQuantity-147", "parameterId": "radius", "expression": "2 mm", "value": 0.002},
                ]},
                {"featureId": "f3", "name": "Broken", "typeName": "extrude", "parameters": [], "suppressed": True},
                {"featureId": "f4", "name": "ErrorFeat", "typeName": "sketch", "parameters": []},
            ],
            "featureStates": {
                "f1": {"featureStatus": "OK"},
                "f2": {"featureStatus": "OK"},
                "f3": {"featureStatus": "SUPPRESSED"},
                "f4": {"featureStatus": "ERROR"},
            },
        }
        metadata = {"bodies": []}
        variables = []

        onshape_client.get = AsyncMock(side_effect=[tree_data, metadata, variables, tree_data])

        result = await partstudio_manager.analyze_feature_tree(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["feature_count"] == 4
        assert result["error_features"] == ["ErrorFeat"]
        assert "Broken" in result["suppressed_features"]
        assert len(result["hardcoded_values"]) >= 1
        assert result["score"] < 100
        assert any("ERROR" in w for w in result["warnings"])
        assert any("suppressed" in w.lower() for w in result["warnings"])

    @pytest.mark.asyncio
    async def test_analyze_feature_tree_empty(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test health analysis on an empty Part Studio."""
        tree_data = {"features": [], "featureStates": {}}
        metadata = {"bodies": []}
        variables = []

        onshape_client.get = AsyncMock(side_effect=[tree_data, metadata, variables, tree_data])

        result = await partstudio_manager.analyze_feature_tree(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["feature_count"] == 0
        assert result["score"] == 100
        assert result["parts_count"] == 0
        assert result["variables_count"] == 0

    @pytest.mark.asyncio
    async def test_create_sketch_on_geometry_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test creating a sketch on a face from an existing feature."""
        # First call: FeatureScript face query
        face_result = {
            "result": {
                "value": [
                    {"area": 0.01, "query": "FACE_QUERY_1"},
                    {"area": 0.05, "query": "FACE_QUERY_2"},
                ]
            }
        }
        # Second call: add_feature
        add_result = {"feature": {"featureId": "sketch_on_geom_1"}}

        onshape_client.post = AsyncMock(side_effect=[face_result, add_result])

        result = await partstudio_manager.create_sketch_on_geometry(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            name="Sketch on Face",
            source_feature_id="extrude_1",
            sketch_data={"entities": [], "constraints": []},
        )

        assert result["source_feature_id"] == "extrude_1"
        assert result["face_query"] == "FACE_QUERY_2"  # largest face
        assert result["face_area"] == 0.05

    @pytest.mark.asyncio
    async def test_create_sketch_on_geometry_no_faces(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test error when source feature has no faces."""
        onshape_client.post = AsyncMock(return_value={"result": {"value": []}})

        with pytest.raises(ValueError, match="No faces found for feature"):
            await partstudio_manager.create_sketch_on_geometry(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
                name="Sketch on Face",
                source_feature_id="missing_feature",
                sketch_data={"entities": [], "constraints": []},
            )

    @pytest.mark.asyncio
    async def test_create_sketch_on_geometry_empty_query(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test error when face query is empty."""
        face_result = {
            "result": {
                "value": [
                    {"area": 0.01, "query": ""},
                ]
            }
        }
        onshape_client.post = AsyncMock(return_value=face_result)

        with pytest.raises(ValueError, match="Could not determine face query"):
            await partstudio_manager.create_sketch_on_geometry(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
                name="Sketch on Face",
                source_feature_id="extrude_1",
                sketch_data={"entities": [], "constraints": []},
            )

    @pytest.mark.asyncio
    async def test_group_features_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test grouping features into a named folder."""
        expected = {"feature": {"featureId": "group_1", "name": "My Group"}}
        onshape_client.post = AsyncMock(return_value=expected)

        result = await partstudio_manager.group_features(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            name="My Group",
            feature_ids=["f1", "f2", "f3"],
        )

        assert result == expected
        call_args = onshape_client.post.call_args
        assert "/features" in call_args[0][0]
        data = call_args[1]["data"]
        assert data["feature"]["featureType"] == "group"
        assert data["feature"]["name"] == "My Group"
        queries = data["feature"]["parameters"][0]["queries"]
        assert len(queries) == 3
        assert "qCreatedBy(makeId('f1'))" in queries[0]["query"]

    @pytest.mark.asyncio
    async def test_update_sketch_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test updating an existing sketch feature."""
        features_data = {
            "features": [
                {
                    "featureId": "sketch_1",
                    "btType": "BTMSketch-151",
                    "featureType": "newSketch",
                    "name": "Original Sketch",
                    "suppressed": False,
                    "parameters": [],
                    "entities": [{"entityId": "line1"}],
                    "constraints": [],
                }
            ]
        }
        onshape_client.get = AsyncMock(return_value=features_data)
        onshape_client.post = AsyncMock(return_value={"feature": {"featureId": "sketch_1"}})

        new_entities = [{"entityId": "line2"}, {"entityId": "line3"}]
        result = await partstudio_manager.update_sketch(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_id="sketch_1",
            entities=new_entities,
        )

        assert result["feature"]["featureId"] == "sketch_1"
        call_args = onshape_client.post.call_args
        assert call_args[1]["data"]["feature"]["entities"] == new_entities

    @pytest.mark.asyncio
    async def test_update_sketch_not_found(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test update_sketch when feature doesn't exist."""
        features_data = {"features": []}
        onshape_client.get = AsyncMock(return_value=features_data)

        with pytest.raises(ValueError, match="Sketch feature missing_sketch not found"):
            await partstudio_manager.update_sketch(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
                feature_id="missing_sketch",
                entities=[],
            )

    @pytest.mark.asyncio
    async def test_update_sketch_preserve_constraints(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test update_sketch preserves constraints when only entities change."""
        features_data = {
            "features": [
                {
                    "featureId": "sketch_1",
                    "btType": "BTMSketch-151",
                    "featureType": "newSketch",
                    "name": "Sketch",
                    "suppressed": False,
                    "parameters": [],
                    "entities": [{"entityId": "line1"}],
                    "constraints": [{"constraintType": "COINCIDENT"}],
                }
            ]
        }
        onshape_client.get = AsyncMock(return_value=features_data)
        onshape_client.post = AsyncMock(return_value={"feature": {"featureId": "sketch_1"}})

        await partstudio_manager.update_sketch(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            feature_id="sketch_1",
            entities=[{"entityId": "line2"}],
        )

        call_args = onshape_client.post.call_args
        assert call_args[1]["data"]["feature"]["constraints"] == [{"constraintType": "COINCIDENT"}]

    @pytest.mark.asyncio
    async def test_execute_featurescript_success(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test executing custom FeatureScript."""
        responses = [
            {"id": "fs_123"},  # create feature studio (post 1)
            {"success": True},  # write content (post 2)
            {"feature": {"featureId": "feat_123"}},  # add custom feature via add_feature (post 3)
        ]
        onshape_client.post = AsyncMock(side_effect=responses)
        onshape_client.get = AsyncMock(return_value={"namespace": "TestNS"})

        result = await partstudio_manager.execute_featurescript(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            featurescript_code="export const myFeature = defineFeature(context is Context, queries) { };",
            feature_name="My Custom Feature",
        )

        assert result["feature"]["featureId"] == "feat_123"
        assert onshape_client.post.call_count == 3

    @pytest.mark.asyncio
    async def test_execute_featurescript_missing_export(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test execute_featurescript requires export const ... = defineFeature."""
        responses = [
            {"id": "fs_123"},  # create feature studio
            {"success": True},  # write content
        ]
        onshape_client.post = AsyncMock(side_effect=responses)
        onshape_client.get = AsyncMock(return_value={"namespace": "TestNS"})

        with pytest.raises(ValueError, match="export const"):
            await partstudio_manager.execute_featurescript(
                sample_document_ids["document_id"],
                sample_document_ids["workspace_id"],
                sample_document_ids["element_id"],
                featurescript_code="function badCode() { }",
            )

    @pytest.mark.asyncio
    async def test_get_feature_details_api_call(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test get_feature_details makes correct API call."""
        expected = {"featureId": "f1", "name": "Feature1", "parameters": []}
        onshape_client.get = AsyncMock(return_value=expected)

        result = await partstudio_manager.get_feature_details(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
            "f1",
        )

        assert result == expected
        call_args = onshape_client.get.call_args
        assert "/features/featureid/f1" in call_args[0][0]

    @pytest.mark.asyncio
    async def test_cleanup_feature_tree_no_changes(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test cleanup when tree is already clean."""
        tree_data = {
            "features": [
                {"featureId": "f1", "name": "GoodName", "featureType": "sketch", "parameters": []},
            ],
            "featureStates": {"f1": {"featureStatus": "OK"}},
        }
        onshape_client.get = AsyncMock(return_value=tree_data)

        result = await partstudio_manager.cleanup_feature_tree(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            sample_document_ids["element_id"],
        )

        assert result["renamed"] == []
        assert result["suppressed"] == []

    @pytest.mark.asyncio
    async def test_create_part_studio_success_returns_result(
        self, partstudio_manager, onshape_client, sample_document_ids
    ):
        """Test create_part_studio returns API response."""
        expected = {"elementId": "elem_new", "name": "New Studio"}
        onshape_client.post = AsyncMock(return_value=expected)

        result = await partstudio_manager.create_part_studio(
            sample_document_ids["document_id"],
            sample_document_ids["workspace_id"],
            "New Studio",
        )

        assert result == expected
        call_args = onshape_client.post.call_args
        assert call_args[1]["data"]["name"] == "New Studio"
