"""Extrude feature builder for Onshape."""

from typing import Any, Dict, Optional, Tuple
from enum import Enum


class ExtrudeType(Enum):
    """Extrude operation type."""

    NEW = "NEW"
    ADD = "ADD"
    REMOVE = "REMOVE"
    INTERSECT = "INTERSECT"


class ExtrudeBuilder:
    """Builder for creating Onshape extrude features."""

    def __init__(
        self,
        name: str = "Extrude",
        sketch_feature_id: Optional[str] = None,
        depth: float = 1.0,
        operation_type: ExtrudeType = ExtrudeType.NEW,
        opposite_direction: bool = False,
        region_index: Optional[int] = None,
        region_point: Optional[Tuple[float, float]] = None,
    ):
        """Initialize extrude builder.

        Args:
            name: Name of the extrude feature
            sketch_feature_id: ID of the sketch to extrude
            depth: Extrude depth in inches
            operation_type: Type of extrude operation
            opposite_direction: Reverse extrude direction (flip normal)
            region_index: Optional sketch region index to extrude a specific region
            region_point: Optional (x, y) point in inches inside the region to extrude
        """
        self.name = name
        self.sketch_feature_id = sketch_feature_id
        self.depth = depth
        self.operation_type = operation_type
        self.depth_variable: Optional[str] = None
        self.opposite_direction = opposite_direction
        self.region_index = region_index
        self.region_point = region_point

    def set_depth(self, depth: float, variable_name: Optional[str] = None) -> "ExtrudeBuilder":
        """Set extrude depth.

        Args:
            depth: Depth in inches
            variable_name: Optional variable name to reference

        Returns:
            Self for chaining
        """
        self.depth = depth
        self.depth_variable = variable_name
        return self

    def set_sketch(self, sketch_feature_id: str) -> "ExtrudeBuilder":
        """Set the sketch to extrude.

        Args:
            sketch_feature_id: Feature ID of the sketch

        Returns:
            Self for chaining
        """
        self.sketch_feature_id = sketch_feature_id
        return self

    def set_region(
        self,
        region_index: Optional[int] = None,
        region_point: Optional[Tuple[float, float]] = None,
    ) -> "ExtrudeBuilder":
        """Set the sketch region to extrude.

        Args:
            region_index: 0-based region index within the sketch
            region_point: (x, y) point in inches inside the target region

        Returns:
            Self for chaining
        """
        self.region_index = region_index
        self.region_point = region_point
        return self

    def validate(self) -> None:
        """Validate builder inputs before building.

        Raises:
            ValueError: If required fields are missing or invalid.
        """
        if not self.name:
            raise ValueError("ExtrudeBuilder requires a non-empty name")

        if not self.sketch_feature_id:
            raise ValueError("ExtrudeBuilder requires a sketch_feature_id. Use set_sketch().")

        if self.depth is None or self.depth <= 0:
            raise ValueError(f"Extrude depth must be a positive number, got {self.depth}")

        if self.region_index is not None and self.region_index < 0:
            raise ValueError(f"region_index must be non-negative, got {self.region_index}")

        if self.region_point is not None and len(self.region_point) != 2:
            raise ValueError(f"region_point must be a 2D (x, y) tuple, got {self.region_point}")

    def _build_query_string(self) -> str:
        """Build the FeatureScript query string for the sketch region."""
        base = f'query = qSketchRegion(id + "{self.sketch_feature_id}", true'
        if self.region_point is not None:
            # Region selection by point; coordinates are in meters internally.
            x_in, y_in = self.region_point
            x_m = round(x_in * 0.0254, 6)
            y_m = round(y_in * 0.0254, 6)
            return f"{base}, vector({x_m}, {y_m}) * meter);"
        if self.region_index is not None:
            return f"{base}, {self.region_index});"
        return f"{base});"

    def build(self) -> Dict[str, Any]:
        """Build the extrude feature JSON.

        Returns:
            Feature definition for Onshape API

        Raises:
            ValueError: If required fields are missing
        """
        self.validate()

        depth_expression = f"#{self.depth_variable}" if self.depth_variable else f"{self.depth} in"

        return {
            "btType": "BTFeatureDefinitionCall-1406",
            "feature": {
                "btType": "BTMFeature-134",
                "featureType": "extrude",
                "name": self.name,
                "suppressed": False,
                "namespace": "",
                "parameters": [
                    {
                        "btType": "BTMParameterQueryList-148",
                        "queries": [
                            {
                                "btType": "BTMIndividualSketchRegionQuery-140",
                                "queryStatement": None,
                                "filterInnerLoops": True,
                                "queryString": self._build_query_string(),
                                "featureId": self.sketch_feature_id,
                                "deterministicIds": [],
                            }
                        ],
                        "parameterId": "entities",
                        "parameterName": "",
                        "libraryRelationType": "NONE",
                    },
                    {
                        "btType": "BTMParameterEnum-145",
                        "namespace": "",
                        "enumName": "NewBodyOperationType",
                        "value": self.operation_type.value,
                        "parameterId": "operationType",
                        "parameterName": "",
                        "libraryRelationType": "NONE",
                    },
                    {
                        "btType": "BTMParameterQuantity-147",
                        "isInteger": False,
                        "value": self.depth,
                        "units": "",
                        "expression": depth_expression,
                        "parameterId": "depth",
                        "parameterName": "",
                        "libraryRelationType": "NONE",
                    },
                    {
                        "btType": "BTMParameterBoolean-144",
                        "value": self.opposite_direction,
                        "parameterId": "oppositeDirection",
                        "parameterName": "",
                        "libraryRelationType": "NONE",
                    },
                ],
            },
        }
