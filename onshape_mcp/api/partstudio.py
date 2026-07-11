"""Part Studio management for Onshape."""

import re
from typing import Any, Dict, List, Optional
from .client import OnshapeClient
from ..analysis.geometry_resolver import GeometryResolver


class PartStudioManager:
    """Manager for Onshape Part Studios."""

    def __init__(self, client: OnshapeClient):
        """Initialize the Part Studio manager.

        Args:
            client: Onshape API client
        """
        self.client = client
        self._plane_id_cache: Dict[str, str] = {}

    async def get_features(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Get all features from a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            Features data
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/features"
        return await self.client.get(path)

    async def get_configurations(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Get all configurations for a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            Configuration data including current configuration and available options
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/configurations"
        return await self.client.get(path)

    async def set_configuration(
        self, document_id: str, workspace_id: str, element_id: str, configuration: str
    ) -> Dict[str, Any]:
        """Set the active configuration for a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            configuration: Configuration string (e.g., "List_xSRb1ZP4Dcr7fZ=Default")

        Returns:
            API response
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/configurations"
        return await self.client.post(path, data={"configuration": configuration})

    async def add_feature(
        self, document_id: str, workspace_id: str, element_id: str, feature_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Add a feature to a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_data: Feature definition JSON

        Returns:
            API response
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/features"
        return await self.client.post(path, data=feature_data)

    async def update_feature(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        feature_id: str,
        feature_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Update an existing feature in a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_id: Feature ID to update
            feature_data: Updated feature definition JSON

        Returns:
            API response
        """
        path = (
            f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}"
            f"/features/featureid/{feature_id}"
        )
        return await self.client.post(path, data=feature_data)

    async def delete_feature(
        self, document_id: str, workspace_id: str, element_id: str, feature_id: str
    ) -> Dict[str, Any]:
        """Delete a feature from a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_id: Feature ID to delete

        Returns:
            API response
        """
        path = (
            f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}"
            f"/features/featureid/{feature_id}"
        )
        return await self.client.delete(path)

    async def get_parts(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> List[Dict[str, Any]]:
        """Get all parts in a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            List of parts
        """
        path = f"/api/v9/parts/d/{document_id}/w/{workspace_id}/e/{element_id}"
        response = await self.client.get(path)
        return response  # type: ignore[return-value]

    async def get_part_bounding_box(
        self, document_id: str, workspace_id: str, element_id: str, part_id: str
    ) -> Dict[str, Any]:
        """Get the bounding box for a specific part.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            part_id: Part ID

        Returns:
            Bounding box with lowX/Y/Z and highX/Y/Z in meters
        """
        path = (
            f"/api/v6/parts/d/{document_id}/w/{workspace_id}"
            f"/e/{element_id}/partid/{part_id}/boundingboxes"
        )
        return await self.client.get(path)

    async def update_sketch(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        feature_id: str,
        entities: Optional[List[Dict[str, Any]]] = None,
        constraints: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Update an existing sketch feature with new entities and/or constraints.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_id: Sketch feature ID to update
            entities: New sketch entities (replaces existing if provided)
            constraints: New sketch constraints (replaces existing if provided)

        Returns:
            API response
        """
        # First, get the current feature to preserve its structure
        features = await self.get_features(document_id, workspace_id, element_id)
        feature_list = features.get("features", [])

        target_feature = None
        for feat in feature_list:
            if feat.get("featureId") == feature_id or feat.get("id") == feature_id:
                target_feature = feat
                break

        if target_feature is None:
            raise ValueError(f"Sketch feature {feature_id} not found")

        # Build update payload preserving the sketch structure
        update_data = {
            "feature": {
                "btType": target_feature.get("btType", "BTMSketch-151"),
                "featureType": target_feature.get("featureType", "newSketch"),
                "featureId": feature_id,
                "name": target_feature.get("name", "Sketch"),
                "suppressed": target_feature.get("suppressed", False),
                "parameters": target_feature.get("parameters", []),
            }
        }

        if entities is not None:
            update_data["feature"]["entities"] = entities
        else:
            update_data["feature"]["entities"] = target_feature.get("entities", [])

        if constraints is not None:
            update_data["feature"]["constraints"] = constraints
        else:
            update_data["feature"]["constraints"] = target_feature.get("constraints", [])

        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/features/featureid/{feature_id}"
        return await self.client.post(path, data=update_data)

    async def create_part_studio(
        self, document_id: str, workspace_id: str, name: str
    ) -> Dict[str, Any]:
        """Create a new Part Studio in a document.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            name: Name for the new Part Studio

        Returns:
            API response with new Part Studio info
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}"
        data = {"name": name}
        return await self.client.post(path, data=data)

    async def get_plane_id(
        self, document_id: str, workspace_id: str, element_id: str, plane_name: str
    ) -> str:
        """Get the deterministic ID for a standard plane (Front, Top, Right).

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            plane_name: Name of the plane ("Front", "Top", or "Right")

        Returns:
            Deterministic ID of the plane (e.g., "JCC" for Front)

        Raises:
            ValueError: If plane name is invalid or ID cannot be retrieved
        """
        # Check cache first
        cache_key = f"{document_id}_{workspace_id}_{element_id}_{plane_name}"
        if cache_key in self._plane_id_cache:
            return self._plane_id_cache[cache_key]

        # Validate plane name
        valid_planes = {"Front", "Top", "Right"}
        if plane_name not in valid_planes:
            raise ValueError(f"Invalid plane name: {plane_name}. Must be one of {valid_planes}")

        # Standard plane IDs are consistent across Onshape Part Studios
        # These are the deterministic IDs for the default planes
        standard_plane_ids = {"Front": "JCC", "Top": "JDC", "Right": "JEC"}

        plane_id = standard_plane_ids[plane_name]
        self._plane_id_cache[cache_key] = plane_id
        return plane_id

    async def get_body_details(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Get body details for all parts in a Part Studio.

        Returns face-level geometry including deterministic IDs, surface types,
        normals, and origin points for planar faces.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            Body details data with faces and their geometry
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/bodydetails"
        return await self.client.get(path)

    async def get_feature_tree(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Get a structured feature tree from a Part Studio.

        Returns features with their IDs, types, names, suppression state,
        and status in a clean format suitable for LLM consumption.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            Structured feature tree data
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/features"
        return await self.client.get(path)

    async def get_feature_details(
        self, document_id: str, workspace_id: str, element_id: str, feature_id: str
    ) -> Dict[str, Any]:
        """Get detailed information about a single feature.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_id: Feature ID to inspect

        Returns:
            Feature details including parameters and dependencies
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/features/featureid/{feature_id}"
        return await self.client.get(path)

    async def get_part_metadata(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Get mass properties and metadata for all parts in a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            Mass properties including mass, volume, density, center of mass
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/massproperties"
        return await self.client.get(path)

    async def rename_feature(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        feature_id: str,
        new_name: str,
    ) -> Dict[str, Any]:
        """Rename a feature in a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_id: Feature ID to rename
            new_name: New name for the feature

        Returns:
            API response
        """
        # First get the existing feature
        existing = await self.get_feature_details(document_id, workspace_id, element_id, feature_id)
        existing["name"] = new_name
        return await self.update_feature(
            document_id, workspace_id, element_id, feature_id, existing
        )

    async def suppress_feature(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        feature_id: str,
        suppressed: bool = True,
    ) -> Dict[str, Any]:
        """Suppress or unsuppress a feature in a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_id: Feature ID to suppress/unsuppress
            suppressed: True to suppress, False to unsuppress

        Returns:
            API response
        """
        existing = await self.get_feature_details(document_id, workspace_id, element_id, feature_id)
        existing["suppressed"] = suppressed
        return await self.update_feature(
            document_id, workspace_id, element_id, feature_id, existing
        )

    async def reorder_features(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        ordered_feature_ids: List[str],
    ) -> Dict[str, Any]:
        """Reorder features in a Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            ordered_feature_ids: List of feature IDs in the desired order

        Returns:
            API response
        """
        # Get all current features
        all_features_data = await self.get_features(document_id, workspace_id, element_id)
        all_features = all_features_data.get("features", [])

        # Build a map of feature ID to feature data
        feature_map = {f.get("featureId", f.get("id")): f for f in all_features}

        # Reorder according to the provided list
        reordered = []
        for fid in ordered_feature_ids:
            if fid in feature_map:
                reordered.append(feature_map[fid])

        # Append any features not in the ordered list (keep them at the end)
        for f in all_features:
            fid = f.get("featureId", f.get("id"))
            if fid not in ordered_feature_ids:
                reordered.append(f)

        body = {
            "btType": "BTFeatureDefinitionCall-1406",
            "features": reordered,
        }
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/features"
        return await self.client.post(path, data=body)

    async def update_feature_parameters(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        feature_id: str,
        parameter_updates: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Update specific parameters of a feature.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_id: Feature ID to update
            parameter_updates: Dict mapping parameter IDs to new values

        Returns:
            API response
        """
        existing = await self.get_feature_details(document_id, workspace_id, element_id, feature_id)
        params = existing.get("parameters", [])

        for param in params:
            param_id = param.get("parameterId")
            if param_id in parameter_updates:
                new_val = parameter_updates[param_id]
                if isinstance(new_val, dict):
                    # Deep update for complex parameters
                    for key, val in new_val.items():
                        param[key] = val
                else:
                    param["value"] = new_val

        existing["parameters"] = params
        return await self.update_feature(
            document_id, workspace_id, element_id, feature_id, existing
        )

    async def execute_featurescript(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        featurescript_code: str,
        feature_name: str = "Custom Feature",
    ) -> Dict[str, Any]:
        """Execute custom FeatureScript by creating a Feature Studio and injecting the feature.

        This creates a temporary Feature Studio with the provided code, then adds
        a custom feature referencing it to the Part Studio.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            featurescript_code: Complete FeatureScript code to execute
            feature_name: Name for the custom feature

        Returns:
            API response with feature ID
        """
        import uuid

        # 1. Create a Feature Studio
        fs_name = f"AIAgent_FS_{uuid.uuid4().hex[:8]}"
        fs_path = f"/api/v9/featurestudios/d/{document_id}/w/{workspace_id}"
        fs_result = await self.client.post(fs_path, data={"name": fs_name})
        fs_element_id = fs_result.get("id")
        if not fs_element_id:
            raise RuntimeError(f"Failed to create Feature Studio: {fs_result}")

        # 2. Write FeatureScript to the Feature Studio
        content_path = f"/api/v9/featurestudios/d/{document_id}/w/{workspace_id}/e/{fs_element_id}"
        await self.client.post(content_path, data={"contents": featurescript_code})

        # 3. Get the Feature Studio to find namespace and feature type
        fs_info = await self.client.get(content_path)
        namespace = fs_info.get("namespace", "")

        # 4. Extract the exported feature name from the code
        # We expect the code to export a feature like:
        #   export const myFeature = defineFeature(...)
        match = re.search(r"export\s+const\s+(\w+)\s*=\s*defineFeature", featurescript_code)
        if not match:
            raise ValueError(
                "FeatureScript must export a feature using: export const myFeature = defineFeature(...)"
            )
        feature_type_name = match.group(1)

        # 5. Add the custom feature to the Part Studio
        feature_data = {
            "btType": "BTFeatureDefinitionCall-1406",
            "feature": {
                "btType": "BTMFeature-134",
                "featureType": feature_type_name,
                "name": feature_name,
                "namespace": namespace,
                "parameters": [],
            },
        }
        return await self.add_feature(document_id, workspace_id, element_id, feature_data)

    async def find_redundant_features(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
    ) -> Dict[str, Any]:
        """Analyze the feature tree and identify redundant/mergeable features.

        Compares adjacent features of the same type to find candidates that could
        be merged into a single feature. Returns a safety assessment for each
        candidate based on whether downstream features reference them.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            Report with candidate pairs, their similarity, and safety assessment
        """
        result = await self.get_feature_tree(document_id, workspace_id, element_id)
        features = result.get("features", [])
        feature_states = result.get("featureStates", {})

        candidates = []

        for i in range(len(features) - 1):
            feat_a = features[i]
            feat_b = features[i + 1]

            id_a = feat_a.get("featureId", feat_a.get("id"))
            id_b = feat_b.get("featureId", feat_b.get("id"))
            type_a = feat_a.get("typeName", feat_a.get("featureType", "")).lower()
            type_b = feat_b.get("typeName", feat_b.get("featureType", "")).lower()

            # Skip if different types or either is suppressed
            if type_a != type_b:
                continue

            state_a = feature_states.get(id_a, {}).get("featureStatus", "OK")
            state_b = feature_states.get(id_b, {}).get("featureStatus", "OK")
            if state_a != "OK" or state_b != "OK":
                continue

            # Compare parameters based on feature type
            similarity = self._compare_feature_parameters(feat_a, feat_b, type_a)
            if similarity["match"]:
                # Check downstream references
                downstream_refs = self._check_downstream_references(features, i, id_a, id_b)
                candidates.append(
                    {
                        "feature_a": {"id": id_a, "name": feat_a.get("name", ""), "type": type_a},
                        "feature_b": {"id": id_b, "name": feat_b.get("name", ""), "type": type_b},
                        "similarity": similarity,
                        "safe_to_merge": not downstream_refs,
                        "downstream_references": downstream_refs,
                    }
                )

        return {
            "candidates": candidates,
            "total_candidates": len(candidates),
            "safe_to_merge": sum(1 for c in candidates if c["safe_to_merge"]),
        }

    def _compare_feature_parameters(
        self, feat_a: Dict[str, Any], feat_b: Dict[str, Any], feat_type: str
    ) -> Dict[str, Any]:
        """Compare parameters of two features to assess similarity.

        Args:
            feat_a: First feature data
            feat_b: Second feature data
            feat_type: Feature type (lowercase)

        Returns:
            Similarity report with match boolean and details
        """
        params_a = feat_a.get("parameters", [])
        params_b = feat_b.get("parameters", [])

        # Build parameter maps
        map_a = {p.get("parameterId", ""): p for p in params_a}
        map_b = {p.get("parameterId", ""): p for p in params_b}

        if feat_type == "fillet":
            return self._compare_fillet_params(map_a, map_b)
        elif feat_type == "chamfer":
            return self._compare_chamfer_params(map_a, map_b)
        elif feat_type == "extrude":
            return self._compare_extrude_params(map_a, map_b)
        elif feat_type == "boolean":
            return self._compare_boolean_params(map_a, map_b)
        else:
            return {
                "match": False,
                "reason": f"Type '{feat_type}' not supported for redundancy analysis",
            }

    def _compare_fillet_params(
        self, map_a: Dict[str, Any], map_b: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Compare two fillet features' parameters."""
        radius_a = map_a.get("radius", {})
        radius_b = map_b.get("radius", {})

        expr_a = radius_a.get("expression", "")
        expr_b = radius_b.get("expression", "")
        val_a = radius_a.get("value")
        val_b = radius_b.get("value")

        if expr_a and expr_b:
            match = expr_a == expr_b
        elif val_a is not None and val_b is not None:
            match = abs(val_a - val_b) < 1e-9
        else:
            match = False

        return {
            "match": match,
            "type": "fillet",
            "radius_match": match,
            "radius_a": expr_a or val_a,
            "radius_b": expr_b or val_b,
        }

    def _compare_chamfer_params(
        self, map_a: Dict[str, Any], map_b: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Compare two chamfer features' parameters."""
        type_a = map_a.get("chamferType", {}).get("value", "")
        type_b = map_b.get("chamferType", {}).get("value", "")
        width_a = map_a.get("width", {})
        width_b = map_b.get("width", {})

        expr_a = width_a.get("expression", "")
        expr_b = width_b.get("expression", "")
        val_a = width_a.get("value")
        val_b = width_b.get("value")

        type_match = type_a == type_b
        if expr_a and expr_b:
            width_match = expr_a == expr_b
        elif val_a is not None and val_b is not None:
            width_match = abs(val_a - val_b) < 1e-9
        else:
            width_match = False

        return {
            "match": type_match and width_match,
            "type": "chamfer",
            "chamfer_type_match": type_match,
            "width_match": width_match,
            "width_a": expr_a or val_a,
            "width_b": expr_b or val_b,
        }

    def _compare_extrude_params(
        self, map_a: Dict[str, Any], map_b: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Compare two extrude features' parameters."""
        depth_a = map_a.get("depth", {})
        depth_b = map_b.get("depth", {})

        expr_a = depth_a.get("expression", "")
        expr_b = depth_b.get("expression", "")
        val_a = depth_a.get("value")
        val_b = depth_b.get("value")

        if expr_a and expr_b:
            depth_match = expr_a == expr_b
        elif val_a is not None and val_b is not None:
            depth_match = abs(val_a - val_b) < 1e-9
        else:
            depth_match = False

        return {
            "match": depth_match,
            "type": "extrude",
            "depth_match": depth_match,
            "depth_a": expr_a or val_a,
            "depth_b": expr_b or val_b,
            "note": "Extrude merge requires same sketch; manual review recommended",
        }

    def _compare_boolean_params(
        self, map_a: Dict[str, Any], map_b: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Compare two boolean features' parameters."""
        op_a = map_a.get("operationType", {}).get("value", "")
        op_b = map_b.get("operationType", {}).get("value", "")

        return {
            "match": op_a == op_b,
            "type": "boolean",
            "operation_match": op_a == op_b,
            "operation": op_a,
            "note": "Boolean merge requires same target bodies; manual review recommended",
        }

    def _check_downstream_references(
        self, features: List[Dict[str, Any]], index: int, id_a: str, id_b: str
    ) -> List[Dict[str, Any]]:
        """Check if any downstream feature references the given feature IDs.

        Args:
            features: All features in the tree
            index: Index of the first feature in the candidate pair
            id_a: First feature ID
            id_b: Second feature ID

        Returns:
            List of downstream references found
        """
        refs = []
        for downstream in features[index + 2 :]:
            down_id = downstream.get("featureId", downstream.get("id"))
            down_params = downstream.get("parameters", [])
            for param in down_params:
                param_str = str(param)
                if id_a in param_str or id_b in param_str:
                    refs.append(
                        {
                            "feature_id": down_id,
                            "feature_name": downstream.get("name", ""),
                            "parameter_id": param.get("parameterId", ""),
                        }
                    )
                    break
        return refs

    async def merge_redundant_features(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        dry_run: bool = True,
    ) -> Dict[str, Any]:
        """Find and optionally merge redundant features in a Part Studio.

        In dry-run mode (default), returns analysis without making changes.
        When dry_run=False, performs safe merges for fillets and chamfers
        that have no downstream references.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            dry_run: If True, only analyze and report. If False, perform safe merges.

        Returns:
            Report of analysis and any merges performed
        """
        analysis = await self.find_redundant_features(document_id, workspace_id, element_id)
        candidates = analysis.get("candidates", [])

        result: dict[str, Any] = {
            "dry_run": dry_run,
            "analysis": analysis,
            "merged": [],
            "skipped": [],
            "errors": [],
        }

        if dry_run:
            return result

        for candidate in candidates:
            if not candidate["safe_to_merge"]:
                result["skipped"].append(
                    {
                        "reason": "Downstream references detected",
                        "candidate": candidate,
                    }
                )
                continue

            feat_type = candidate["feature_a"]["type"]
            id_a = candidate["feature_a"]["id"]
            id_b = candidate["feature_b"]["id"]

            try:
                if feat_type in ("fillet", "chamfer"):
                    await self._merge_two_features(
                        document_id, workspace_id, element_id, id_a, id_b, feat_type
                    )
                    result["merged"].append(
                        {
                            "type": feat_type,
                            "feature_a": candidate["feature_a"],
                            "feature_b": candidate["feature_b"],
                        }
                    )
                else:
                    result["skipped"].append(
                        {
                            "reason": f"Automatic merge not supported for type '{feat_type}'",
                            "candidate": candidate,
                        }
                    )
            except Exception as e:
                result["errors"].append(
                    {
                        "candidate": candidate,
                        "error": str(e),
                    }
                )

        return result

    async def _merge_two_features(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        keep_id: str,
        delete_id: str,
        feat_type: str,
    ) -> None:
        """Merge two features by updating the first with combined parameters and deleting the second.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            keep_id: Feature ID to keep and update
            delete_id: Feature ID to delete
            feat_type: Feature type (fillet or chamfer)
        """
        feat_keep = await self.get_feature_details(document_id, workspace_id, element_id, keep_id)
        feat_delete = await self.get_feature_details(
            document_id, workspace_id, element_id, delete_id
        )

        params_keep = feat_keep.get("parameters", [])
        params_delete = feat_delete.get("parameters", [])

        # Find the entities parameter in both
        entities_keep = None
        entities_delete = None
        for p in params_keep:
            if p.get("parameterId") == "entities":
                entities_keep = p
                break
        for p in params_delete:
            if p.get("parameterId") == "entities":
                entities_delete = p
                break

        if not entities_keep or not entities_delete:
            raise ValueError("Could not find entities parameter in one or both features")

        # Combine edge IDs
        keep_edges = set()
        delete_edges = set()

        for q in entities_keep.get("queries", []):
            for eid in q.get("deterministicIds", []):
                keep_edges.add(eid)
        for q in entities_delete.get("queries", []):
            for eid in q.get("deterministicIds", []):
                delete_edges.add(eid)

        combined_edges = sorted(keep_edges | delete_edges)

        if not combined_edges:
            raise ValueError("No edges found to combine")

        # Update the keep feature with combined edges
        updated_params = []
        for p in params_keep:
            if p.get("parameterId") == "entities":
                new_param = dict(p)
                new_param["queries"] = [
                    {
                        "btType": "BTMIndividualQuery-138",
                        "deterministicIds": combined_edges,
                    }
                ]
                updated_params.append(new_param)
            else:
                updated_params.append(p)

        feat_keep["parameters"] = updated_params
        await self.update_feature(document_id, workspace_id, element_id, keep_id, feat_keep)

        # Delete the second feature
        await self.delete_feature(document_id, workspace_id, element_id, delete_id)

    async def cleanup_feature_tree(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
    ) -> Dict[str, Any]:
        """Clean up a feature tree by renaming generic features and suppressing broken ones.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            Summary of changes made
        """
        result = await self.get_feature_tree(document_id, workspace_id, element_id)
        features = result.get("features", [])
        feature_states = result.get("featureStates", {})

        changes: dict[str, list[dict[str, Any]]] = {"renamed": [], "suppressed": []}

        for feat in features:
            feat_id = feat.get("featureId", feat.get("id"))
            feat_name = feat.get("name", "")
            state_info = feature_states.get(feat_id, {})
            state = state_info.get("featureStatus", "OK")

            # Suppress broken features
            if state == "ERROR":
                try:
                    await self.suppress_feature(
                        document_id, workspace_id, element_id, feat_id, suppressed=True
                    )
                    changes["suppressed"].append(
                        {"id": feat_id, "name": feat_name, "reason": "ERROR state"}
                    )
                except Exception:
                    pass
                continue

            # Rename generic names
            generic_patterns = [
                "Sketch",
                "Extrude",
                "Fillet",
                "Chamfer",
                "Revolve",
                "Boolean",
                "Pattern",
            ]
            for pattern in generic_patterns:
                if feat_name.startswith(pattern + " ") and feat_name[len(pattern) + 1 :].isdigit():
                    new_name = f"{pattern} {feat_name[len(pattern) + 1 :]}"
                    # Try to make it more descriptive
                    if pattern == "Sketch":
                        new_name = f"Profile Sketch {feat_name[len(pattern) + 1 :]}"
                    elif pattern == "Extrude":
                        new_name = f"Base Extrude {feat_name[len(pattern) + 1 :]}"
                    elif pattern == "Fillet":
                        new_name = f"Edge Fillet {feat_name[len(pattern) + 1 :]}"
                    elif pattern == "Chamfer":
                        new_name = f"Edge Chamfer {feat_name[len(pattern) + 1 :]}"

                    try:
                        await self.rename_feature(
                            document_id, workspace_id, element_id, feat_id, new_name
                        )
                        changes["renamed"].append(
                            {"id": feat_id, "old": feat_name, "new": new_name}
                        )
                    except Exception:
                        pass
                    break

        return changes

    async def optimize_feature_tree(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
    ) -> Dict[str, Any]:
        """Run a comprehensive one-pass optimization on a Part Studio feature tree.

        Combines cleanup, redundancy analysis, and hardcoded-value detection into
        a single workflow. Safe fixes (renaming, suppressing broken) are applied
        automatically. Redundant features and parametrization opportunities are
        reported as recommendations.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            Unified optimization report with changes made and recommendations
        """
        # 1. Run cleanup (rename generics, suppress broken)
        cleanup_result = await self.cleanup_feature_tree(document_id, workspace_id, element_id)

        # 2. Find redundant features
        redundancy_result = await self.find_redundant_features(
            document_id, workspace_id, element_id
        )

        # 3. Scan for hardcoded values that appear multiple times
        tree = await self.get_feature_tree(document_id, workspace_id, element_id)
        features = tree.get("features", [])
        variable_candidates = self._scan_hardcoded_values(features)

        # Build unified report
        report = {
            "changes_applied": {
                "renamed": cleanup_result.get("renamed", []),
                "suppressed": cleanup_result.get("suppressed", []),
            },
            "recommendations": {
                "redundant_features": redundancy_result.get("candidates", []),
                "extract_variables": variable_candidates,
            },
            "summary": {
                "features_renamed": len(cleanup_result.get("renamed", [])),
                "features_suppressed": len(cleanup_result.get("suppressed", [])),
                "redundant_candidates": redundancy_result.get("total_candidates", 0),
                "safe_to_merge": redundancy_result.get("safe_to_merge", 0),
                "variable_candidates": len(variable_candidates),
            },
        }
        return report

    def _scan_hardcoded_values(self, features: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Scan features for hardcoded numeric values that appear multiple times.

        Args:
            features: List of feature data from the feature tree

        Returns:
            List of value candidates with occurrence count and locations
        """
        value_counts: Dict[str, Dict[str, Any]] = {}

        for feat in features:
            feat_id = feat.get("featureId", feat.get("id", ""))
            feat_name = feat.get("name", "")
            for param in feat.get("parameters", []):
                if param.get("btType") != "BTMParameterQuantity-147":
                    continue
                expr = param.get("expression", "")
                # Skip variable references and empty expressions
                if not expr or expr.startswith("#"):
                    continue
                val = param.get("value")
                param_id = param.get("parameterId", "")

                key = expr
                if key not in value_counts:
                    value_counts[key] = {
                        "expression": expr,
                        "value": val,
                        "count": 0,
                        "occurrences": [],
                    }
                value_counts[key]["count"] += 1
                value_counts[key]["occurrences"].append(
                    {
                        "feature_id": feat_id,
                        "feature_name": feat_name,
                        "parameter_id": param_id,
                    }
                )

        # Return only values that appear 2+ times, sorted by count desc
        candidates = [v for v in value_counts.values() if v["count"] >= 2]
        candidates.sort(key=lambda x: x["count"], reverse=True)
        return candidates

    async def extract_variable(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        feature_id: str,
        parameter_id: str,
        variable_name: str,
        variable_expression: str,
    ) -> Dict[str, Any]:
        """Extract a hardcoded feature parameter into a named variable.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_id: Feature ID containing the parameter
            parameter_id: Parameter ID to replace with variable
            variable_name: Name for the new variable
            variable_expression: Expression for the variable (e.g., "0.5 in")

        Returns:
            Summary of changes
        """
        from .variables import VariableManager

        var_mgr = VariableManager(self.client)
        await var_mgr.set_variable(
            document_id, workspace_id, element_id, variable_name, variable_expression
        )

        # Update the feature parameter to reference the variable
        # Onshape uses a special expression format for variable references
        await self.update_feature_parameters(
            document_id,
            workspace_id,
            element_id,
            feature_id,
            {parameter_id: {"expression": variable_name}},
        )

        return {
            "variable": variable_name,
            "expression": variable_expression,
            "feature": feature_id,
            "parameter": parameter_id,
        }

    async def analyze_feature_tree(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
    ) -> Dict[str, Any]:
        """Run a comprehensive health analysis on a Part Studio feature tree.

        Produces a structured report with a health score, feature summary,
        detected issues (errors, redundancies, hardcoded values), and
        actionable improvement suggestions.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID

        Returns:
            Health report dict with score, counts, issues, and warnings
        """
        # 1. Feature tree
        tree = await self.get_feature_tree(document_id, workspace_id, element_id)
        features = tree.get("features", [])
        feature_states = tree.get("featureStates", {})

        # 2. Part metadata
        metadata = await self.get_part_metadata(document_id, workspace_id, element_id)
        bodies = metadata.get("bodies", [])

        # 3. Variables
        from .variables import VariableManager

        var_mgr = VariableManager(self.client)
        try:
            variables = await var_mgr.get_variables(document_id, workspace_id, element_id)
        except Exception:
            variables = []

        # 4. Redundancy analysis
        redundancy = await self.find_redundant_features(document_id, workspace_id, element_id)

        # 5. Hardcoded values
        hardcoded = self._scan_hardcoded_values(features)

        # Build counts
        feature_types: Dict[str, int] = {}
        error_features: List[str] = []
        suppressed_features: List[str] = []

        for feat in features:
            feat_type = feat.get("typeName", feat.get("btType", "unknown"))
            feature_types[feat_type] = feature_types.get(feat_type, 0) + 1

            feat_id = feat.get("featureId", feat.get("id", ""))
            feat_name = feat.get("name", "Unnamed")
            state_info = feature_states.get(feat_id, {})
            state = state_info.get("featureStatus", "OK")

            if state == "ERROR":
                error_features.append(feat_name)
            if feat.get("suppressed", False) or state == "SUPPRESSED":
                suppressed_features.append(feat_name)

        # Total mass
        total_mass = 0.0
        for body in bodies:
            mass_list = body.get("mass", [])
            if mass_list:
                total_mass += mass_list[0].get("value", 0)

        # Health score
        score = 100
        score -= len(error_features) * 10
        score -= len(suppressed_features) * 5
        score -= len(redundancy.get("candidates", [])) * 5
        score -= len(hardcoded) * 3
        if len(features) > 5 and not variables:
            score -= 5
        score = max(0, min(100, score))

        # Warnings / suggestions
        warnings: List[str] = []
        if error_features:
            warnings.append(f"{len(error_features)} feature(s) in ERROR state.")
        if suppressed_features:
            warnings.append(f"{len(suppressed_features)} feature(s) are suppressed.")
        if redundancy.get("candidates"):
            warnings.append(f"{len(redundancy['candidates'])} redundant feature pair(s) found.")
        if hardcoded:
            warnings.append(
                f"{len(hardcoded)} hardcoded value(s) appear multiple times — consider extracting variables."
            )
        if len(features) > 5 and not variables:
            warnings.append("No variables defined — consider parametrizing key dimensions.")
        if not warnings:
            warnings.append("Feature tree looks healthy.")

        return {
            "feature_count": len(features),
            "feature_types": feature_types,
            "error_features": error_features,
            "suppressed_features": suppressed_features,
            "redundant_pairs": redundancy.get("candidates", []),
            "hardcoded_values": hardcoded,
            "variables_count": len(variables),
            "parts_count": len(bodies),
            "total_mass": total_mass,
            "warnings": warnings,
            "score": score,
        }

    async def add_feature_from_prompt(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        description: str,
    ) -> Dict[str, Any]:
        """Add a feature based on a natural language description.

        Recognizes common patterns and executes the appropriate sequence of
        operations. Supported patterns:
        - Hole: "Add a 5mm hole on the top face"
        - Fillet: "Fillet all edges with 2mm radius"
        - Chamfer: "Chamfer all edges with 1mm"
        - Extrude: "Extrude the last sketch by 10mm"

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            description: Natural language description of the feature to add

        Returns:
            Report of what was created
        """
        desc_lower = description.lower()

        # Extract numeric dimensions with units
        dim_pattern = re.compile(r"(\d+(?:\.\d+)?)\s*(mm|cm|m|in|inch|inches)?")
        dims = dim_pattern.findall(description)
        if not dims:
            raise ValueError(
                "No dimension found in description. Please specify a size (e.g., '5mm', '0.25 in')."
            )

        primary_dim = float(dims[0][0])
        unit = dims[0][1] or "mm"
        if unit in ("in", "inch", "inches"):
            unit_str = "in"
        elif unit == "cm":
            unit_str = "cm"
        elif unit == "m":
            unit_str = "m"
        else:
            unit_str = "mm"

        # Determine feature type from keywords
        if any(k in desc_lower for k in ("hole", "drill", "bore", "pocket")):
            return await self._add_hole_from_prompt(
                document_id, workspace_id, element_id, description, primary_dim, unit_str
            )
        elif any(k in desc_lower for k in ("fillet", "round", "radius")):
            return await self._add_fillet_from_prompt(
                document_id, workspace_id, element_id, primary_dim, unit_str
            )
        elif any(k in desc_lower for k in ("chamfer", "bevel", "chamfered")):
            return await self._add_chamfer_from_prompt(
                document_id, workspace_id, element_id, primary_dim, unit_str
            )
        elif "extrude" in desc_lower:
            return await self._add_extrude_from_prompt(
                document_id, workspace_id, element_id, description, primary_dim, unit_str
            )
        else:
            raise ValueError(
                f"Could not determine feature type from description: '{description}'. "
                "Supported: hole, fillet, chamfer, extrude."
            )

    async def _add_hole_from_prompt(
        self, document_id, workspace_id, element_id, description, diameter, unit_str
    ) -> Dict[str, Any]:
        """Add a hole based on parsed description.

        Resolves face references like "top face" or "largest face" using body
        details so the hole is placed on the correct geometry.
        """
        desc_lower = description.lower()
        radius = diameter / 2.0

        # Determine depth (through = full depth, else = diameter as depth)
        depth = diameter  # default blind hole depth = diameter
        if any(k in desc_lower for k in ("through", "thru", "all the way", "pass through")):
            depth = 1000.0  # large number for through-hole

        from ..builders.sketch import SketchBuilder
        from ..builders.extrude import ExtrudeBuilder, ExtrudeType

        resolver = GeometryResolver(self)

        # Resolve face reference from description, falling back to the Top plane.
        face_ref = self._extract_face_reference(description)
        if face_ref:
            try:
                face_id = await resolver.resolve_face_id(
                    document_id, workspace_id, element_id, face_ref
                )
                sketch_builder = SketchBuilder(name="Hole Sketch", face_id=face_id)
                plane_label = f"face '{face_ref}' ({face_id})"
            except ValueError as e:
                # If the face reference can't be resolved, fall back to Top plane
                # with a clear warning rather than failing outright.
                plane_id = await self.get_plane_id(document_id, workspace_id, element_id, "Top")
                sketch_builder = SketchBuilder(plane_id=plane_id, name="Hole Sketch")
                plane_label = f"Top plane (face resolution failed: {e})"
        else:
            plane_id = await self.get_plane_id(document_id, workspace_id, element_id, "Top")
            sketch_builder = SketchBuilder(plane_id=plane_id, name="Hole Sketch")
            plane_label = "Top plane"

        sketch_builder.add_circle(center=(0, 0), radius=radius)
        sketch_data = sketch_builder.build()
        sketch_result = await self.add_feature(document_id, workspace_id, element_id, sketch_data)
        sketch_feature_id = sketch_result.get("feature", {}).get(
            "featureId", sketch_result.get("featureId")
        )

        # Pre-flight: ensure the sketch reached OK state.
        ok_ids, failed_ids = await resolver.verify_feature_state(
            document_id, workspace_id, element_id, [sketch_feature_id]
        )
        if failed_ids:
            raise ValueError(
                f"Hole sketch {sketch_feature_id} did not reach OK state. "
                f"Check that the sketch plane is valid."
            )

        # Extrude cut
        extrude_builder = ExtrudeBuilder(
            name="Hole",
            sketch_feature_id=sketch_feature_id,
            depth=depth,
            operation_type=ExtrudeType.REMOVE,
        )
        extrude_data = extrude_builder.build()
        extrude_result = await self.add_feature(document_id, workspace_id, element_id, extrude_data)
        extrude_feature_id = extrude_result.get("feature", {}).get(
            "featureId", extrude_result.get("featureId")
        )

        # Pre-flight: ensure the extrude reached OK state.
        ok_ids, failed_ids = await resolver.verify_feature_state(
            document_id, workspace_id, element_id, [extrude_feature_id]
        )
        if failed_ids:
            raise ValueError(
                f"Hole extrude {extrude_feature_id} did not reach OK state. "
                f"Check that the hole does not intersect invalid geometry."
            )

        return {
            "feature_type": "hole",
            "diameter": f"{diameter} {unit_str}",
            "plane": plane_label,
            "depth_type": "through" if depth > 100 else "blind",
            "sketch_feature_id": sketch_feature_id,
            "feature_id": extrude_feature_id,
        }

    @staticmethod
    def _extract_face_reference(description: str) -> Optional[str]:
        """Extract a face description like 'top', 'largest', or 'normal +Z'.

        Returns None if no recognized face reference is found.
        """
        desc_lower = description.lower()

        # Match explicit normal direction.
        normal_match = re.search(r"normal\s+([+-][xyz])", desc_lower)
        if normal_match:
            return f"normal {normal_match.group(1).upper()}"

        # Match direction + optional 'face'.
        direction_pattern = re.compile(
            r"\b(top|bottom|front|back|left|right|up|down|forward|rear)\b(?:\s*face)?"
        )
        match = direction_pattern.search(desc_lower)
        if match:
            return match.group(1)

        # Match size-based selectors.
        if "largest" in desc_lower:
            return "largest"
        if "smallest" in desc_lower:
            return "smallest"

        return None

    async def _add_fillet_from_prompt(
        self, document_id, workspace_id, element_id, radius, unit_str
    ) -> Dict[str, Any]:
        """Add a fillet to all edges based on parsed radius."""
        from ..builders.fillet import FilletBuilder

        # Get all edges
        edges_result = await self.get_body_details(document_id, workspace_id, element_id)
        edge_ids = []
        for body in edges_result.get("bodies", []):
            for face in body.get("faces", []):
                for edge in face.get("edges", []):
                    eid = edge.get("id")
                    if eid and eid not in edge_ids:
                        edge_ids.append(eid)

        if not edge_ids:
            raise ValueError("No edges found on the part.")

        # Convert radius to inches for builder
        radius_in = radius
        if unit_str == "mm":
            radius_in = radius / 25.4
        elif unit_str == "cm":
            radius_in = radius / 2.54
        elif unit_str == "m":
            radius_in = radius * 39.37

        fillet_builder = FilletBuilder(name="Fillet", radius=radius_in)
        for eid in edge_ids:
            fillet_builder.add_edge(eid)
        fillet_data = fillet_builder.build()
        result = await self.add_feature(document_id, workspace_id, element_id, fillet_data)

        return {
            "feature_type": "fillet",
            "radius": f"{radius} {unit_str}",
            "edges_count": len(edge_ids),
            "feature_id": result.get("feature", {}).get("featureId", result.get("featureId")),
        }

    async def _add_chamfer_from_prompt(
        self, document_id, workspace_id, element_id, distance, unit_str
    ) -> Dict[str, Any]:
        """Add a chamfer to all edges based on parsed distance."""
        from ..builders.chamfer import ChamferBuilder, ChamferType

        # Get all edges
        edges_result = await self.get_body_details(document_id, workspace_id, element_id)
        edge_ids = []
        for body in edges_result.get("bodies", []):
            for face in body.get("faces", []):
                for edge in face.get("edges", []):
                    eid = edge.get("id")
                    if eid and eid not in edge_ids:
                        edge_ids.append(eid)

        if not edge_ids:
            raise ValueError("No edges found on the part.")

        # Convert distance to inches for builder
        dist_in = distance
        if unit_str == "mm":
            dist_in = distance / 25.4
        elif unit_str == "cm":
            dist_in = distance / 2.54
        elif unit_str == "m":
            dist_in = distance * 39.37

        chamfer_builder = ChamferBuilder(
            name="Chamfer", distance=dist_in, chamfer_type=ChamferType.EQUAL_OFFSETS
        )
        for eid in edge_ids:
            chamfer_builder.add_edge(eid)
        chamfer_data = chamfer_builder.build()
        result = await self.add_feature(document_id, workspace_id, element_id, chamfer_data)

        return {
            "feature_type": "chamfer",
            "distance": f"{distance} {unit_str}",
            "edges_count": len(edge_ids),
            "feature_id": result.get("feature", {}).get("featureId", result.get("featureId")),
        }

    async def create_sketch_on_geometry(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        name: str,
        source_feature_id: str,
        sketch_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Create a sketch on a face from an existing feature.

        Uses FeatureScript to find faces created by the source feature, then
        creates a sketch with a geometry reference to the selected face.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            name: Sketch name
            source_feature_id: Feature ID containing the target face
            sketch_data: Sketch definition (entities, constraints, etc.)

        Returns:
            API response with created sketch feature
        """
        # Step 1: Use FeatureScript to find faces from the source feature
        script = f'''function(context is Context, queries) {{
            var faces = qCreatedBy(makeId("{source_feature_id}"), EntityType.FACE);
            var faceList = evaluateQuery(context, faces);
            var results = [];
            for (var f in faceList) {{
                var area = evArea(context, {{"entities": f}});
                results = append(results, {{
                    "area": area,
                    "query": toString(f)
                }});
            }}
            return results;
        }}'''

        path = f"/api/v8/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/featurescript"
        face_result = await self.client.post(
            path, params={"rollbackBarIndex": -1}, data={"script": script}
        )

        faces = []
        if isinstance(face_result, dict):
            result_data = face_result.get("result", {})
            if isinstance(result_data, dict):
                faces = result_data.get("value", [])

        if not faces:
            raise ValueError(
                f"No faces found for feature {source_feature_id}. Make sure the feature exists and has faces."
            )

        # Select the largest face as the sketch plane
        largest_face = max(faces, key=lambda f: f.get("area", 0))
        face_query = largest_face.get("query", "")

        if not face_query:
            raise ValueError("Could not determine face query for sketch plane.")

        # Step 2: Build the sketch feature with geometry reference
        feature_data = {
            "feature": {
                "btType": "BTMSketch-151",
                "featureType": "newSketch",
                "name": name,
                "suppressed": False,
                "parameters": [
                    {
                        "btType": "BTMParameterQueryList-148",
                        "parameterId": "sketchPlane",
                        "queries": [{"btType": "BTMIndividualQuery-138", "query": face_query}],
                    }
                ],
                "entities": sketch_data.get("entities", []),
                "constraints": sketch_data.get("constraints", []),
            }
        }

        result = await self.add_feature(document_id, workspace_id, element_id, feature_data)
        return {
            "feature": result,
            "source_feature_id": source_feature_id,
            "face_query": face_query,
            "face_area": largest_face.get("area"),
        }

    async def group_features(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        name: str,
        feature_ids: List[str],
    ) -> Dict[str, Any]:
        """Group a set of features under a named folder in the feature tree.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            name: Group/folder name
            feature_ids: List of feature IDs to group

        Returns:
            API response
        """
        path = f"/api/v9/partstudios/d/{document_id}/w/{workspace_id}/e/{element_id}/features"
        data = {
            "feature": {
                "btType": "BTMFeature-134",
                "featureType": "group",
                "name": name,
                "suppressed": False,
                "parameters": [
                    {
                        "btType": "BTMParameterQueryList-148",
                        "parameterId": "features",
                        "queries": [
                            {
                                "btType": "BTMIndividualQuery-138",
                                "query": f"qCreatedBy(makeId('{fid}'))",
                            }
                            for fid in feature_ids
                        ],
                    }
                ],
            }
        }
        return await self.client.post(path, data=data)

    async def _add_extrude_from_prompt(
        self, document_id, workspace_id, element_id, description, depth, unit_str
    ) -> Dict[str, Any]:
        """Extrude the most recent sketch by the given depth."""
        from ..builders.extrude import ExtrudeBuilder, ExtrudeType

        desc_lower = description.lower()

        # Determine extrude type
        extrude_type = ExtrudeType.NEW
        if any(k in desc_lower for k in ("cut", "remove", "subtract")):
            extrude_type = ExtrudeType.REMOVE
        elif any(k in desc_lower for k in ("add", "join", "union")):
            extrude_type = ExtrudeType.ADD

        # Find the most recent sketch
        tree = await self.get_feature_tree(document_id, workspace_id, element_id)
        features = tree.get("features", [])
        sketch_feature_id = None
        for feat in reversed(features):
            if feat.get("featureType", "").lower() == "sketch":
                sketch_feature_id = feat.get("featureId", feat.get("id"))
                break

        if not sketch_feature_id:
            raise ValueError("No sketch found to extrude. Please create a sketch first.")

        # Convert depth to inches for builder
        depth_in = depth
        if unit_str == "mm":
            depth_in = depth / 25.4
        elif unit_str == "cm":
            depth_in = depth / 2.54
        elif unit_str == "m":
            depth_in = depth * 39.37

        extrude_builder = ExtrudeBuilder(
            name="Extrude",
            sketch_feature_id=sketch_feature_id,
            depth=depth_in,
            operation_type=extrude_type,
        )
        extrude_data = extrude_builder.build()
        result = await self.add_feature(document_id, workspace_id, element_id, extrude_data)

        return {
            "feature_type": "extrude",
            "depth": f"{depth} {unit_str}",
            "sketch_feature_id": sketch_feature_id,
            "feature_id": result.get("feature", {}).get("featureId", result.get("featureId")),
        }
