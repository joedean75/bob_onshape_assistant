"""Unit tests for GeometryResolver."""

import pytest
from unittest.mock import AsyncMock

from onshape_mcp.analysis.geometry_resolver import GeometryResolver, FaceInfo


def _make_body_details(face_id: str, normal: tuple, origin: tuple = (0, 0, 0)) -> dict:
    return {
        "bodies": [
            {
                "id": "body1",
                "faces": [
                    {
                        "id": face_id,
                        "surface": {
                            "type": "plane",
                            "normal": {"x": normal[0], "y": normal[1], "z": normal[2]},
                            "origin": {"x": origin[0], "y": origin[1], "z": origin[2]},
                        },
                        "loops": [
                            {
                                "coedges": [
                                    {
                                        "startPoint": {"x": 0, "y": 0, "z": 0},
                                        "endPoint": {"x": 1, "y": 0, "z": 0},
                                    },
                                    {
                                        "startPoint": {"x": 1, "y": 0, "z": 0},
                                        "endPoint": {"x": 1, "y": 1, "z": 0},
                                    },
                                    {
                                        "startPoint": {"x": 1, "y": 1, "z": 0},
                                        "endPoint": {"x": 0, "y": 1, "z": 0},
                                    },
                                    {
                                        "startPoint": {"x": 0, "y": 1, "z": 0},
                                        "endPoint": {"x": 0, "y": 0, "z": 0},
                                    },
                                ]
                            }
                        ],
                    }
                ],
            }
        ]
    }


@pytest.fixture
def resolver():
    manager = AsyncMock()
    return GeometryResolver(manager)


class TestFaceParsing:
    """Tests for static face parsing helpers."""

    def test_parse_face_plane(self):
        face_data = {
            "id": "f1",
            "surface": {
                "type": "plane",
                "normal": {"x": 0, "y": 0, "z": 1},
                "origin": {"x": 1, "y": 2, "z": 3},
            },
        }
        info = GeometryResolver._parse_face(face_data, "b1")
        assert info is not None
        assert info.face_id == "f1"
        assert info.body_id == "b1"
        assert info.surface_type == "plane"
        assert info.normal == (0.0, 0.0, 1.0)
        assert info.origin == (1.0, 2.0, 3.0)

    def test_parse_face_missing_id(self):
        assert GeometryResolver._parse_face({}, "b1") is None

    def test_estimate_planar_face_area(self):
        face_data = {
            "loops": [
                {
                    "coedges": [
                        {
                            "startPoint": {"x": 0, "y": 0, "z": 0},
                            "endPoint": {"x": 2, "y": 0, "z": 0},
                        },
                        {
                            "startPoint": {"x": 2, "y": 0, "z": 0},
                            "endPoint": {"x": 2, "y": 3, "z": 0},
                        },
                        {
                            "startPoint": {"x": 2, "y": 3, "z": 0},
                            "endPoint": {"x": 0, "y": 3, "z": 0},
                        },
                        {
                            "startPoint": {"x": 0, "y": 3, "z": 0},
                            "endPoint": {"x": 0, "y": 0, "z": 0},
                        },
                    ]
                }
            ]
        }
        area = GeometryResolver._estimate_planar_face_area(face_data, (0, 0, 1))
        assert area == pytest.approx(6.0)

    def test_parse_normal_valid(self):
        assert GeometryResolver._parse_normal("+Z") == (0, 0, 1)
        assert GeometryResolver._parse_normal("-X") == (-1, 0, 0)

    def test_parse_normal_invalid(self):
        with pytest.raises(ValueError, match="Invalid normal"):
            GeometryResolver._parse_normal("foo")


class TestFaceSelection:
    """Tests for face selection heuristics."""

    def test_pick_by_direction_top(self):
        faces = [
            FaceInfo("f_bottom", "b1", "plane", normal=(0, 0, -1)),
            FaceInfo("f_top", "b1", "plane", normal=(0, 0, 1)),
        ]
        assert GeometryResolver._pick_by_direction(faces, "top") == "f_top"

    def test_pick_by_area(self):
        faces = [
            FaceInfo("small", "b1", "plane", normal=(0, 0, 1), area=1.0),
            FaceInfo("large", "b1", "plane", normal=(0, 0, 1), area=10.0),
        ]
        assert GeometryResolver._pick_by_area(faces, largest=True) == "large"
        assert GeometryResolver._pick_by_area(faces, largest=False) == "small"

    def test_pick_by_normal_anti_aligned_returns_face(self):
        faces = [FaceInfo("f1", "b1", "plane", normal=(0, 0, -1))]
        result = GeometryResolver._pick_by_normal(faces, (0, 0, 1))
        assert result == "f1"


class TestResolveFaceId:
    """Tests for async face ID resolution."""

    @pytest.mark.asyncio
    async def test_returns_existing_face_id(self, resolver):
        resolver.partstudio_manager.get_body_details = AsyncMock(
            return_value=_make_body_details("face_abc", (0, 0, 1))
        )
        result = await resolver.resolve_face_id("d", "w", "e", "face_abc")
        assert result == "face_abc"

    @pytest.mark.asyncio
    async def test_resolve_by_direction(self, resolver):
        resolver.partstudio_manager.get_body_details = AsyncMock(
            return_value=_make_body_details("face_top", (0, 0, 1))
        )
        result = await resolver.resolve_face_id("d", "w", "e", "top")
        assert result == "face_top"

    @pytest.mark.asyncio
    async def test_resolve_largest(self, resolver):
        body_details = {
            "bodies": [
                {
                    "id": "b1",
                    "faces": [
                        {
                            "id": "small",
                            "surface": {
                                "type": "plane",
                                "normal": {"x": 0, "y": 0, "z": 1},
                                "origin": {"x": 0, "y": 0, "z": 0},
                            },
                            "loops": [
                                {
                                    "coedges": [
                                        {
                                            "startPoint": {"x": 0, "y": 0, "z": 0},
                                            "endPoint": {"x": 1, "y": 0, "z": 0},
                                        },
                                        {
                                            "startPoint": {"x": 1, "y": 0, "z": 0},
                                            "endPoint": {"x": 1, "y": 1, "z": 0},
                                        },
                                        {
                                            "startPoint": {"x": 1, "y": 1, "z": 0},
                                            "endPoint": {"x": 0, "y": 1, "z": 0},
                                        },
                                        {
                                            "startPoint": {"x": 0, "y": 1, "z": 0},
                                            "endPoint": {"x": 0, "y": 0, "z": 0},
                                        },
                                    ]
                                }
                            ],
                        },
                        {
                            "id": "large",
                            "surface": {
                                "type": "plane",
                                "normal": {"x": 0, "y": 0, "z": 1},
                                "origin": {"x": 0, "y": 0, "z": 0},
                            },
                            "loops": [
                                {
                                    "coedges": [
                                        {
                                            "startPoint": {"x": 0, "y": 0, "z": 0},
                                            "endPoint": {"x": 3, "y": 0, "z": 0},
                                        },
                                        {
                                            "startPoint": {"x": 3, "y": 0, "z": 0},
                                            "endPoint": {"x": 3, "y": 3, "z": 0},
                                        },
                                        {
                                            "startPoint": {"x": 3, "y": 3, "z": 0},
                                            "endPoint": {"x": 0, "y": 3, "z": 0},
                                        },
                                        {
                                            "startPoint": {"x": 0, "y": 3, "z": 0},
                                            "endPoint": {"x": 0, "y": 0, "z": 0},
                                        },
                                    ]
                                }
                            ],
                        },
                    ],
                }
            ]
        }
        resolver.partstudio_manager.get_body_details = AsyncMock(return_value=body_details)
        result = await resolver.resolve_face_id("d", "w", "e", "largest")
        assert result == "large"

    @pytest.mark.asyncio
    async def test_empty_face_reference(self, resolver):
        with pytest.raises(ValueError, match="cannot be empty"):
            await resolver.resolve_face_id("d", "w", "e", "")

    @pytest.mark.asyncio
    async def test_unknown_face_reference(self, resolver):
        resolver.partstudio_manager.get_body_details = AsyncMock(
            return_value=_make_body_details("face_top", (0, 0, 1))
        )
        with pytest.raises(ValueError, match="Could not resolve face reference"):
            await resolver.resolve_face_id("d", "w", "e", "diagonal")


class TestResolveSketchFeatureId:
    """Tests for sketch feature ID resolution."""

    @pytest.mark.asyncio
    async def test_resolve_by_id(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(
            return_value={
                "features": [{"featureId": "sk1", "featureType": "newSketch", "name": "Sketch 1"}],
                "featureStates": {"sk1": {"featureStatus": "OK"}},
            }
        )
        result = await resolver.resolve_sketch_feature_id("d", "w", "e", "sk1")
        assert result == "sk1"

    @pytest.mark.asyncio
    async def test_resolve_by_name(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(
            return_value={
                "features": [{"featureId": "sk1", "featureType": "newSketch", "name": "Sketch 1"}],
                "featureStates": {"sk1": {"featureStatus": "OK"}},
            }
        )
        result = await resolver.resolve_sketch_feature_id("d", "w", "e", "Sketch 1")
        assert result == "sk1"

    @pytest.mark.asyncio
    async def test_resolve_prefers_ok_sketch(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(
            return_value={
                "features": [
                    {"featureId": "sk_error", "featureType": "newSketch", "name": "Dup"},
                    {"featureId": "sk_ok", "featureType": "newSketch", "name": "Dup"},
                ],
                "featureStates": {
                    "sk_error": {"featureStatus": "ERROR"},
                    "sk_ok": {"featureStatus": "OK"},
                },
            }
        )
        result = await resolver.resolve_sketch_feature_id("d", "w", "e", "Dup")
        assert result == "sk_ok"

    @pytest.mark.asyncio
    async def test_no_sketches(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(
            return_value={"features": [], "featureStates": {}}
        )
        with pytest.raises(ValueError, match="No sketches found"):
            await resolver.resolve_sketch_feature_id("d", "w", "e", "foo")


class TestResolvePlaneId:
    """Tests for plane ID resolution."""

    @pytest.mark.asyncio
    async def test_returns_hardcoded_id_when_tree_matches(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(
            return_value={
                "features": [{"featureId": "JCC", "featureType": "reference", "name": "Front"}]
            }
        )
        result = await resolver.resolve_plane_id("d", "w", "e", "Front")
        assert result == "JCC"

    @pytest.mark.asyncio
    async def test_falls_back_to_hardcoded_id(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(return_value={"features": []})
        result = await resolver.resolve_plane_id("d", "w", "e", "Top")
        assert result == "JDC"

    @pytest.mark.asyncio
    async def test_invalid_plane_name(self, resolver):
        with pytest.raises(ValueError, match="Invalid plane name"):
            await resolver.resolve_plane_id("d", "w", "e", "Back")


class TestValidateFeatureExists:
    """Tests for feature validation."""

    @pytest.mark.asyncio
    async def test_valid_feature(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(
            return_value={
                "features": [{"featureId": "f1", "featureType": "newSketch", "name": "Sketch"}],
                "featureStates": {"f1": {"featureStatus": "OK"}},
            }
        )
        result = await resolver.validate_feature_exists(
            "d", "w", "e", "f1", expected_type="newSketch"
        )
        assert result["featureId"] == "f1"

    @pytest.mark.asyncio
    async def test_type_mismatch(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(
            return_value={
                "features": [{"featureId": "f1", "featureType": "extrude", "name": "Extrude"}],
                "featureStates": {"f1": {"featureStatus": "OK"}},
            }
        )
        with pytest.raises(ValueError, match="has type 'extrude', expected 'newSketch'"):
            await resolver.validate_feature_exists("d", "w", "e", "f1", expected_type="newSketch")

    @pytest.mark.asyncio
    async def test_error_state(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(
            return_value={
                "features": [{"featureId": "f1", "featureType": "newSketch", "name": "Sketch"}],
                "featureStates": {"f1": {"featureStatus": "ERROR"}},
            }
        )
        with pytest.raises(ValueError, match="ERROR state"):
            await resolver.validate_feature_exists("d", "w", "e", "f1")


class TestVerifyFeatureState:
    """Tests for batch feature state verification."""

    @pytest.mark.asyncio
    async def test_mixed_states(self, resolver):
        resolver.partstudio_manager.get_feature_tree = AsyncMock(
            return_value={
                "features": [],
                "featureStates": {
                    "ok1": {"featureStatus": "OK"},
                    "bad1": {"featureStatus": "ERROR"},
                },
            }
        )
        ok, failed = await resolver.verify_feature_state("d", "w", "e", ["ok1", "bad1", "missing"])
        assert ok == ["ok1"]
        assert failed == ["bad1", "missing"]
