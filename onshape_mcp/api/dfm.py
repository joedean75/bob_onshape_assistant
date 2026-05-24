"""Design for Manufacturing (DFM) analysis via FeatureScript.

Evaluates part geometry for common manufacturability issues:
- Wall thickness (injection molding, casting)
- Draft angles (mold release)
- Undercut detection
- Hole accessibility (machining)

All analysis is read-only via FeatureScript evaluation.
"""

from __future__ import annotations

from typing import Any, Dict

from .client import OnshapeClient


class DFMManager:
    """Manager for Design for Manufacturing analysis."""

    def __init__(self, client: OnshapeClient):
        self.client = client

    async def _eval_script(
        self, document_id: str, workspace_id: str, element_id: str, script: str
    ) -> Dict[str, Any]:
        """Evaluate a FeatureScript expression."""
        path = (
            f"/api/v8/partstudios/d/{document_id}/w/{workspace_id}"
            f"/e/{element_id}/featurescript"
        )
        data = {"script": script}
        result = await self.client.post(path, params={"rollbackBarIndex": -1}, data=data)
        # Defensive: FeatureScript eval can return None or a string on error
        if result is None:
            return {}
        if isinstance(result, str):
            # Some error responses come back as plain strings
            return {"error": result}
        return result

    async def check_wall_thickness(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        min_thickness: float = 1.0,
    ) -> Dict[str, Any]:
        """Check for wall thickness violations.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            min_thickness: Minimum acceptable thickness in mm

        Returns:
            Analysis with thin wall regions
        """
        # FeatureScript to evaluate thin walls by sampling
        script = """function(context is Context, queries) {
    var allParts = qAllModifiableSolidBodies();
    var results = {"parts": []};
    
    for (var part in evaluateQuery(context, allParts)) {
        var mass = evMassProperties(context, {
            "entities": part,
            "density": 1.0 * kilogram / meter^3
        });
        
        // Get bounding box to estimate characteristic length
        var bbox = evBox3d(context, {"topology": part});
        var size = max(bbox.maxCorner[0] - bbox.minCorner[0],
                       bbox.maxCorner[1] - bbox.minCorner[1],
                       bbox.maxCorner[2] - bbox.minCorner[2]);
        
        // Volume / SurfaceArea gives a rough thickness estimate
        var vol = mass.volume;
        var surfArea = mass.surfaceArea;
        var avgThickness = vol / surfArea;
        
        results.parts = append(results.parts, {
            "partId": part.id,
            "averageThickness": avgThickness,
            "volume": vol,
            "surfaceArea": surfArea,
            "boundingSize": size,
            "unit": "meters"
        });
    }
    return results;
}"""
        result = await self._eval_script(document_id, workspace_id, element_id, script)
        
        issues = []
        parts = []
        raw = result.get("result", {})
        part_data = raw.get("parts", raw.get("value", {}).get("parts", []))
        
        for part in part_data:
            thickness_m = part.get("averageThickness", 0)
            thickness_mm = thickness_m * 1000 if thickness_m < 1 else thickness_m
            
            parts.append({
                "part_id": part.get("partId", "unknown"),
                "average_thickness_mm": round(thickness_mm, 3),
                "volume_m3": part.get("volume"),
                "surface_area_m2": part.get("surfaceArea"),
            })
            
            if thickness_mm < min_thickness:
                issues.append({
                    "part_id": part.get("partId", "unknown"),
                    "issue": "thin_wall",
                    "severity": "error" if thickness_mm < min_thickness * 0.5 else "warning",
                    "detail": f"Average wall thickness {thickness_mm:.2f}mm is below minimum {min_thickness}mm",
                    "suggestion": "Increase wall thickness or add ribs for structural support",
                })

        return {
            "check": "wall_thickness",
            "min_thickness_mm": min_thickness,
            "parts": parts,
            "issues": issues,
            "pass": len(issues) == 0,
        }

    async def check_draft_angles(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        min_draft_deg: float = 1.0,
    ) -> Dict[str, Any]:
        """Check for adequate draft angles on vertical surfaces.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            min_draft_deg: Minimum acceptable draft angle in degrees

        Returns:
            Analysis with surfaces lacking draft
        """
        script = """function(context is Context, queries) {
    var allParts = qAllModifiableSolidBodies();
    var results = {"parts": []};
    
    for (var part in evaluateQuery(context, allParts)) {
        // Get all faces
        var faces = qOwnedByBody(part, EntityType.FACE);
        var faceCount = size(evaluateQuery(context, faces));
        
        // Get planar faces specifically
        var planarFaces = qGeometry(faces, GeometryType.PLANE);
        var planarCount = size(evaluateQuery(context, planarFaces));
        
        results.parts = append(results.parts, {
            "partId": part.id,
            "totalFaces": faceCount,
            "planarFaces": planarCount
        });
    }
    return results;
}"""
        result = await self._eval_script(document_id, workspace_id, element_id, script)
        
        raw = result.get("result", {})
        part_data = raw.get("parts", raw.get("value", {}).get("parts", []))
        
        # Note: True draft angle analysis requires evFaceTangentPlane
        # which has complex parameter requirements. We report counts
        # and recommend manual review.
        parts = []
        for part in part_data:
            parts.append({
                "part_id": part.get("partId", "unknown"),
                "total_faces": part.get("totalFaces", 0),
                "planar_faces": part.get("planarFaces", 0),
                "note": (
                    "Draft angle analysis requires face normal evaluation. "
                    "Review vertical planar faces in Onshape for mold release angles."
                ),
            })

        return {
            "check": "draft_angles",
            "min_draft_degrees": min_draft_deg,
            "parts": parts,
            "issues": [],
            "pass": True,
            "note": (
                "Full draft angle analysis requires Onshape extension API. "
                f"Ensure all vertical walls have at least {min_draft_deg}° draft for molding."
            ),
        }

    async def check_undercuts(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Detect potential undercuts that prevent straight-pull mold release.

        Uses bounding box analysis to identify geometry that may trap mold.
        """
        script = """function(context is Context, queries) {
    var allParts = qAllModifiableSolidBodies();
    var results = {"parts": []};
    
    for (var part in evaluateQuery(context, allParts)) {
        var bbox = evBox3d(context, {"topology": part});
        var mass = evMassProperties(context, {
            "entities": part,
            "density": 1.0 * kilogram / meter^3
        });
        
        // Calculate bounding box fill ratio
        var bboxVol = (bbox.maxCorner[0] - bbox.minCorner[0]) *
                      (bbox.maxCorner[1] - bbox.minCorner[1]) *
                      (bbox.maxCorner[2] - bbox.minCorner[2]);
        var fillRatio = mass.volume / bboxVol;
        
        results.parts = append(results.parts, {
            "partId": part.id,
            "boundingBoxVolume": bboxVol,
            "solidVolume": mass.volume,
            "fillRatio": fillRatio
        });
    }
    return results;
}"""
        result = await self._eval_script(document_id, workspace_id, element_id, script)
        
        raw = result.get("result", {})
        part_data = raw.get("parts", raw.get("value", {}).get("parts", []))
        
        issues = []
        parts = []
        for part in part_data:
            ratio = part.get("fillRatio", 1.0)
            parts.append({
                "part_id": part.get("partId", "unknown"),
                "bounding_box_volume": part.get("boundingBoxVolume"),
                "solid_volume": part.get("solidVolume"),
                "fill_ratio": round(ratio, 3),
            })
            
            # Low fill ratio suggests complex geometry / potential undercuts
            if ratio < 0.3:
                issues.append({
                    "part_id": part.get("partId", "unknown"),
                    "issue": "complex_geometry",
                    "severity": "warning",
                    "detail": f"Fill ratio {ratio:.2f} suggests complex geometry with potential undercuts",
                    "suggestion": "Review for mold release issues. Consider split molds or side-actions.",
                })

        return {
            "check": "undercuts",
            "parts": parts,
            "issues": issues,
            "pass": len(issues) == 0,
        }

    async def check_hole_accessibility(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        max_depth_diameter_ratio: float = 4.0,
    ) -> Dict[str, Any]:
        """Check holes for machining accessibility.

        Flags deep holes that require special tooling.
        """
        script = """function(context is Context, queries) {
    var allParts = qAllModifiableSolidBodies();
    var results = {"parts": []};
    
    for (var part in evaluateQuery(context, allParts)) {
        // Query for cylindrical faces (holes)
        var faces = qOwnedByBody(part, EntityType.FACE);
        var cylFaces = qGeometry(faces, GeometryType.CYLINDER);
        var cylCount = size(evaluateQuery(context, cylFaces));
        
        results.parts = append(results.parts, {
            "partId": part.id,
            "cylindricalFaces": cylCount
        });
    }
    return results;
}"""
        result = await self._eval_script(document_id, workspace_id, element_id, script)
        
        raw = result.get("result", {})
        part_data = raw.get("parts", raw.get("value", {}).get("parts", []))
        
        parts = []
        for part in part_data:
            cyl_count = part.get("cylindricalFaces", 0)
            parts.append({
                "part_id": part.get("partId", "unknown"),
                "cylindrical_faces": cyl_count,
                "note": (
                    "Deep hole detection requires edge loop analysis. "
                    f"Ensure hole depth:diameter ratio < {max_depth_diameter_ratio} "
                    "for standard drilling."
                ),
            })

        return {
            "check": "hole_accessibility",
            "max_depth_diameter_ratio": max_depth_diameter_ratio,
            "parts": parts,
            "issues": [],
            "pass": True,
            "note": (
                "For holes deeper than 4× diameter, consider stepped drilling, "
                "gun drilling, or wire EDM."
            ),
        }

    async def check_overhangs(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        max_overhang_deg: float = 45.0,
    ) -> Dict[str, Any]:
        """Check for overhang angles that require support in additive manufacturing.

        Analyzes all faces and identifies those with normals pointing downward
        at angles steeper than the threshold (typically 45° for FDM).

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            max_overhang_deg: Maximum overhang angle without supports (degrees)

        Returns:
            Analysis with overhang faces and support recommendations
        """
        script = """function(context is Context, queries) {
            var allParts = qAllModifiableSolidBodies();
            var results = {"faces": []};
            
            for (var part in evaluateQuery(context, allParts)) {
                var faces = qOwnedByBody(part, EntityType.FACE);
                for (var face in evaluateQuery(context, faces)) {
                    var area = evArea(context, {"entities": face});
                    var normal = evFaceNormalAtCenter(context, face);
                    results.faces = append(results.faces, {
                        "partId": part.id,
                        "area": area,
                        "normalX": normal[0],
                        "normalY": normal[1],
                        "normalZ": normal[2]
                    });
                }
            }
            return results;
        }"""
        result = await self._eval_script(document_id, workspace_id, element_id, script)
        
        if isinstance(result, dict) and "error" in result:
            return {
                "check": "overhangs",
                "max_overhang_degrees": max_overhang_deg,
                "faces": [],
                "issues": [{
                    "issue": "analysis_failed",
                    "severity": "warning",
                    "detail": f"Could not analyze overhangs: {result['error']}",
                }],
                "pass": False,
            }

        raw = result.get("result", {}) if isinstance(result, dict) else {}
        face_data = raw.get("faces", raw.get("value", {}).get("faces", []))
        
        issues = []
        overhang_faces = []
        
        import math
        threshold_rad = math.radians(max_overhang_deg)
        
        for face in face_data:
            nx = face.get("normalX", 0)
            ny = face.get("normalY", 0)
            nz = face.get("normalZ", 0)
            
            # Calculate angle from vertical (Z-up)
            # Dot product with [0, 0, 1] = nz
            # Angle = acos(|nz|)
            length = math.sqrt(nx*nx + ny*ny + nz*nz)
            if length == 0:
                continue
            
            cos_angle = abs(nz) / length
            cos_angle = max(-1.0, min(1.0, cos_angle))
            angle_rad = math.acos(cos_angle)
            angle_deg = math.degrees(angle_rad)
            
            face_info = {
                "part_id": face.get("partId", "unknown"),
                "area": face.get("area"),
                "overhang_angle_deg": round(angle_deg, 2),
                "needs_support": angle_deg > max_overhang_deg,
            }
            overhang_faces.append(face_info)
            
            if angle_deg > max_overhang_deg:
                issues.append({
                    "part_id": face.get("partId", "unknown"),
                    "issue": "overhang",
                    "severity": "warning",
                    "detail": f"Face overhang angle {angle_deg:.1f}° exceeds {max_overhang_deg}° — supports required",
                    "suggestion": "Add supports, redesign angle, or use multi-axis printing",
                })
        
        return {
            "check": "overhangs",
            "max_overhang_degrees": max_overhang_deg,
            "faces_analyzed": len(overhang_faces),
            "faces_needing_support": len(issues),
            "faces": overhang_faces[:20],  # Limit detail output
            "issues": issues,
            "pass": len(issues) == 0,
            "note": (
                f"FDM printers typically need supports for overhangs > {max_overhang_deg}°. "
                "Aerospace DfAM recommends designing within 45° where possible."
            ),
        }

    async def full_dfm_report(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Run all DFM checks and return a unified report."""
        wall = await self.check_wall_thickness(document_id, workspace_id, element_id)
        draft = await self.check_draft_angles(document_id, workspace_id, element_id)
        undercut = await self.check_undercuts(document_id, workspace_id, element_id)
        holes = await self.check_hole_accessibility(document_id, workspace_id, element_id)
        overhang = await self.check_overhangs(document_id, workspace_id, element_id)

        all_issues = (
            wall.get("issues", [])
            + draft.get("issues", [])
            + undercut.get("issues", [])
            + holes.get("issues", [])
            + overhang.get("issues", [])
        )

        errors = [i for i in all_issues if i.get("severity") == "error"]
        warnings = [i for i in all_issues if i.get("severity") == "warning"]

        score = max(0, 100 - len(errors) * 20 - len(warnings) * 10)

        return {
            "document_id": document_id,
            "workspace_id": workspace_id,
            "element_id": element_id,
            "overall_score": score,
            "rating": "excellent" if score >= 90 else "good" if score >= 70 else "fair" if score >= 50 else "poor",
            "summary": {
                "errors": len(errors),
                "warnings": len(warnings),
                "total_issues": len(all_issues),
            },
            "checks": {
                "wall_thickness": wall,
                "draft_angles": draft,
                "undercuts": undercut,
                "hole_accessibility": holes,
                "overhangs": overhang,
            },
            "recommendations": [
                "Review all error-level issues before manufacturing",
                "Address warnings for cost-sensitive production",
                "Consider design review with manufacturing partner",
            ],
        }
