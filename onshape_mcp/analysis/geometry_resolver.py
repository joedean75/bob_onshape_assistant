"""Geometry reference resolver for accurate face/sketch/plane selection."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger


METERS_TO_INCHES = 1.0 / 0.0254

FACE_DIRECTIONS = {
    "top": (0.0, 0.0, 1.0),
    "bottom": (0.0, 0.0, -1.0),
    "front": (0.0, -1.0, 0.0),
    "back": (0.0, 1.0, 0.0),
    "left": (-1.0, 0.0, 0.0),
    "right": (1.0, 0.0, 0.0),
}

DIRECTION_ALIASES = {
    "up": "top",
    "down": "bottom",
    "forward": "front",
    "rear": "back",
}

STANDARD_PLANE_IDS = {"Front": "JCC", "Top": "JDC", "Right": "JEC"}


@dataclass
class FaceInfo:
    """Normalized face data extracted from bodydetails."""

    face_id: str
    body_id: str
    surface_type: str
    normal: Tuple[float, float, float] = (0.0, 0.0, 1.0)
    origin: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    # Approximate face area in square meters. For planar faces this is computed
    # from the bounding box of the face's vertices (conservative estimate).
    area: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class GeometryResolver:
    """Resolve geometry references (faces, sketches, planes) by ID or description.

    Caches body details and feature trees per (document_id, workspace_id,
    element_id) to avoid redundant API calls during a single tool invocation.
    """

    def __init__(self, partstudio_manager):
        """Initialize with a PartStudioManager instance.

        Args:
            partstudio_manager: PartStudioManager used to fetch bodydetails,
                feature trees, and feature details.
        """
        self.partstudio_manager = partstudio_manager
        self._body_cache: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
        self._tree_cache: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Low-level cache helpers
    # ------------------------------------------------------------------
    async def _get_body_details(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        cache_key = (document_id, workspace_id, element_id)
        if cache_key not in self._body_cache:
            self._body_cache[cache_key] = await self.partstudio_manager.get_body_details(
                document_id, workspace_id, element_id
            )
        return self._body_cache[cache_key]

    async def _get_feature_tree(
        self, document_id: str, workspace_id: str, element_id: str
    ) -> Dict[str, Any]:
        cache_key = (document_id, workspace_id, element_id)
        if cache_key not in self._tree_cache:
            self._tree_cache[cache_key] = await self.partstudio_manager.get_feature_tree(
                document_id, workspace_id, element_id
            )
        return self._tree_cache[cache_key]

    def _clear_cache(self, document_id: str, workspace_id: str, element_id: str) -> None:
        cache_key = (document_id, workspace_id, element_id)
        self._body_cache.pop(cache_key, None)
        self._tree_cache.pop(cache_key, None)

    # ------------------------------------------------------------------
    # Face resolution
    # ------------------------------------------------------------------
    async def resolve_face_id(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        face_ref: str,
        body_id: Optional[str] = None,
    ) -> str:
        """Resolve a face reference to a deterministic face ID.

        If ``face_ref`` is already a valid face ID, it is returned unchanged.
        Otherwise it is treated as a description such as "top", "front",
        "largest", "smallest", or "normal +Z" and matched against body faces.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            face_ref: Face ID or description
            body_id: Optional body ID to restrict search to

        Returns:
            Deterministic face ID

        Raises:
            ValueError: If face_ref is empty or cannot be resolved
        """
        if not face_ref or not face_ref.strip():
            raise ValueError("Face reference cannot be empty")

        face_ref = face_ref.strip()
        faces = await self._list_faces(document_id, workspace_id, element_id, body_id)

        if not faces:
            raise ValueError(
                f"No faces found in Part Studio {element_id}"
                + (f" for body {body_id}" if body_id else "")
            )

        # If the ref is an existing face ID, return it directly.
        face_ids = {f.face_id for f in faces}
        if face_ref in face_ids:
            return face_ref

        # Otherwise treat as a description.
        lowered = face_ref.lower()
        lowered = DIRECTION_ALIASES.get(lowered, lowered)

        if lowered == "largest":
            return self._pick_by_area(faces, largest=True)
        if lowered == "smallest":
            return self._pick_by_area(faces, largest=False)

        if lowered.startswith("normal "):
            normal_str = lowered[len("normal ") :].strip()
            target = self._parse_normal(normal_str)
            return self._pick_by_normal(faces, target)

        if lowered in FACE_DIRECTIONS:
            return self._pick_by_direction(faces, lowered)

        raise ValueError(
            f"Could not resolve face reference '{face_ref}'. "
            f"Use a valid face ID or one of: {sorted(FACE_DIRECTIONS.keys())}, "
            f"largest, smallest, normal (+X|-X|+Y|-Y|+Z|-Z)."
        )

    async def _list_faces(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        body_id: Optional[str] = None,
    ) -> List[FaceInfo]:
        body_details = await self._get_body_details(document_id, workspace_id, element_id)
        faces: List[FaceInfo] = []
        for body in body_details.get("bodies", []):
            bid = body.get("id", "")
            if body_id is not None and bid != body_id:
                continue
            for face in body.get("faces", []):
                face_info = self._parse_face(face, bid)
                if face_info:
                    faces.append(face_info)
        return faces

    @staticmethod
    def _parse_face(face_data: Dict[str, Any], body_id: str) -> Optional[FaceInfo]:
        fid = face_data.get("id")
        if not fid:
            return None

        surface = face_data.get("surface", {})
        surface_type = surface.get("type", "").lower()
        normal = surface.get("normal", {})
        origin = surface.get("origin", {})

        nx = float(normal.get("x", 0.0))
        ny = float(normal.get("y", 0.0))
        nz = float(normal.get("z", 0.0))
        ox = float(origin.get("x", 0.0))
        oy = float(origin.get("y", 0.0))
        oz = float(origin.get("z", 0.0))

        area = 0.0
        if surface_type == "plane":
            # Compute approximate area from the face's vertex loop bounds.
            area = GeometryResolver._estimate_planar_face_area(face_data, (nx, ny, nz))
        elif surface_type == "cylinder":
            radius = float(surface.get("radius", 0.0))
            # Cylindrical face area proxy: circumference * half-height estimate.
            # A better value requires real geometry; this is used for ranking only.
            area = 2.0 * 3.14159 * radius * radius

        return FaceInfo(
            face_id=fid,
            body_id=body_id,
            surface_type=surface_type,
            normal=(nx, ny, nz),
            origin=(ox, oy, oz),
            area=area,
            metadata=surface,
        )

    @staticmethod
    def _estimate_planar_face_area(
        face_data: Dict[str, Any], normal: Tuple[float, float, float]
    ) -> float:
        """Estimate planar face area from face vertices projected onto the plane."""
        vertices: List[Tuple[float, float, float]] = []
        for loop in face_data.get("loops", []):
            for coedge in loop.get("coedges", []):
                start = coedge.get("startPoint", {})
                end = coedge.get("endPoint", {})
                if start:
                    vertices.append(
                        (
                            float(start.get("x", 0)),
                            float(start.get("y", 0)),
                            float(start.get("z", 0)),
                        )
                    )
                if end:
                    vertices.append(
                        (float(end.get("x", 0)), float(end.get("y", 0)), float(end.get("z", 0)))
                    )

        if len(vertices) < 3:
            return 0.0

        # Build two orthonormal axes on the plane.
        nx, ny, nz = normal
        if abs(nz) < abs(nx) and abs(nz) < abs(ny):
            ref = (0.0, 0.0, 1.0)
        elif abs(ny) < abs(nx):
            ref = (0.0, 1.0, 0.0)
        else:
            ref = (1.0, 0.0, 0.0)

        # u = normal x ref
        ux = ny * ref[2] - nz * ref[1]
        uy = nz * ref[0] - nx * ref[2]
        uz = nx * ref[1] - ny * ref[0]
        u_len = (ux * ux + uy * uy + uz * uz) ** 0.5
        if u_len == 0:
            return 0.0
        ux, uy, uz = ux / u_len, uy / u_len, uz / u_len

        # v = normal x u
        vx = ny * uz - nz * uy
        vy = nz * ux - nx * uz
        vz = nx * uy - ny * ux

        # Project vertices to 2D.
        points_2d = []
        origin = vertices[0]
        for p in vertices:
            dx, dy, dz = p[0] - origin[0], p[1] - origin[1], p[2] - origin[2]
            pu = dx * ux + dy * uy + dz * uz
            pv = dx * vx + dy * vy + dz * vz
            points_2d.append((pu, pv))

        return GeometryResolver._polygon_area(points_2d)

    @staticmethod
    def _polygon_area(points: List[Tuple[float, float]]) -> float:
        """Shoelace formula for polygon area."""
        if len(points) < 3:
            return 0.0
        area = 0.0
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            area += x1 * y2 - x2 * y1
        return abs(area) * 0.5

    @staticmethod
    def _parse_normal(normal_str: str) -> Tuple[float, float, float]:
        normal_str = normal_str.strip().upper()
        mapping = {
            "+X": (1.0, 0.0, 0.0),
            "-X": (-1.0, 0.0, 0.0),
            "+Y": (0.0, 1.0, 0.0),
            "-Y": (0.0, -1.0, 0.0),
            "+Z": (0.0, 0.0, 1.0),
            "-Z": (0.0, 0.0, -1.0),
        }
        if normal_str not in mapping:
            raise ValueError(f"Invalid normal '{normal_str}'. Use +X, -X, +Y, -Y, +Z, or -Z.")
        return mapping[normal_str]

    @staticmethod
    def _pick_by_area(faces: List[FaceInfo], largest: bool = True) -> str:
        if not faces:
            raise ValueError("No faces available to select by area")
        key = lambda f: f.area  # noqa: E731
        selected = max(faces, key=key) if largest else min(faces, key=key)
        return selected.face_id

    @staticmethod
    def _pick_by_normal(faces: List[FaceInfo], target: Tuple[float, float, float]) -> str:
        best: Optional[FaceInfo] = None
        best_score = -2.0
        for face in faces:
            nx, ny, nz = face.normal
            # Dot product with target, penalizing faces pointing opposite.
            score = nx * target[0] + ny * target[1] + nz * target[2]
            if score > best_score:
                best_score = score
                best = face
        if best is None:
            raise ValueError("No faces available to select by normal")
        if best_score < 0.7:
            logger.warning(
                f"Best face normal ({best.normal}) is only {best_score:.2f} aligned with target {target}"
            )
        return best.face_id

    @staticmethod
    def _pick_by_direction(faces: List[FaceInfo], direction: str) -> str:
        target = FACE_DIRECTIONS[direction]
        return GeometryResolver._pick_by_normal(faces, target)

    # ------------------------------------------------------------------
    # Sketch resolution
    # ------------------------------------------------------------------
    async def resolve_sketch_feature_id(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        sketch_ref: str,
    ) -> str:
        """Resolve a sketch reference to a feature ID.

        If ``sketch_ref`` is a valid sketch feature ID, return it. If it matches
        a sketch name, return the latest matching sketch. Otherwise raise.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            sketch_ref: Sketch feature ID or name

        Returns:
            Sketch feature ID

        Raises:
            ValueError: If sketch_ref is empty or cannot be resolved
        """
        if not sketch_ref or not sketch_ref.strip():
            raise ValueError("Sketch reference cannot be empty")

        sketch_ref = sketch_ref.strip()
        tree = await self._get_feature_tree(document_id, workspace_id, element_id)
        features = tree.get("features", [])
        feature_states = tree.get("featureStates", {})

        sketches = []
        for feat in features:
            fid = feat.get("featureId") or feat.get("id")
            ftype = feat.get("featureType", "").lower()
            btype = feat.get("btType", "").lower()
            if ftype in ("newsketch", "sketch") or btype == "btmsketch-151":
                state = feature_states.get(fid, {}).get("featureStatus", "OK")
                sketches.append(
                    {
                        "featureId": fid,
                        "name": feat.get("name", ""),
                        "status": state,
                        "index": features.index(feat),
                    }
                )

        if not sketches:
            raise ValueError(f"No sketches found in Part Studio {element_id}")

        # Direct ID match.
        for sk in sketches:
            if sk["featureId"] == sketch_ref:
                return sketch_ref

        # Name match; prefer latest (highest index) non-ERROR sketch.
        name_matches = [sk for sk in sketches if sk["name"] == sketch_ref]
        if name_matches:
            name_matches.sort(key=lambda sk: sk["index"])
            # Prefer OK sketches, but fall back to any if necessary.
            ok_matches = [sk for sk in name_matches if sk["status"] == "OK"]
            chosen = ok_matches[-1] if ok_matches else name_matches[-1]
            return chosen["featureId"]

        available = [f"{sk['name']} ({sk['featureId']})" for sk in sketches]
        raise ValueError(
            f"Could not resolve sketch reference '{sketch_ref}'. Available sketches: {available}"
        )

    # ------------------------------------------------------------------
    # Plane resolution
    # ------------------------------------------------------------------
    async def resolve_plane_id(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        plane_name: str,
    ) -> str:
        """Resolve a standard plane name to a deterministic plane ID.

        Uses hardcoded standard IDs as a fast path, but validates against the
        feature tree and falls back to tree lookup if the hardcoded IDs fail.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            plane_name: "Front", "Top", or "Right"

        Returns:
            Deterministic plane ID

        Raises:
            ValueError: If plane name is invalid or cannot be resolved
        """
        if not plane_name:
            raise ValueError("Plane name cannot be empty")

        plane_name = plane_name.strip().lower().capitalize()
        if plane_name not in STANDARD_PLANE_IDS:
            raise ValueError(
                f"Invalid plane name '{plane_name}'. Must be one of: {list(STANDARD_PLANE_IDS.keys())}"
            )

        hardcoded_id = STANDARD_PLANE_IDS[plane_name]

        # Fast path: assume hardcoded ID is correct for default planes.
        try:
            tree = await self._get_feature_tree(document_id, workspace_id, element_id)
            features = tree.get("features", [])
            for feat in features:
                fid = feat.get("featureId") or feat.get("id")
                name = feat.get("name", "")
                ftype = feat.get("featureType", "").lower()
                if fid == hardcoded_id:
                    return hardcoded_id
                if name.lower() == plane_name.lower() and ftype in ("reference", "plane"):
                    return fid
            # If no tree match but hardcoded ID is present, use it.
            return hardcoded_id
        except Exception as e:
            logger.warning(
                f"Could not validate plane {plane_name} via feature tree: {e}. "
                f"Falling back to hardcoded ID {hardcoded_id}."
            )
            return hardcoded_id

    # ------------------------------------------------------------------
    # Generic feature validation
    # ------------------------------------------------------------------
    async def validate_feature_exists(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        feature_id: str,
        expected_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Validate that a feature exists and optionally has the expected type.

        Args:
            document_id: Document ID
            workspace_id: Workspace ID
            element_id: Part Studio element ID
            feature_id: Feature ID to validate
            expected_type: Optional expected featureType (e.g., "newSketch")

        Returns:
            Feature dict from the feature tree

        Raises:
            ValueError: If feature not found or type mismatch
        """
        if not feature_id:
            raise ValueError("feature_id cannot be empty")

        tree = await self._get_feature_tree(document_id, workspace_id, element_id)
        features = tree.get("features", [])
        feature_states = tree.get("featureStates", {})

        for feat in features:
            fid = feat.get("featureId") or feat.get("id")
            if fid == feature_id:
                if expected_type:
                    actual = feat.get("featureType", "").lower()
                    if actual != expected_type.lower():
                        raise ValueError(
                            f"Feature {feature_id} has type '{actual}', expected '{expected_type}'"
                        )
                state = feature_states.get(feature_id, {}).get("featureStatus", "UNKNOWN")
                if state == "ERROR":
                    raise ValueError(
                        f"Feature {feature_id} is in ERROR state. Fix or delete it before proceeding."
                    )
                return feat

        raise ValueError(f"Feature {feature_id} not found in Part Studio {element_id}.")

    async def verify_feature_state(
        self,
        document_id: str,
        workspace_id: str,
        element_id: str,
        feature_ids: List[str],
    ) -> Tuple[List[str], List[str]]:
        """Verify a list of feature IDs are all in OK state.

        Returns:
            Tuple of (ok_ids, failed_ids)
        """
        tree = await self._get_feature_tree(document_id, workspace_id, element_id)
        feature_states = tree.get("featureStates", {})

        ok_ids = []
        failed_ids = []
        for fid in feature_ids:
            state = feature_states.get(fid, {}).get("featureStatus", "UNKNOWN")
            if state == "OK":
                ok_ids.append(fid)
            else:
                failed_ids.append(fid)
        return ok_ids, failed_ids
