"""Assembly management for Onshape."""

from typing import Any, Dict, List, Optional
from urllib.parse import quote
from .client import OnshapeClient

# Aerospace materials database for BOM enrichment
AEROSPACE_MATERIALS: Dict[str, Dict[str, Any]] = {
    "aluminum_7075": {
        "name": "Aluminum 7075-T6",
        "density_kg_m3": 2810,
        "yield_strength_mpa": 503,
        "uts_mpa": 572,
        "fatigue_resistance": "moderate",
        "cost_per_kg_usd": 8.5,
        "common_use": "Fuselage, wings, bulkheads",
    },
    "aluminum_7050": {
        "name": "Aluminum 7050",
        "density_kg_m3": 2830,
        "yield_strength_mpa": 470,
        "uts_mpa": 510,
        "fatigue_resistance": "good",
        "cost_per_kg_usd": 12.0,
        "common_use": "Thick sections, stress corrosion resistance",
    },
    "aluminum_7475": {
        "name": "Aluminum 7475",
        "density_kg_m3": 2800,
        "yield_strength_mpa": 462,
        "uts_mpa": 524,
        "fatigue_resistance": "excellent",
        "cost_per_kg_usd": 14.0,
        "common_use": "Fracture-critical applications",
    },
    "titanium_6al4v": {
        "name": "Titanium Ti-6Al-4V",
        "density_kg_m3": 4430,
        "yield_strength_mpa": 880,
        "uts_mpa": 950,
        "fatigue_resistance": "excellent",
        "cost_per_kg_usd": 65.0,
        "common_use": "Landing gear, engine components, fasteners",
    },
    "steel_4340": {
        "name": "Steel 4340",
        "density_kg_m3": 7850,
        "yield_strength_mpa": 710,
        "uts_mpa": 850,
        "fatigue_resistance": "good",
        "cost_per_kg_usd": 4.5,
        "common_use": "Landing gear, highly stressed fittings",
    },
    "cfrp": {
        "name": "Carbon Fiber (CFRP)",
        "density_kg_m3": 1600,
        "yield_strength_mpa": 1500,
        "uts_mpa": 1800,
        "fatigue_resistance": "excellent",
        "cost_per_kg_usd": 120.0,
        "common_use": "Primary structure, wings",
    },
    "pla": {
        "name": "PLA (3D Print)",
        "density_kg_m3": 1250,
        "yield_strength_mpa": 55,
        "uts_mpa": 65,
        "fatigue_resistance": "poor",
        "cost_per_kg_usd": 25.0,
        "common_use": "Prototypes, non-structural parts",
    },
    "abs": {
        "name": "ABS (3D Print)",
        "density_kg_m3": 1050,
        "yield_strength_mpa": 40,
        "uts_mpa": 45,
        "fatigue_resistance": "moderate",
        "cost_per_kg_usd": 20.0,
        "common_use": "Functional prototypes",
    },
    "petg": {
        "name": "PETG (3D Print)",
        "density_kg_m3": 1270,
        "yield_strength_mpa": 50,
        "uts_mpa": 55,
        "fatigue_resistance": "good",
        "cost_per_kg_usd": 22.0,
        "common_use": "Durable prototypes, mechanical parts",
    },
    "nylon": {
        "name": "Nylon (3D Print)",
        "density_kg_m3": 1150,
        "yield_strength_mpa": 60,
        "uts_mpa": 70,
        "fatigue_resistance": "excellent",
        "cost_per_kg_usd": 45.0,
        "common_use": "Gears, bearings, functional parts",
    },
}


class AssemblyManager:
    """Manager for Onshape Assemblies."""

    def __init__(self, client: OnshapeClient):
        """Initialize the Assembly manager.

        Args:
            client: Onshape API client
        """
        self.client = client

    async def get_assembly_definition(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        params: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        """Get the definition of an assembly.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID
            params: Optional query parameters (e.g. includeMateFeatures)

        Returns:
            Assembly definition data
        """
        path = f"/api/v9/assemblies/d/{document_id}/w/{workspace_id}/e/{element_id}"
        return await self.client.get(path, params=params)

    async def create_assembly(
        self, document_id: str, workspace_id: str, name: str
    ) -> Dict[str, Any]:
        """Create a new Assembly in a document.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            name: Name for the new Assembly

        Returns:
            API response with new Assembly info
        """
        path = f"/api/v9/assemblies/d/{document_id}/w/{workspace_id}"
        data = {"name": name}
        return await self.client.post(path, data=data)

    async def add_instance(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        part_studio_element_id: str,
        part_id: str | None = None,
        is_assembly: bool = False,
    ) -> Dict[str, Any]:
        """Add an instance to an assembly.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID
            part_studio_element_id: Element ID of the Part Studio or Assembly to insert
            part_id: Part ID to insert (None for whole Part Studio)
            is_assembly: Whether the instance is an assembly

        Returns:
            API response
        """
        path = (
            f"/api/v9/assemblies/d/{document_id}/w/{workspace_id}/e/{element_id}"
            f"/instances"
        )
        if is_assembly:
            data: Dict[str, Any] = {
                "documentId": document_id,
                "elementId": part_studio_element_id,
                "isAssembly": True,
            }
        else:
            data = {
                "documentId": document_id,
                "elementId": part_studio_element_id,
                "partId": part_id,
                "isAssembly": False,
                "isWholePartStudio": part_id is None,
            }
        return await self.client.post(path, data=data)

    async def delete_instance(
        self, document_id: str, workspace_id: str, element_id: str, node_id: str
    ) -> Dict[str, Any]:
        """Delete an instance from an assembly.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID
            node_id: Node ID of the instance to delete

        Returns:
            API response
        """
        path = (
            f"/api/v9/assemblies/d/{document_id}/w/{workspace_id}/e/{element_id}"
            f"/instance/nodeid/{node_id}"
        )
        return await self.client.delete(path)

    async def transform_occurrences(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        occurrences: List[Dict[str, Any]],
        is_relative: bool = True,
    ) -> Dict[str, Any]:
        """Apply transforms to assembly occurrences.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID
            occurrences: List of occurrence transforms, each with "path"
                (list of instance IDs) and "transform" (16-element 4x4 matrix)
            is_relative: If True (default), transform is applied relative to
                current position. If False, transform sets absolute position.

        Returns:
            API response
        """
        path = (
            f"/api/v9/assemblies/d/{document_id}/w/{workspace_id}/e/{element_id}"
            f"/occurrencetransforms"
        )
        data = {
            "isRelative": is_relative,
            "occurrences": [{"path": occ["path"]} for occ in occurrences],
            "transform": occurrences[0]["transform"],
        }
        return await self.client.post(path, data=data)

    async def add_feature(
        self, document_id: str, workspace_id: str, element_id: str, feature_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Add a feature to an assembly (mates, mate connectors, etc.).

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID
            feature_data: Feature definition JSON

        Returns:
            API response
        """
        path = f"/api/v9/assemblies/d/{document_id}/w/{workspace_id}/e/{element_id}/features"
        return await self.client.post(path, data=feature_data)

    async def delete_feature(
        self, document_id: str, workspace_id: str, element_id: str, feature_id: str
    ) -> Dict[str, Any]:
        """Delete a feature from an assembly (mates, mate connectors, etc.).

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID
            feature_id: Feature ID to delete

        Returns:
            API response
        """
        encoded_fid = quote(feature_id, safe="")
        path = (
            f"/api/v9/assemblies/d/{document_id}/w/{workspace_id}/e/{element_id}"
            f"/features/featureid/{encoded_fid}"
        )
        return await self.client.delete(path)

    async def get_features(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Get all features from an assembly (mates, mate connectors, etc.).

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID

        Returns:
            Features data including feature list with states
        """
        path = f"/api/v9/assemblies/d/{document_id}/w/{workspace_id}/e/{element_id}/features"
        return await self.client.get(path)

    async def get_bom(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Generate a Bill of Materials (BOM) for an assembly.

        Traverses the assembly structure, groups instances by the part they
        reference, counts quantities, and fetches mass properties for each
        unique part.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID

        Returns:
            BOM data with part list, quantities, and metadata
        """
        assembly = await self.get_assembly_definition(document_id, workspace_id, element_id)
        # Defensive: API may return a string error body instead of JSON
        if isinstance(assembly, str):
            return {"bom": [], "total_instances": 0, "unique_parts": 0, "error": assembly}
        if not isinstance(assembly, dict):
            return {"bom": [], "total_instances": 0, "unique_parts": 0, "error": "Invalid assembly response"}
        instances = assembly.get("rootAssembly", {}).get("instances", [])

        if not instances:
            return {"bom": [], "total_instances": 0, "unique_parts": 0}

        # Group by part identity (document, element, partId)
        parts: Dict[str, Dict[str, Any]] = {}
        for inst in instances:
            doc_id = inst.get("documentId", document_id)
            elem_id = inst.get("elementId", "")
            part_id = inst.get("partId", "")
            key = f"{doc_id}/{elem_id}/{part_id}"

            if key not in parts:
                parts[key] = {
                    "name": inst.get("name", "Unknown"),
                    "document_id": doc_id,
                    "element_id": elem_id,
                    "part_id": part_id,
                    "quantity": 0,
                    "instance_ids": [],
                }
            parts[key]["quantity"] += 1
            parts[key]["instance_ids"].append(inst.get("id", ""))

        # Fetch mass properties for each unique Part Studio
        studio_metadata: Dict[str, Optional[Dict[str, Any]]] = {}
        for key, part in parts.items():
            studio_key = f"{part['document_id']}/{part['element_id']}"
            if studio_key not in studio_metadata and part["element_id"]:
                try:
                    path = (
                        f"/api/v9/partstudios/d/{part['document_id']}"
                        f"/w/{workspace_id}/e/{part['element_id']}/massproperties"
                    )
                    studio_metadata[studio_key] = await self.client.get(path)
                except Exception:
                    studio_metadata[studio_key] = None

        # Enrich parts with metadata
        for key, part in parts.items():
            studio_key = f"{part['document_id']}/{part['element_id']}"
            metadata = studio_metadata.get(studio_key)
            if metadata:
                bodies = metadata.get("bodies", [])
                for body in bodies:
                    if part["part_id"] and body.get("partId") == part["part_id"]:
                        mass = body.get("mass", [])
                        volume = body.get("volume", [])
                        part["mass"] = mass[0] if mass else None
                        part["mass_units"] = metadata.get("massUnits", "kg")
                        part["volume"] = volume[0] if volume else None
                        part["volume_units"] = metadata.get("volumeUnits", "m^3")
                        part["material"] = body.get("material", {}).get("name")
                        break

        return {
            "bom": list(parts.values()),
            "total_instances": len(instances),
            "unique_parts": len(parts),
        }

    async def get_bom_with_materials(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        material_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate a BOM enriched with aerospace material properties.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID
            material_key: Optional material key from AEROSPACE_MATERIALS (e.g., 'aluminum_7075')

        Returns:
            BOM data with material properties, mass estimates, and cost estimates
        """
        bom = await self.get_bom(document_id, workspace_id, element_id)
        if "error" in bom:
            return bom

        # If no material specified, try to infer from part names or default to aluminum
        inferred_material = material_key or "aluminum_7075"
        material = AEROSPACE_MATERIALS.get(inferred_material, AEROSPACE_MATERIALS["aluminum_7075"])

        total_mass_kg = 0.0
        total_cost_usd = 0.0

        for item in bom.get("bom", []):
            volume_m3 = item.get("volume")
            qty = item.get("quantity", 1)

            if volume_m3 is not None:
                mass_kg = volume_m3 * material["density_kg_m3"]
                cost_usd = mass_kg * material["cost_per_kg_usd"] * qty
                item["material"] = material["name"]
                item["material_key"] = inferred_material
                item["density_kg_m3"] = material["density_kg_m3"]
                item["yield_strength_mpa"] = material["yield_strength_mpa"]
                item["uts_mpa"] = material["uts_mpa"]
                item["fatigue_resistance"] = material["fatigue_resistance"]
                item["mass_kg"] = mass_kg
                item["cost_per_unit_usd"] = round(cost_usd / qty, 2)
                item["total_cost_usd"] = round(cost_usd, 2)
                total_mass_kg += mass_kg * qty
                total_cost_usd += cost_usd
            else:
                item["material"] = material["name"]
                item["note"] = "Mass/cost unavailable — volume not found"

        bom["total_mass_kg"] = round(total_mass_kg, 4)
        bom["total_cost_usd"] = round(total_cost_usd, 2)
        bom["material_used"] = material["name"]
        return bom

    async def analyze_assembly(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Analyze assembly mates, connectivity, and constraint health.

        Identifies unmated parts, summarizes mate types, and builds a
        connectivity graph between instances.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID

        Returns:
            Analysis dict with mates, unmated_parts, connectivity, stats, warnings
        """
        # Fetch assembly definition with mate features included
        assembly = await self.get_assembly_definition(
            document_id, workspace_id, element_id, params={"includeMateFeatures": True}
        )
        root = assembly.get("rootAssembly", {})
        instances = root.get("instances", [])
        features = root.get("features", [])

        # Also fetch detailed feature parameters
        feature_detail = await self.get_features(document_id, workspace_id, element_id)
        detailed_features = {f.get("featureId", ""): f for f in feature_detail.get("features", [])}

        # Build instance lookup
        instance_map: Dict[str, Dict[str, Any]] = {}
        for inst in instances:
            inst_id = inst.get("id", "")
            if inst_id:
                instance_map[inst_id] = inst

        # Analyze mates
        mates: List[Dict[str, Any]] = []
        instance_mate_count: Dict[str, int] = {}
        mate_type_counts: Dict[str, int] = {}

        for feat in features:
            feat_type = feat.get("typeName", feat.get("btType", ""))
            if feat_type not in ("mate", "BTMMate-64"):
                continue

            feat_id = feat.get("featureId", "")
            feat_name = feat.get("name", "Unnamed")

            # Get detailed parameters
            detail = detailed_features.get(feat_id, {})
            params = detail.get("parameters", [])

            mate_type = "UNKNOWN"
            for p in params:
                if p.get("parameterId") == "mateType":
                    mate_type = p.get("value", "UNKNOWN")
                    break

            mate_type_counts[mate_type] = mate_type_counts.get(mate_type, 0) + 1

            # Extract connected instance IDs from matedEntities
            connected_ids: List[str] = []
            mated_entities = feat.get("matedEntities", [])
            for entity in mated_entities:
                occ_path = entity.get("matedOccurrence", [])
                if occ_path:
                    inst_id = occ_path[0]
                    if inst_id and inst_id not in connected_ids:
                        connected_ids.append(inst_id)
                    instance_mate_count[inst_id] = instance_mate_count.get(inst_id, 0) + 1

            mates.append(
                {
                    "feature_id": feat_id,
                    "name": feat_name,
                    "mate_type": mate_type,
                    "connected_instances": connected_ids,
                }
            )

        # Identify unmated parts
        unmated: List[Dict[str, Any]] = []
        for inst_id, inst in instance_map.items():
            if instance_mate_count.get(inst_id, 0) == 0:
                unmated.append(
                    {
                        "instance_id": inst_id,
                        "name": inst.get("name", "Unnamed"),
                        "part_id": inst.get("partId", ""),
                        "element_id": inst.get("elementId", ""),
                    }
                )

        # Build connectivity graph
        connectivity: Dict[str, List[str]] = {}
        for mate in mates:
            connected = mate["connected_instances"]
            for inst_id in connected:
                if inst_id not in connectivity:
                    connectivity[inst_id] = []
                for other_id in connected:
                    if other_id != inst_id and other_id not in connectivity[inst_id]:
                        connectivity[inst_id].append(other_id)

        # Warnings
        warnings: List[str] = []
        if unmated:
            warnings.append(f"{len(unmated)} unmated part(s) can move freely.")
        for inst_id, count in instance_mate_count.items():
            if count == 1:
                inst_name = instance_map.get(inst_id, {}).get("name", inst_id)
                warnings.append(f"'{inst_name}' is held by only 1 mate — may be under-constrained.")

        # Sub-assembly check: parts not connected to the main component graph
        if connectivity and len(connectivity) < len(instance_map):
            connected_set = set(connectivity.keys())
            all_ids = set(instance_map.keys())
            isolated = all_ids - connected_set - {u["instance_id"] for u in unmated}
            if isolated:
                warnings.append(f"{len(isolated)} part(s) are in isolated sub-graphs.")

        return {
            "total_instances": len(instances),
            "total_mates": len(mates),
            "mate_type_summary": mate_type_counts,
            "mates": mates,
            "unmated_parts": unmated,
            "mated_count": len(instance_map) - len(unmated),
            "unmated_count": len(unmated),
            "connectivity": connectivity,
            "warnings": warnings,
        }

    async def enhanced_bom(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        include_costs: bool = False,
    ) -> Dict[str, Any]:
        """Generate an enhanced BOM with metadata, costs, and supplier info.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Assembly element ID
            include_costs: Whether to include placeholder cost fields

        Returns:
            Enhanced BOM with part numbers, suppliers, costs, lead times
        """
        base = await self.get_bom(document_id, workspace_id, element_id)
        bom_items = base.get("bom", [])

        enhanced = []
        total_cost = 0.0

        for item in bom_items:
            # Try to fetch part metadata from the Part Studio
            part_number = ""
            supplier = ""
            material = item.get("material", "")
            cost_per_unit = 0.0
            lead_time_days = 0

            if item.get("element_id"):
                try:
                    path = (
                        f"/api/v9/partstudios/d/{item['document_id']}"
                        f"/w/{workspace_id}/e/{item['element_id']}/metadata"
                    )
                    meta = await self.client.get(path)
                    # Extract custom properties if available
                    props = meta.get("properties", [])
                    for prop in props:
                        pname = prop.get("name", "").lower()
                        pval = prop.get("value", "")
                        if "part number" in pname or "partnumber" in pname:
                            part_number = str(pval)
                        elif "supplier" in pname:
                            supplier = str(pval)
                        elif "cost" in pname:
                            try:
                                cost_per_unit = float(pval)
                            except (ValueError, TypeError):
                                cost_per_unit = 0.0
                        elif "lead" in pname or "leadtime" in pname:
                            try:
                                lead_time_days = int(float(pval))
                            except (ValueError, TypeError):
                                lead_time_days = 0
                except Exception:
                    pass

            qty = item.get("quantity", 1)
            line_cost = cost_per_unit * qty
            total_cost += line_cost

            enhanced.append(
                {
                    "name": item.get("name", "Unknown"),
                    "part_number": part_number or f"PN-{item.get('part_id', 'UNK')[:8]}",
                    "quantity": qty,
                    "document_id": item.get("document_id"),
                    "element_id": item.get("element_id"),
                    "part_id": item.get("part_id"),
                    "material": material,
                    "mass_kg": item.get("mass"),
                    "supplier": supplier or "TBD",
                    "cost_per_unit": round(cost_per_unit, 2) if include_costs else None,
                    "lead_time_days": lead_time_days if include_costs else None,
                    "line_cost": round(line_cost, 2) if include_costs else None,
                }
            )

        return {
            "bom": enhanced,
            "total_instances": base.get("total_instances", 0),
            "unique_parts": base.get("unique_parts", 0),
            "total_cost": round(total_cost, 2) if include_costs else None,
            "currency": "USD" if include_costs else None,
        }

    async def bom_export_csv(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> str:
        """Export the BOM as a CSV string.

        Returns:
            CSV-formatted BOM data
        """
        bom_data = await self.enhanced_bom(
            document_id, workspace_id, element_id, include_costs=True
        )
        items = bom_data.get("bom", [])

        lines = [
            "Item,Name,Part Number,Quantity,Material,Mass (kg),Supplier,Cost/Unit,Line Cost"
        ]
        for i, item in enumerate(items, 1):
            lines.append(
                f'"{i}",'
                f'"{item["name"]}",'
                f'"{item["part_number"]}",'
                f'"{item["quantity"]}",'
                f'"{item["material"] or ""}",'
                f'"{item["mass_kg"] or ""}",'
                f'"{item["supplier"]}",'
                f'"{item["cost_per_unit"] or ""}",'
                f'"{item["line_cost"] or ""}"'
            )

        lines.append(f",,,,,,,Total,{bom_data.get('total_cost', '')}")
        return "\n".join(lines)
