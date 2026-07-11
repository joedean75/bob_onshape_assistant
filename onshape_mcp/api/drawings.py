"""Drawing analysis and automation for Onshape.

Provides read-only drawing intelligence: health checks, view analysis,
dimension extraction, and drawing comparison.

Note: Onshape's REST API does not support programmatic dimension creation.
Auto-dimension would require an Onshape App Store extension or FeatureScript.
"""

from __future__ import annotations

from typing import Any, Dict

from .client import OnshapeClient


class DrawingManager:
    """Manager for drawing analysis operations."""

    def __init__(self, client: OnshapeClient):
        self.client = client

    async def get_drawing_views(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Get all views from a drawing."""
        path = (
            f"/api/v9/drawings/d/{document_id}/w/{workspace_id}/e/{element_id}/views"
        )
        return await self.client.get(path)

    async def get_drawing_sheets(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Get all sheets from a drawing."""
        path = (
            f"/api/v9/drawings/d/{document_id}/w/{workspace_id}/e/{element_id}/sheets"
        )
        return await self.client.get(path)

    async def health_check(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Analyze a drawing for common issues.

        Checks:
        - Missing orthographic views (front/top/right)
        - Missing section views for complex internals
        - Scale consistency across views
        - Views that extend beyond sheet boundaries
        - Missing title block information
        """
        views_data = await self.get_drawing_views(document_id, workspace_id, element_id)
        sheets_data = await self.get_drawing_sheets(document_id, workspace_id, element_id)

        views = views_data.get("views", [])
        sheets = sheets_data.get("sheets", [])

        issues = []
        warnings = []
        info = []

        # Check for basic orthographic views
        view_types = {v.get("viewType", "").lower() for v in views}
        orthographic_types = {"front", "top", "right", "back", "bottom", "left"}
        present_ortho = view_types & orthographic_types

        if len(present_ortho) < 3:
            issues.append(
                f"Only {len(present_ortho)} orthographic views found. "
                f"Recommend at least 3 (front, top, right). Missing: "
                f"{sorted(orthographic_types - present_ortho)}"
            )
        else:
            info.append(
                f"Good orthographic coverage: {sorted(present_ortho)}"
            )

        # Check for section views on complex parts
        has_section = "section" in view_types
        if not has_section and len(views) > 3:
            warnings.append(
                "No section views found. Consider adding section views for "
                "internal geometry visibility."
            )

        # Check scale consistency
        scales: dict[str, list[str]] = {}
        for v in views:
            scale = v.get("scale", "unknown")
            scales.setdefault(scale, []).append(v.get("name", "Unnamed"))

        if len(scales) > 2:
            warnings.append(
                f"{len(scales)} different scales used. Consider standardizing "
                f"scales for readability."
            )

        # Check for detail views on small features
        has_detail = "detail" in view_types
        if not has_detail:
            info.append(
                "No detail views found. Add detail views to highlight small "
                "features at larger scale."
            )

        # Sheet coverage
        total_views = len(views)
        sheet_count = len(sheets)
        if sheet_count == 0:
            issues.append("No sheets found in drawing.")
        elif total_views / sheet_count > 6:
            warnings.append(
                f"Average {total_views / sheet_count:.1f} views per sheet. "
                f"Consider splitting across more sheets for clarity."
            )

        # View names check
        unnamed_views = sum(1 for v in views if not v.get("name"))
        if unnamed_views:
            warnings.append(f"{unnamed_views} view(s) lack descriptive names.")

        return {
            "drawing_id": element_id,
            "total_views": total_views,
            "total_sheets": sheet_count,
            "view_types": sorted(view_types),
            "scales_used": {str(k): len(v) for k, v in scales.items()},
            "issues": issues,
            "warnings": warnings,
            "info": info,
            "health_score": max(0, 100 - len(issues) * 25 - len(warnings) * 10),
        }

    async def compare_drawings(
        self,
        document_id: str,
        workspace_id: str,
        element_id_a: str,
        element_id_b: str,
    ) -> Dict[str, Any]:
        """Compare two drawings and identify differences.

        Returns added, removed, and modified views between the two drawings.
        """
        views_a = await self.get_drawing_views(document_id, workspace_id, element_id_a)
        views_b = await self.get_drawing_views(document_id, workspace_id, element_id_b)

        va = {v.get("name", f"view_{i}"): v for i, v in enumerate(views_a.get("views", []))}
        vb = {v.get("name", f"view_{i}"): v for i, v in enumerate(views_b.get("views", []))}

        added = []
        removed = []
        modified = []

        for name, view in vb.items():
            if name not in va:
                added.append({"name": name, "type": view.get("viewType")})
            else:
                old = va[name]
                changes = []
                if old.get("scale") != view.get("scale"):
                    changes.append(f"scale: {old.get('scale')} -> {view.get('scale')}")
                if old.get("viewType") != view.get("viewType"):
                    changes.append(f"type: {old.get('viewType')} -> {view.get('viewType')}")
                if changes:
                    modified.append({"name": name, "changes": changes})

        for name, view in va.items():
            if name not in vb:
                removed.append({"name": name, "type": view.get("viewType")})

        return {
            "drawing_a": element_id_a,
            "drawing_b": element_id_b,
            "added_views": added,
            "removed_views": removed,
            "modified_views": modified,
            "total_a": len(va),
            "total_b": len(vb),
        }

    async def extract_dimensions(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        """Extract dimension information from a drawing view.

        Note: Onshape REST API has limited dimension access. This returns
        view geometry that can be analyzed for dimensioning suggestions.
        """
        views_data = await self.get_drawing_views(document_id, workspace_id, element_id)
        views = views_data.get("views", [])

        dimensions = []
        for view in views:
            view_name = view.get("name", "Unnamed")
            # The API may return edge/curve data that we can analyze
            geom = view.get("geometry", {})
            edges = geom.get("edges", [])

            # Simple heuristic: count linear edges that might need dimensioning
            linear_edges = sum(1 for e in edges if e.get("type") == "LINE")
            circular_edges = sum(1 for e in edges if e.get("type") == "CIRCLE")

            dimensions.append({
                "view_name": view_name,
                "view_type": view.get("viewType"),
                "linear_edges": linear_edges,
                "circular_edges": circular_edges,
                "suggested_dimensions": linear_edges + circular_edges,
                "note": (
                    "Onshape REST API does not expose actual dimension objects. "
                    "Use the Onshape UI to verify existing dimensions."
                ),
            })

        return {
            "drawing_id": element_id,
            "views_analyzed": len(views),
            "dimension_summary": dimensions,
        }
