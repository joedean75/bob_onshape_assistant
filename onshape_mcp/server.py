"""Main MCP server for Onshape integration.

Hosted SSE mode supports API-key authentication and usage metering.
Self-hosted stdio mode remains free and unauthenticated.
"""

import os
import sys
import asyncio
import contextvars
import json
from typing import Any
import httpx
from dotenv import load_dotenv
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
from loguru import logger

# Load environment variables from .env file before local imports read them.
# Look for .env in the package directory (where this server.py lives).
_package_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_package_dir, ".env"))

from .api.client import OnshapeClient, OnshapeCredentials
from .api.partstudio import PartStudioManager
from .api.variables import VariableManager
from .api.documents import DocumentManager
from .builders.sketch import SketchBuilder, SketchPlane
from .builders.extrude import ExtrudeBuilder, ExtrudeType
from .builders.thicken import ThickenBuilder, ThickenType
from .api.assemblies import AssemblyManager
from .api.featurescript import FeatureScriptManager
from .api.export import ExportManager
from .api.edges import EdgeQuery
from .api.drawings import DrawingManager
from .api.dfm import DFMManager
from .builders.mate import MateBuilder, MateConnectorBuilder, MateType, build_transform_matrix
from .builders.fillet import FilletBuilder
from .builders.chamfer import ChamferBuilder, ChamferType
from .builders.revolve import RevolveBuilder, RevolveType
from .builders.pattern import LinearPatternBuilder, CircularPatternBuilder
from .builders.boolean import BooleanBuilder, BooleanType
from .analysis.interference import check_assembly_interference, format_interference_result
from .analysis.positioning import get_assembly_positions, set_absolute_position, align_to_face
from .analysis.geometry_resolver import GeometryResolver
from .audit import AuditLogger
from .macros import MacroRecorder

# Auth / billing — only active in SSE mode
from . import auth as auth_module
from . import billing as billing_module
from . import workspaces as workspaces_module
from .dashboard import render_dashboard

# Context variable to pass the current API key through to tool handlers
_current_api_key: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "current_api_key", default=None
)

# Configure loguru to output to stderr
logger.remove()  # Remove default handler
if os.getenv("OSA_LOG_FORMAT", "text").lower() == "json":
    logger.add(
        sys.stderr,
        level=os.getenv("OSA_LOG_LEVEL", "INFO"),
        serialize=True,
    )
else:
    logger.add(
        sys.stderr,
        level=os.getenv("OSA_LOG_LEVEL", "INFO"),
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    )


# Initialize server
app = Server("onshape-mcp")
audit_logger = AuditLogger()
macro_recorder = MacroRecorder()

# Initialize Onshape client
_ak = os.getenv("ONSHAPE_ACCESS_KEY", "")
_sk = os.getenv("ONSHAPE_SECRET_KEY", "")

if not _ak or not _sk:
    logger.warning(
        "ONSHAPE_ACCESS_KEY and/or ONSHAPE_SECRET_KEY not set. "
        "Set them as environment variables before making API calls."
    )

credentials = OnshapeCredentials(access_key=_ak, secret_key=_sk)
client = OnshapeClient(credentials)
partstudio_manager = PartStudioManager(client)
geometry_resolver = GeometryResolver(partstudio_manager)
variable_manager = VariableManager(client)
document_manager = DocumentManager(client)
assembly_manager = AssemblyManager(client)
featurescript_manager = FeatureScriptManager(client)
export_manager = ExportManager(client)
edge_query = EdgeQuery(client)
drawing_manager = DrawingManager(client)
dfm_manager = DFMManager(client)


@app.list_tools()
async def list_tools() -> list[Tool]:
    """List available MCP tools."""
    return [
        Tool(
            name="create_sketch_rectangle",
            description="Create a rectangular sketch in a Part Studio with optional variable references",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Sketch name", "default": "Sketch"},
                    "plane": {
                        "type": "string",
                        "enum": ["Front", "Top", "Right"],
                        "description": "Sketch plane (default). Ignored if faceId or faceDescription is provided.",
                        "default": "Front",
                    },
                    "faceId": {
                        "type": "string",
                        "description": "Optional deterministic face ID to sketch on. Mutually exclusive with plane and faceDescription.",
                    },
                    "faceDescription": {
                        "type": "string",
                        "description": "Optional face description such as 'top', 'front', 'largest', 'normal +Z'. Resolved via bodydetails. Mutually exclusive with faceId.",
                    },
                    "corner1": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 2,
                        "maxItems": 2,
                        "description": "First corner [x, y] in inches",
                    },
                    "corner2": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 2,
                        "maxItems": 2,
                        "description": "Second corner [x, y] in inches",
                    },
                    "variableWidth": {
                        "type": "string",
                        "description": "Optional variable name for width",
                    },
                    "variableHeight": {
                        "type": "string",
                        "description": "Optional variable name for height",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "corner1", "corner2"],
            },
        ),
        Tool(
            name="create_extrude",
            description="Create an extrude feature from a sketch",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Extrude name", "default": "Extrude"},
                    "sketchFeatureId": {"type": "string", "description": "ID of sketch to extrude"},
                    "depth": {"type": "number", "description": "Extrude depth in inches"},
                    "variableDepth": {
                        "type": "string",
                        "description": "Optional variable name for depth",
                    },
                    "operationType": {
                        "type": "string",
                        "enum": ["NEW", "ADD", "REMOVE", "INTERSECT"],
                        "description": "Extrude operation type",
                        "default": "NEW",
                    },
                    "oppositeDirection": {
                        "type": "boolean",
                        "description": "Reverse extrude direction (flip normal). Useful for etching opposite faces from the same sketch plane.",
                        "default": False,
                    },
                    "regionIndex": {
                        "type": "integer",
                        "description": "Optional 0-based sketch region index to extrude a specific closed region.",
                    },
                    "regionPoint": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 2,
                        "maxItems": 2,
                        "description": "Optional [x, y] point in inches inside the sketch region to extrude.",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "sketchFeatureId", "depth"],
            },
        ),
        Tool(
            name="add_feature_from_prompt",
            description="Add a feature based on a natural language description. Recognizes common patterns: hole ('Add a 5mm hole through the top'), fillet ('Fillet all edges with 2mm'), chamfer ('Chamfer all edges with 1mm'), extrude ('Extrude the last sketch by 10mm'). Extracts dimensions automatically and executes the full workflow internally.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "description": {
                        "type": "string",
                        "description": "Natural language description (e.g., 'Add a 5mm hole on the top face', 'Fillet all edges with 2mm')",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "description"],
            },
        ),
        Tool(
            name="create_thicken",
            description="Create a thicken feature from a sketch",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Thicken name", "default": "Thicken"},
                    "sketchFeatureId": {"type": "string", "description": "ID of sketch to thicken"},
                    "thickness": {"type": "number", "description": "Thickness in inches"},
                    "variableThickness": {
                        "type": "string",
                        "description": "Optional variable name for thickness",
                    },
                    "operationType": {
                        "type": "string",
                        "enum": ["NEW", "ADD", "REMOVE", "INTERSECT"],
                        "description": "Thicken operation type",
                        "default": "NEW",
                    },
                    "midplane": {
                        "type": "boolean",
                        "description": "Thicken symmetrically from sketch plane",
                        "default": False,
                    },
                    "oppositeDirection": {
                        "type": "boolean",
                        "description": "Thicken in opposite direction",
                        "default": False,
                    },
                },
                "required": [
                    "documentId",
                    "workspaceId",
                    "elementId",
                    "sketchFeatureId",
                    "thickness",
                ],
            },
        ),
        Tool(
            name="get_variables",
            description="Get all variables from a Part Studio variable table",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="set_variable",
            description="Set or update a variable in a Part Studio variable table",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Variable name"},
                    "expression": {
                        "type": "string",
                        "description": "Variable expression (e.g., '0.75 in')",
                    },
                    "description": {
                        "type": "string",
                        "description": "Optional variable description",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "name", "expression"],
            },
        ),
        Tool(
            name="get_features",
            description="Get all features from a Part Studio",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_feature_tree",
            description="Get a structured feature tree from a Part Studio with names, types, IDs, suppression state, and status. Useful for understanding and reasoning about the model's feature history.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_feature_details",
            description="Get detailed information about a single feature including all parameters and dependencies.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "featureId": {"type": "string", "description": "Feature ID to inspect"},
                },
                "required": ["documentId", "workspaceId", "elementId", "featureId"],
            },
        ),
        Tool(
            name="get_part_metadata",
            description="Get mass properties (mass, volume, density, center of mass) for all parts in a Part Studio.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="analyze_feature_tree",
            description="Run a comprehensive health check on a Part Studio feature tree. Returns a health score (0-100), feature counts by type, detected issues (ERROR features, redundancies, hardcoded values), and actionable improvement suggestions.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_configurations",
            description="Get all configurations and configuration options for a Part Studio. Returns the current configuration state and a list of all configurable parameters (e.g., lists, booleans, lengths, angles).",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="set_configuration",
            description="Set the active configuration for a Part Studio by providing a configuration string. Use get_configurations first to discover valid configuration strings.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "configuration": {
                        "type": "string",
                        "description": "Configuration string (e.g., 'List_xSRb1ZP4Dcr7fZ=Default')",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "configuration"],
            },
        ),
        Tool(
            name="rename_feature",
            description="Rename a feature in a Part Studio to a more descriptive name. Useful for cleaning up feature trees.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "featureId": {"type": "string", "description": "Feature ID to rename"},
                    "newName": {
                        "type": "string",
                        "description": "New descriptive name for the feature",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "featureId", "newName"],
            },
        ),
        Tool(
            name="suppress_feature",
            description="Suppress a feature in a Part Studio (hide it from the model without deleting it).",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "featureId": {"type": "string", "description": "Feature ID to suppress"},
                },
                "required": ["documentId", "workspaceId", "elementId", "featureId"],
            },
        ),
        Tool(
            name="unsuppress_feature",
            description="Unsuppress a previously suppressed feature in a Part Studio.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "featureId": {"type": "string", "description": "Feature ID to unsuppress"},
                },
                "required": ["documentId", "workspaceId", "elementId", "featureId"],
            },
        ),
        Tool(
            name="reorder_features",
            description="Reorder features in a Part Studio by providing feature IDs in the desired order. Any features not listed will remain at the end in their current relative order.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "orderedFeatureIds": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of feature IDs in the desired order",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "orderedFeatureIds"],
            },
        ),
        Tool(
            name="update_feature_parameters",
            description="Update specific parameters of a feature by parameter ID. Common parameter IDs include 'depth' for extrudes, 'radius' for fillets, etc. Use get_feature_details to discover parameter IDs.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "featureId": {"type": "string", "description": "Feature ID to update"},
                    "parameterUpdates": {
                        "type": "object",
                        "description": "Dict mapping parameter IDs to new values (e.g., {'depth': 0.5, 'radius': 0.1})",
                    },
                },
                "required": [
                    "documentId",
                    "workspaceId",
                    "elementId",
                    "featureId",
                    "parameterUpdates",
                ],
            },
        ),
        Tool(
            name="execute_featurescript",
            description="Execute custom FeatureScript in a Part Studio by creating a Feature Studio and injecting the feature. The code must export a feature using: export const myFeature = defineFeature(...). This is useful for complex operations not available through standard tools.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "featurescriptCode": {
                        "type": "string",
                        "description": "Complete FeatureScript code to execute. Must export a feature using defineFeature.",
                    },
                    "featureName": {
                        "type": "string",
                        "description": "Name for the custom feature",
                        "default": "Custom Feature",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "featurescriptCode"],
            },
        ),
        Tool(
            name="cleanup_feature_tree",
            description="Automatically clean up a Part Studio feature tree: rename generic features (Sketch 1, Extrude 1, etc.) to descriptive names, and suppress features in ERROR state. Returns a summary of all changes made.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="find_redundant_features",
            description="Analyze a Part Studio feature tree to identify redundant or mergeable features. Finds adjacent features of the same type with identical parameters (e.g., two fillets with the same radius, two chamfers with the same width). Returns a safety assessment indicating whether downstream features reference them, making merge safe or unsafe. Use this before merge_redundant_features to preview candidates.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="merge_redundant_features",
            description="Find and optionally merge redundant features in a Part Studio. In dry-run mode (default), analyzes and reports candidates without making changes. When dry_run=false, safely merges adjacent fillets and chamfers with identical parameters that have no downstream references. Always use find_redundant_features first to preview candidates.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "dryRun": {
                        "type": "boolean",
                        "description": "If true, only analyze and report without making changes",
                        "default": True,
                    },
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="optimize_feature_tree",
            description="Run a comprehensive one-pass optimization on a Part Studio feature tree. Automatically applies safe fixes (renames generic features, suppresses broken ones), then analyzes for redundant features and hardcoded values that could be extracted into variables. Returns a unified report with all changes made and actionable recommendations.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="extract_variable",
            description="Extract a hardcoded feature parameter into a named variable. Creates the variable and updates the feature to reference it. Use get_feature_details to discover parameter IDs.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "featureId": {
                        "type": "string",
                        "description": "Feature ID containing the parameter",
                    },
                    "parameterId": {
                        "type": "string",
                        "description": "Parameter ID to replace (e.g., 'depth', 'radius')",
                    },
                    "variableName": {
                        "type": "string",
                        "description": "Name for the new variable (e.g., 'wall_thickness')",
                    },
                    "variableExpression": {
                        "type": "string",
                        "description": "Expression for the variable (e.g., '0.5 in', '3 mm')",
                    },
                },
                "required": [
                    "documentId",
                    "workspaceId",
                    "elementId",
                    "featureId",
                    "parameterId",
                    "variableName",
                    "variableExpression",
                ],
            },
        ),
        Tool(
            name="delete_feature",
            description="Delete a feature from a Part Studio or Assembly",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {
                        "type": "string",
                        "description": "Part Studio or Assembly element ID",
                    },
                    "featureId": {"type": "string", "description": "Feature ID to delete"},
                    "elementType": {
                        "type": "string",
                        "enum": ["PARTSTUDIO", "ASSEMBLY"],
                        "description": "Type of element containing the feature",
                        "default": "PARTSTUDIO",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "featureId"],
            },
        ),
        Tool(
            name="list_documents",
            description="List documents in your Onshape account with optional filtering and sorting",
            inputSchema={
                "type": "object",
                "properties": {
                    "filterType": {
                        "type": "string",
                        "enum": ["all", "owned", "created", "shared"],
                        "description": "Filter documents by type",
                        "default": "all",
                    },
                    "sortBy": {
                        "type": "string",
                        "enum": ["name", "modifiedAt", "createdAt"],
                        "description": "Sort field",
                        "default": "modifiedAt",
                    },
                    "sortOrder": {
                        "type": "string",
                        "enum": ["asc", "desc"],
                        "description": "Sort order",
                        "default": "desc",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of documents to return",
                        "default": 20,
                    },
                },
            },
        ),
        Tool(
            name="search_documents",
            description="Search for documents by name or description",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query string"},
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results",
                        "default": 20,
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="get_document",
            description="Get detailed information about a specific document",
            inputSchema={
                "type": "object",
                "properties": {"documentId": {"type": "string", "description": "Document ID"}},
                "required": ["documentId"],
            },
        ),
        Tool(
            name="get_document_summary",
            description="Get a comprehensive summary of a document including all workspaces and elements",
            inputSchema={
                "type": "object",
                "properties": {"documentId": {"type": "string", "description": "Document ID"}},
                "required": ["documentId"],
            },
        ),
        Tool(
            name="list_drawings",
            description="List all drawing elements in a workspace",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                },
                "required": ["documentId", "workspaceId"],
            },
        ),
        Tool(
            name="get_drawing_views",
            description="Get all views from a drawing including view names, types (front, top, section, detail, etc.), scales, and positions",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Drawing element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="drawing_health_check",
            description="Analyze a drawing for common issues: missing orthographic views, missing section views, scale inconsistency, too many views per sheet, and unnamed views. Returns a health score (0-100) and actionable recommendations.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Drawing element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="compare_drawings",
            description="Compare two drawings and identify added, removed, and modified views. Useful for reviewing design changes between revisions.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementIdA": {"type": "string", "description": "First drawing element ID"},
                    "elementIdB": {"type": "string", "description": "Second drawing element ID"},
                },
                "required": ["documentId", "workspaceId", "elementIdA", "elementIdB"],
            },
        ),
        Tool(
            name="extract_drawing_dimensions",
            description="Extract dimension information and geometry analysis from a drawing. Returns edge counts per view and suggested dimension counts. Note: Onshape REST API does not expose actual dimension objects; use the Onshape UI to verify existing dimensions.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Drawing element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="enhanced_bom",
            description="Generate an enhanced Bill of Materials with part numbers, suppliers, material, mass, and optional cost fields. Fetches custom properties from Part Studio metadata when available.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "includeCosts": {
                        "type": "boolean",
                        "description": "Include cost and lead time fields",
                        "default": False,
                    },
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="bom_export_csv",
            description="Export the assembly BOM as a CSV string suitable for Excel or ERP import. Includes item number, name, part number, quantity, material, mass, supplier, and costs.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_bom_with_materials",
            description="Generate a BOM enriched with aerospace material properties (density, yield strength, UTS, fatigue resistance) and cost estimates. Useful for early-stage design validation and budgeting.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "materialKey": {
                        "type": "string",
                        "description": "Material key from aerospace database (e.g., aluminum_7075, titanium_6al4v, cfrp, pla, petg)",
                        "default": "aluminum_7075",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="update_sketch",
            description="Update an existing sketch feature with new entities and/or constraints. Preserves the sketch plane and other parameters.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "featureId": {"type": "string", "description": "Sketch feature ID to update"},
                    "entities": {
                        "type": "array",
                        "description": "New sketch entities (replaces existing if provided)",
                    },
                    "constraints": {
                        "type": "array",
                        "description": "New sketch constraints (replaces existing if provided)",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "featureId"],
            },
        ),
        Tool(
            name="dfm_check",
            description="Run a Design for Manufacturing analysis on a Part Studio. Checks wall thickness, draft angles, undercuts, and hole accessibility. Returns a score (0-100) and actionable recommendations.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "minWallThicknessMm": {
                        "type": "number",
                        "description": "Minimum acceptable wall thickness in mm",
                        "default": 1.0,
                    },
                    "minDraftDegrees": {
                        "type": "number",
                        "description": "Minimum acceptable draft angle in degrees",
                        "default": 1.0,
                    },
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="analyze_overhangs",
            description="Analyze a Part Studio for overhang angles that require support in additive manufacturing (3D printing). Identifies faces with normals pointing downward at steep angles. Aerospace DfAM recommends staying within 45° where possible.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "maxOverhangDegrees": {
                        "type": "number",
                        "description": "Maximum overhang angle without supports (degrees)",
                        "default": 45.0,
                    },
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="list_versions",
            description="List all versions of a document with their names, IDs, creation dates, and creators. Versions are immutable snapshots of a workspace at a point in time.",
            inputSchema={
                "type": "object",
                "properties": {"documentId": {"type": "string", "description": "Document ID"}},
                "required": ["documentId"],
            },
        ),
        Tool(
            name="create_version",
            description="Create a new version from a workspace. Versions are immutable snapshots that preserve the state of a design at a specific point in time.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {
                        "type": "string",
                        "description": "Workspace ID to create version from",
                    },
                    "name": {"type": "string", "description": "Name for the new version"},
                    "description": {
                        "type": "string",
                        "description": "Optional description for the version",
                    },
                },
                "required": ["documentId", "workspaceId", "name"],
            },
        ),
        Tool(
            name="find_part_studios",
            description=(
                "Find Part Studio elements in a specific workspace, optionally filtered by name"
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "namePattern": {
                        "type": "string",
                        "description": ("Optional name pattern to filter by (case-insensitive)"),
                    },
                },
                "required": ["documentId", "workspaceId"],
            },
        ),
        Tool(
            name="get_parts",
            description="Get all parts from a Part Studio element",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_elements",
            description=("Get all elements (Part Studios, Assemblies, etc.) in a workspace"),
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementType": {
                        "type": "string",
                        "description": (
                            "Optional filter by element type (e.g., 'PARTSTUDIO', 'ASSEMBLY')"
                        ),
                    },
                },
                "required": ["documentId", "workspaceId"],
            },
        ),
        Tool(
            name="get_assembly",
            description="Get assembly structure including instances and occurrences",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_bom",
            description="Generate a Bill of Materials (BOM) for an assembly. Returns a structured list of all unique parts with their quantities, mass properties, and materials. Automatically fetches mass/volume data for each unique Part Studio referenced.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_audit_log",
            description="Query the audit log of recent MCP tool calls. Returns a structured list of tool invocations with timestamps, arguments, and success/failure status. Useful for troubleshooting, compliance, and usage analytics.",
            inputSchema={
                "type": "object",
                "properties": {
                    "toolName": {"type": "string", "description": "Filter by tool name (optional)"},
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of entries to return",
                        "default": 50,
                    },
                    "since": {
                        "type": "string",
                        "description": "ISO timestamp to filter entries after (optional)",
                    },
                },
            },
        ),
        Tool(
            name="clear_audit_log",
            description="Clear all audit log entries. This action cannot be undone.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        Tool(
            name="start_recording",
            description="Start recording a macro. All subsequent MCP tool calls (except macro/audit tools) will be captured into a sequence that can be saved and replayed later.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Name for the macro being recorded"},
                    "description": {
                        "type": "string",
                        "description": "Optional description of what the macro does",
                        "default": "",
                    },
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="stop_recording",
            description="Stop recording the current macro and return a preview of the captured steps.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        Tool(
            name="save_macro",
            description="Save the most recently recorded macro (or a macro defined by steps) to disk for later replay.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Unique name for the macro"},
                    "description": {
                        "type": "string",
                        "description": "Optional description",
                        "default": "",
                    },
                    "steps": {
                        "type": "array",
                        "description": "Optional explicit steps. If omitted, uses the last recording.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "tool_name": {"type": "string"},
                                "arguments": {"type": "object"},
                            },
                        },
                    },
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="list_macros",
            description="List all saved macros with their names, descriptions, and step counts.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        Tool(
            name="run_macro",
            description="Replay a saved macro step by step. Returns a report showing which steps succeeded or failed. Macro/audit/recording tools are skipped during replay to prevent recursion.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Name of the macro to run"},
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="delete_macro",
            description="Delete a saved macro by name. This action cannot be undone.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Name of the macro to delete"},
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="create_document",
            description="Create a new Onshape document",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Name for the new document"},
                    "description": {
                        "type": "string",
                        "description": "Optional description for the document",
                    },
                    "isPublic": {
                        "type": "boolean",
                        "description": "Whether the document should be public",
                        "default": False,
                    },
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="create_part_studio",
            description="Create a new Part Studio in an existing document",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "name": {"type": "string", "description": "Name for the new Part Studio"},
                },
                "required": ["documentId", "workspaceId", "name"],
            },
        ),
        # === Assembly Tools ===
        Tool(
            name="create_assembly",
            description="Create a new Assembly in an existing document",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "name": {"type": "string", "description": "Name for the new Assembly"},
                },
                "required": ["documentId", "workspaceId", "name"],
            },
        ),
        Tool(
            name="add_assembly_instance",
            description="Add a part or sub-assembly instance to an assembly",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "partStudioElementId": {
                        "type": "string",
                        "description": "Element ID of the Part Studio or Assembly to instance",
                    },
                    "partId": {
                        "type": "string",
                        "description": "Optional specific part ID. If omitted, instances entire Part Studio.",
                    },
                    "isAssembly": {
                        "type": "boolean",
                        "description": "Whether to instance an assembly (vs a part studio)",
                        "default": False,
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "partStudioElementId"],
            },
        ),
        Tool(
            name="transform_instance",
            description="Apply a RELATIVE transform to an assembly instance (inches and degrees). Note: fails on fixed/grounded instances — use get_assembly_positions to check the 'fixed' flag first.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "instanceId": {"type": "string", "description": "Instance ID to transform"},
                    "translateX": {
                        "type": "number",
                        "description": "X translation in inches",
                        "default": 0,
                    },
                    "translateY": {
                        "type": "number",
                        "description": "Y translation in inches",
                        "default": 0,
                    },
                    "translateZ": {
                        "type": "number",
                        "description": "Z translation in inches",
                        "default": 0,
                    },
                    "rotateX": {
                        "type": "number",
                        "description": "X rotation in degrees",
                        "default": 0,
                    },
                    "rotateY": {
                        "type": "number",
                        "description": "Y rotation in degrees",
                        "default": 0,
                    },
                    "rotateZ": {
                        "type": "number",
                        "description": "Z rotation in degrees",
                        "default": 0,
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "instanceId"],
            },
        ),
        Tool(
            name="create_fastened_mate",
            description="Create a fastened (rigid) mate between two assembly instances. Requires face IDs from Part Studio body details to place mate connectors on specific faces. Optional offsets shift connectors from face centers (in the face's local XY plane + Z along normal).",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "name": {
                        "type": "string",
                        "description": "Mate name",
                        "default": "Fastened mate",
                    },
                    "firstInstanceId": {"type": "string", "description": "First instance ID"},
                    "secondInstanceId": {"type": "string", "description": "Second instance ID"},
                    "firstFaceId": {
                        "type": "string",
                        "description": "Face deterministic ID on the first instance (from body details)",
                    },
                    "secondFaceId": {
                        "type": "string",
                        "description": "Face deterministic ID on the second instance (from body details)",
                    },
                    "firstOffsetX": {
                        "type": "number",
                        "description": "First connector X offset from face center in inches",
                        "default": 0,
                    },
                    "firstOffsetY": {
                        "type": "number",
                        "description": "First connector Y offset from face center in inches",
                        "default": 0,
                    },
                    "firstOffsetZ": {
                        "type": "number",
                        "description": "First connector Z offset (along face normal) in inches",
                        "default": 0,
                    },
                    "secondOffsetX": {
                        "type": "number",
                        "description": "Second connector X offset from face center in inches",
                        "default": 0,
                    },
                    "secondOffsetY": {
                        "type": "number",
                        "description": "Second connector Y offset from face center in inches",
                        "default": 0,
                    },
                    "secondOffsetZ": {
                        "type": "number",
                        "description": "Second connector Z offset (along face normal) in inches",
                        "default": 0,
                    },
                },
                "required": [
                    "documentId",
                    "workspaceId",
                    "elementId",
                    "firstInstanceId",
                    "secondInstanceId",
                    "firstFaceId",
                    "secondFaceId",
                ],
            },
        ),
        Tool(
            name="create_revolute_mate",
            description="Create a revolute (rotation) mate between two assembly instances. The first instance rotates relative to the second around the mate connector Z-axis. Requires face IDs from Part Studio body details. Optional offsets shift connectors from face centers.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "name": {
                        "type": "string",
                        "description": "Mate name",
                        "default": "Revolute mate",
                    },
                    "firstInstanceId": {"type": "string", "description": "First instance ID"},
                    "secondInstanceId": {"type": "string", "description": "Second instance ID"},
                    "firstFaceId": {
                        "type": "string",
                        "description": "Face deterministic ID on the first instance",
                    },
                    "secondFaceId": {
                        "type": "string",
                        "description": "Face deterministic ID on the second instance",
                    },
                    "minLimit": {
                        "type": "number",
                        "description": "Optional minimum rotation limit in degrees",
                    },
                    "maxLimit": {
                        "type": "number",
                        "description": "Optional maximum rotation limit in degrees",
                    },
                    "firstOffsetX": {
                        "type": "number",
                        "description": "First connector X offset in inches",
                        "default": 0,
                    },
                    "firstOffsetY": {
                        "type": "number",
                        "description": "First connector Y offset in inches",
                        "default": 0,
                    },
                    "firstOffsetZ": {
                        "type": "number",
                        "description": "First connector Z offset in inches",
                        "default": 0,
                    },
                    "secondOffsetX": {
                        "type": "number",
                        "description": "Second connector X offset in inches",
                        "default": 0,
                    },
                    "secondOffsetY": {
                        "type": "number",
                        "description": "Second connector Y offset in inches",
                        "default": 0,
                    },
                    "secondOffsetZ": {
                        "type": "number",
                        "description": "Second connector Z offset in inches",
                        "default": 0,
                    },
                },
                "required": [
                    "documentId",
                    "workspaceId",
                    "elementId",
                    "firstInstanceId",
                    "secondInstanceId",
                    "firstFaceId",
                    "secondFaceId",
                ],
            },
        ),
        Tool(
            name="create_slider_mate",
            description="Create a slider (linear motion) mate between two assembly instances. The first instance slides relative to the second — positive travel moves the first instance along the face normal direction away from the second. Swap instance order to reverse slide direction. Requires face IDs from Part Studio body details. Optional offsets shift connectors from face centers.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "name": {
                        "type": "string",
                        "description": "Mate name",
                        "default": "Slider mate",
                    },
                    "firstInstanceId": {"type": "string", "description": "First instance ID"},
                    "secondInstanceId": {"type": "string", "description": "Second instance ID"},
                    "firstFaceId": {
                        "type": "string",
                        "description": "Face deterministic ID on the first instance",
                    },
                    "secondFaceId": {
                        "type": "string",
                        "description": "Face deterministic ID on the second instance",
                    },
                    "minLimit": {
                        "type": "number",
                        "description": "Optional minimum travel limit in inches",
                    },
                    "maxLimit": {
                        "type": "number",
                        "description": "Optional maximum travel limit in inches",
                    },
                    "firstOffsetX": {
                        "type": "number",
                        "description": "First connector X offset in inches",
                        "default": 0,
                    },
                    "firstOffsetY": {
                        "type": "number",
                        "description": "First connector Y offset in inches",
                        "default": 0,
                    },
                    "firstOffsetZ": {
                        "type": "number",
                        "description": "First connector Z offset in inches",
                        "default": 0,
                    },
                    "secondOffsetX": {
                        "type": "number",
                        "description": "Second connector X offset in inches",
                        "default": 0,
                    },
                    "secondOffsetY": {
                        "type": "number",
                        "description": "Second connector Y offset in inches",
                        "default": 0,
                    },
                    "secondOffsetZ": {
                        "type": "number",
                        "description": "Second connector Z offset in inches",
                        "default": 0,
                    },
                },
                "required": [
                    "documentId",
                    "workspaceId",
                    "elementId",
                    "firstInstanceId",
                    "secondInstanceId",
                    "firstFaceId",
                    "secondFaceId",
                ],
            },
        ),
        Tool(
            name="create_cylindrical_mate",
            description="Create a cylindrical (slide + rotate) mate between two assembly instances. The first instance slides and rotates relative to the second along the mate connector Z-axis. Requires face IDs from Part Studio body details. Optional offsets shift connectors from face centers.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "name": {
                        "type": "string",
                        "description": "Mate name",
                        "default": "Cylindrical mate",
                    },
                    "firstInstanceId": {"type": "string", "description": "First instance ID"},
                    "secondInstanceId": {"type": "string", "description": "Second instance ID"},
                    "firstFaceId": {
                        "type": "string",
                        "description": "Face deterministic ID on the first instance",
                    },
                    "secondFaceId": {
                        "type": "string",
                        "description": "Face deterministic ID on the second instance",
                    },
                    "minLimit": {
                        "type": "number",
                        "description": "Optional minimum axial travel limit in inches",
                    },
                    "maxLimit": {
                        "type": "number",
                        "description": "Optional maximum axial travel limit in inches",
                    },
                    "firstOffsetX": {
                        "type": "number",
                        "description": "First connector X offset in inches",
                        "default": 0,
                    },
                    "firstOffsetY": {
                        "type": "number",
                        "description": "First connector Y offset in inches",
                        "default": 0,
                    },
                    "firstOffsetZ": {
                        "type": "number",
                        "description": "First connector Z offset in inches",
                        "default": 0,
                    },
                    "secondOffsetX": {
                        "type": "number",
                        "description": "Second connector X offset in inches",
                        "default": 0,
                    },
                    "secondOffsetY": {
                        "type": "number",
                        "description": "Second connector Y offset in inches",
                        "default": 0,
                    },
                    "secondOffsetZ": {
                        "type": "number",
                        "description": "Second connector Z offset in inches",
                        "default": 0,
                    },
                },
                "required": [
                    "documentId",
                    "workspaceId",
                    "elementId",
                    "firstInstanceId",
                    "secondInstanceId",
                    "firstFaceId",
                    "secondFaceId",
                ],
            },
        ),
        Tool(
            name="create_mate_connector",
            description="Create an explicit mate connector on a face of an assembly instance. The connector is placed at the face center with its Z-axis along the face normal. Offsets are in the connector's LOCAL coordinate system (X/Y in-plane, Z along normal). Flipping the Z-axis also reverses the other axes via the right-hand rule, which affects how offset translations map to world space.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "instanceId": {
                        "type": "string",
                        "description": "Instance ID to attach the connector to",
                    },
                    "faceId": {
                        "type": "string",
                        "description": "Face deterministic ID (from Part Studio body details)",
                    },
                    "faceDescription": {
                        "type": "string",
                        "description": "Optional face description such as 'top', 'front', 'largest', 'normal +Z'. Requires partStudioElementId to resolve.",
                    },
                    "partStudioElementId": {
                        "type": "string",
                        "description": "Part Studio element ID containing the instance's geometry. Required when using faceDescription.",
                    },
                    "name": {
                        "type": "string",
                        "description": "Mate connector name",
                        "default": "Mate connector",
                    },
                    "flipPrimary": {
                        "type": "boolean",
                        "description": "Flip the primary (Z) axis direction",
                        "default": False,
                    },
                    "secondaryAxisType": {
                        "type": "string",
                        "enum": ["PLUS_X", "PLUS_Y", "MINUS_X", "MINUS_Y"],
                        "description": "Reorient secondary axis",
                        "default": "PLUS_X",
                    },
                    "offsetX": {
                        "type": "number",
                        "description": "X offset from face center in inches",
                        "default": 0,
                    },
                    "offsetY": {
                        "type": "number",
                        "description": "Y offset from face center in inches",
                        "default": 0,
                    },
                    "offsetZ": {
                        "type": "number",
                        "description": "Z offset (along face normal) from face center in inches",
                        "default": 0,
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "instanceId", "faceId"],
            },
        ),
        # === Sketch Tools ===
        Tool(
            name="create_sketch_circle",
            description="Create a circular sketch on a standard plane or on a face",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Sketch name", "default": "Sketch"},
                    "plane": {
                        "type": "string",
                        "enum": ["Front", "Top", "Right"],
                        "description": "Sketch plane (default). Ignored if faceId or faceDescription is provided.",
                        "default": "Front",
                    },
                    "faceId": {
                        "type": "string",
                        "description": "Optional deterministic face ID to sketch on. Mutually exclusive with plane and faceDescription.",
                    },
                    "faceDescription": {
                        "type": "string",
                        "description": "Optional face description such as 'top', 'front', 'largest', 'normal +Z'. Resolved via bodydetails. Mutually exclusive with faceId.",
                    },
                    "centerX": {
                        "type": "number",
                        "description": "Center X in inches",
                        "default": 0,
                    },
                    "centerY": {
                        "type": "number",
                        "description": "Center Y in inches",
                        "default": 0,
                    },
                    "radius": {"type": "number", "description": "Radius in inches"},
                },
                "required": ["documentId", "workspaceId", "elementId", "radius"],
            },
        ),
        Tool(
            name="create_sketch_line",
            description="Create a line sketch on a standard plane or on a face",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Sketch name", "default": "Sketch"},
                    "plane": {
                        "type": "string",
                        "enum": ["Front", "Top", "Right"],
                        "description": "Sketch plane (default). Ignored if faceId or faceDescription is provided.",
                        "default": "Front",
                    },
                    "faceId": {
                        "type": "string",
                        "description": "Optional deterministic face ID to sketch on. Mutually exclusive with plane and faceDescription.",
                    },
                    "faceDescription": {
                        "type": "string",
                        "description": "Optional face description such as 'top', 'front', 'largest', 'normal +Z'. Resolved via bodydetails. Mutually exclusive with faceId.",
                    },
                    "startPoint": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 2,
                        "maxItems": 2,
                        "description": "Start point [x, y] in inches",
                    },
                    "endPoint": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 2,
                        "maxItems": 2,
                        "description": "End point [x, y] in inches",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "startPoint", "endPoint"],
            },
        ),
        Tool(
            name="create_sketch_arc",
            description="Create an arc sketch on a standard plane or on a face",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Sketch name", "default": "Sketch"},
                    "plane": {
                        "type": "string",
                        "enum": ["Front", "Top", "Right"],
                        "description": "Sketch plane (default). Ignored if faceId or faceDescription is provided.",
                        "default": "Front",
                    },
                    "faceId": {
                        "type": "string",
                        "description": "Optional deterministic face ID to sketch on. Mutually exclusive with plane and faceDescription.",
                    },
                    "faceDescription": {
                        "type": "string",
                        "description": "Optional face description such as 'top', 'front', 'largest', 'normal +Z'. Resolved via bodydetails. Mutually exclusive with faceId.",
                    },
                    "centerX": {
                        "type": "number",
                        "description": "Center X in inches",
                        "default": 0,
                    },
                    "centerY": {
                        "type": "number",
                        "description": "Center Y in inches",
                        "default": 0,
                    },
                    "radius": {"type": "number", "description": "Radius in inches"},
                    "startAngle": {
                        "type": "number",
                        "description": "Start angle in degrees (0 = positive X)",
                        "default": 0,
                    },
                    "endAngle": {
                        "type": "number",
                        "description": "End angle in degrees",
                        "default": 180,
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "radius"],
            },
        ),
        # === Feature Tools ===
        Tool(
            name="create_fillet",
            description="Create a fillet (rounded edge) on one or more edges",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Fillet name", "default": "Fillet"},
                    "radius": {"type": "number", "description": "Fillet radius in inches"},
                    "edgeIds": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Deterministic IDs of edges to fillet",
                    },
                    "variableRadius": {
                        "type": "string",
                        "description": "Optional variable name for radius",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "radius", "edgeIds"],
            },
        ),
        Tool(
            name="create_chamfer",
            description="Create a chamfer (beveled edge) on one or more edges",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Chamfer name", "default": "Chamfer"},
                    "distance": {"type": "number", "description": "Chamfer distance in inches"},
                    "edgeIds": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Deterministic IDs of edges to chamfer",
                    },
                    "variableDistance": {
                        "type": "string",
                        "description": "Optional variable name for distance",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "distance", "edgeIds"],
            },
        ),
        Tool(
            name="create_revolve",
            description="Create a revolve feature by rotating a sketch around an axis",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Revolve name", "default": "Revolve"},
                    "sketchFeatureId": {"type": "string", "description": "ID of sketch to revolve"},
                    "axis": {
                        "type": "string",
                        "enum": ["X", "Y", "Z"],
                        "description": "Axis of revolution",
                        "default": "Y",
                    },
                    "angle": {
                        "type": "number",
                        "description": "Revolve angle in degrees",
                        "default": 360,
                    },
                    "operationType": {
                        "type": "string",
                        "enum": ["NEW", "ADD", "REMOVE", "INTERSECT"],
                        "description": "Revolve operation type",
                        "default": "NEW",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "sketchFeatureId"],
            },
        ),
        Tool(
            name="create_linear_pattern",
            description="Create a linear pattern of features",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {
                        "type": "string",
                        "description": "Pattern name",
                        "default": "Linear pattern",
                    },
                    "featureIds": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Feature IDs to pattern",
                    },
                    "distance": {
                        "type": "number",
                        "description": "Distance between instances in inches",
                    },
                    "count": {
                        "type": "integer",
                        "description": "Total number of instances",
                        "default": 2,
                    },
                    "direction": {
                        "type": "string",
                        "enum": ["X", "Y", "Z"],
                        "description": "Pattern direction axis",
                        "default": "X",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "featureIds", "distance"],
            },
        ),
        Tool(
            name="create_circular_pattern",
            description="Create a circular pattern of features around an axis",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {
                        "type": "string",
                        "description": "Pattern name",
                        "default": "Circular pattern",
                    },
                    "featureIds": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Feature IDs to pattern",
                    },
                    "count": {"type": "integer", "description": "Total number of instances"},
                    "angle": {
                        "type": "number",
                        "description": "Total angle spread in degrees",
                        "default": 360,
                    },
                    "axis": {
                        "type": "string",
                        "enum": ["X", "Y", "Z"],
                        "description": "Pattern axis",
                        "default": "Z",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "featureIds", "count"],
            },
        ),
        Tool(
            name="create_boolean",
            description="Perform a boolean operation (union, subtract, intersect) on bodies",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Boolean name", "default": "Boolean"},
                    "booleanType": {
                        "type": "string",
                        "enum": ["UNION", "SUBTRACT", "INTERSECT"],
                        "description": "Boolean operation type",
                    },
                    "toolBodyIds": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Deterministic IDs of tool bodies",
                    },
                    "targetBodyIds": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Deterministic IDs of target bodies (for SUBTRACT/INTERSECT)",
                    },
                },
                "required": [
                    "documentId",
                    "workspaceId",
                    "elementId",
                    "booleanType",
                    "toolBodyIds",
                ],
            },
        ),
        # === FeatureScript Tools ===
        Tool(
            name="eval_featurescript",
            description="Evaluate a FeatureScript expression in a Part Studio (read-only, for querying geometry)",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "script": {
                        "type": "string",
                        "description": "FeatureScript lambda expression to evaluate",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "script"],
            },
        ),
        Tool(
            name="get_bounding_box",
            description="Get the tight bounding box of all parts in a Part Studio",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_edges",
            description="Get all edges from a Part Studio with geometry information (line, circle, arc) and radius for circular edges.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="find_circular_edges",
            description="Find circular edges in a Part Studio, optionally filtered by radius. Perfect for finding edges to fillet on holes or curved features!",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "radius": {
                        "type": "number",
                        "description": "Optional radius to filter by (in inches)",
                    },
                    "tolerance": {
                        "type": "number",
                        "description": "Radius match tolerance in inches",
                        "default": 0.001,
                    },
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="find_edges_by_feature",
            description="Find edges created by a specific feature (like an extrude or hole). Returns deterministic edge IDs for use with fillet/chamfer tools.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "featureId": {"type": "string", "description": "Feature ID to query"},
                },
                "required": ["documentId", "workspaceId", "elementId", "featureId"],
            },
        ),
        # === Export Tools ===
        Tool(
            name="export_part_studio",
            description="Export a Part Studio to STL, STEP, or other format",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "format": {
                        "type": "string",
                        "enum": ["STL", "STEP", "PARASOLID", "GLTF", "OBJ"],
                        "description": "Export format",
                        "default": "STL",
                    },
                    "partId": {
                        "type": "string",
                        "description": "Optional specific part ID to export",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="export_assembly",
            description="Export an Assembly to STL, STEP, or other format",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "format": {
                        "type": "string",
                        "enum": ["STL", "STEP", "GLTF"],
                        "description": "Export format",
                        "default": "STL",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="import_file",
            description="Import an external CAD file (STEP, IGES, SolidWorks, CATIA, NX, etc.) into Onshape. Uploads the file and starts a translation job. Use get_translation_status with the returned translation ID to poll for completion.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "filePath": {
                        "type": "string",
                        "description": "Local file path to the CAD file",
                    },
                    "format": {
                        "type": "string",
                        "enum": [
                            "STEP",
                            "IGES",
                            "PARASOLID",
                            "SOLIDWORKS",
                            "INVENTOR",
                            "CATIA",
                            "CREO",
                            "NX",
                            "STL",
                            "OBJ",
                            "GLTF",
                        ],
                        "description": "Source file format",
                    },
                    "destinationElementId": {
                        "type": "string",
                        "description": "Optional element ID to import into. Creates new element if omitted.",
                    },
                },
                "required": ["documentId", "workspaceId", "filePath", "format"],
            },
        ),
        Tool(
            name="get_translation_status",
            description="Check the status of an import or export translation job. Returns the current state (ACTIVE, DONE, FAILED) and result URL if complete.",
            inputSchema={
                "type": "object",
                "properties": {
                    "translationId": {
                        "type": "string",
                        "description": "Translation ID from import_file or export_part_studio/export_assembly",
                    },
                },
                "required": ["translationId"],
            },
        ),
        Tool(
            name="check_assembly_interference",
            description="Check for overlapping/interfering parts in an assembly using bounding box detection. Returns which parts overlap and by how much.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="analyze_assembly",
            description="Analyze assembly constraint health: list all mates, identify unmated (floating) parts, summarize mate types, and detect under-constrained parts. Returns actionable warnings.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_assembly_positions",
            description="Get positions, sizes, and world-space bounds of all instances in an assembly (in inches)",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="set_instance_position",
            description="Set an instance to an ABSOLUTE position in inches (unlike transform_instance which is relative). Resets rotation to identity. Note: fails on fixed/grounded instances (API returns 400).",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "instanceId": {"type": "string", "description": "Instance ID to position"},
                    "x": {"type": "number", "description": "Absolute X position in inches"},
                    "y": {"type": "number", "description": "Absolute Y position in inches"},
                    "z": {"type": "number", "description": "Absolute Z position in inches"},
                },
                "required": ["documentId", "workspaceId", "elementId", "instanceId", "x", "y", "z"],
            },
        ),
        Tool(
            name="align_instance_to_face",
            description="Position source instance flush against a face of target instance. Faces: front (min Y), back (max Y), left (min X), right (max X), bottom (min Z), top (max Z). Only moves the perpendicular axis; other axes stay unchanged.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "sourceInstanceId": {"type": "string", "description": "Instance ID to move"},
                    "targetInstanceId": {
                        "type": "string",
                        "description": "Instance ID to align against",
                    },
                    "face": {
                        "type": "string",
                        "enum": ["front", "back", "left", "right", "top", "bottom"],
                        "description": "Face of target to align source against",
                    },
                },
                "required": [
                    "documentId",
                    "workspaceId",
                    "elementId",
                    "sourceInstanceId",
                    "targetInstanceId",
                    "face",
                ],
            },
        ),
        Tool(
            name="get_body_details",
            description="Get face-level geometry details for all parts in a Part Studio. Returns face deterministic IDs, surface types (PLANE, CYLINDER, etc.), and for planar faces: normal vectors and origin points. Use face IDs with mate connector tools.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_assembly_features",
            description="Get all features (mates, mate connectors, etc.) from an assembly with their current state (OK, ERROR, SUPPRESSED). Useful for inspecting existing mates and debugging assembly issues.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                },
                "required": ["documentId", "workspaceId", "elementId"],
            },
        ),
        Tool(
            name="get_face_coordinate_system",
            description=(
                "Query the true outward-facing coordinate system for a face on an assembly instance. "
                "Returns the guaranteed outward normal (Z-axis), tangent axes (X/Y), and origin. "
                "More reliable than body details normals. Use this to verify face orientations before creating mates."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Assembly element ID"},
                    "instanceId": {
                        "type": "string",
                        "description": "Instance ID containing the face",
                    },
                    "faceId": {
                        "type": "string",
                        "description": "Face deterministic ID (from body details)",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "instanceId", "faceId"],
            },
        ),
        Tool(
            name="make_folder",
            description="Create a new folder (project) in Onshape to organize documents",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Name for the new folder"},
                    "description": {
                        "type": "string",
                        "description": "Optional description for the folder",
                    },
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="clean_directory",
            description="Delete documents from an Onshape folder (project). Useful for cleaning up temporary documents created during tasks. Optionally deletes the folder itself after emptying it.",
            inputSchema={
                "type": "object",
                "properties": {
                    "projectId": {
                        "type": "string",
                        "description": "ID of the folder/project to clean",
                    },
                    "namePattern": {
                        "type": "string",
                        "description": "Optional: only delete documents whose name contains this pattern (case-insensitive)",
                    },
                    "deleteProject": {
                        "type": "boolean",
                        "description": "Whether to delete the folder itself after emptying it",
                        "default": False,
                    },
                    "dryRun": {
                        "type": "boolean",
                        "description": "If true, list what would be deleted without actually deleting",
                        "default": False,
                    },
                },
                "required": ["projectId"],
            },
        ),
        Tool(
            name="create_sketch_on_geometry",
            description="Create a sketch on a face from an existing feature (e.g., sketch on the side of an extrude). Enables carpentry-correct parametric design where sketches reference existing geometry.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Sketch name", "default": "Sketch"},
                    "sourceFeatureId": {
                        "type": "string",
                        "description": "Feature ID whose face will be used as the sketch plane (e.g., an extrude feature ID)",
                    },
                    "entities": {
                        "type": "array",
                        "description": "Sketch entities (lines, circles, arcs). If omitted, creates an empty sketch.",
                    },
                    "constraints": {
                        "type": "array",
                        "description": "Sketch constraints. If omitted, no constraints are added.",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "sourceFeatureId"],
            },
        ),
        Tool(
            name="group_features",
            description="Group a set of features into a named folder in the feature tree. Improves feature tree hygiene and organization.",
            inputSchema={
                "type": "object",
                "properties": {
                    "documentId": {"type": "string", "description": "Document ID"},
                    "workspaceId": {"type": "string", "description": "Workspace ID"},
                    "elementId": {"type": "string", "description": "Part Studio element ID"},
                    "name": {"type": "string", "description": "Name for the feature group/folder"},
                    "featureIds": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of feature IDs to group together",
                    },
                },
                "required": ["documentId", "workspaceId", "elementId", "name", "featureIds"],
            },
        ),
    ]


METERS_TO_INCHES = 1 / 0.0254


def _enrich_rectangular_body(
    planar_faces: list[dict],
) -> dict | None:
    """Compute enriched face data for rectangular solids (6 planar faces).

    Groups faces by normal axis, determines true outward normals,
    computes face dimensions, and adds directional labels.

    Returns None if the body doesn't appear to be a rectangular solid.
    """
    if len(planar_faces) != 6:
        return None

    # Group faces by dominant normal axis
    axis_groups: dict[str, list[dict]] = {"x": [], "y": [], "z": []}
    for face in planar_faces:
        abs_nx = abs(face["nx"])
        abs_ny = abs(face["ny"])
        abs_nz = abs(face["nz"])
        if abs_nx >= abs_ny and abs_nx >= abs_nz:
            axis_groups["x"].append(face)
        elif abs_ny >= abs_nx and abs_ny >= abs_nz:
            axis_groups["y"].append(face)
        else:
            axis_groups["z"].append(face)

    # Need exactly 2 faces per axis for a rectangular solid
    if not all(len(g) == 2 for g in axis_groups.values()):
        return None

    # Sort each axis pair by origin coordinate; determine outward normals
    faces_enriched: dict[str, dict] = {}
    bbox: dict[str, float] = {}

    axis_coord = {"x": "ox", "y": "oy", "z": "oz"}
    outward_labels = {
        "x": [("-X", "(-1, 0, 0)"), ("+X", "(+1, 0, 0)")],
        "y": [("-Y", "(0, -1, 0)"), ("+Y", "(0, +1, 0)")],
        "z": [("-Z", "(0, 0, -1)"), ("+Z", "(0, 0, +1)")],
    }

    for axis, group in axis_groups.items():
        coord_key = axis_coord[axis]
        sorted_faces = sorted(group, key=lambda f: f[coord_key])
        bbox[f"{axis}_min"] = sorted_faces[0][coord_key]
        bbox[f"{axis}_max"] = sorted_faces[1][coord_key]

        for i, face in enumerate(sorted_faces):
            label, outward = outward_labels[axis][i]
            faces_enriched[face["id"]] = {
                "label": label,
                "outward_normal": outward,
                "axis": axis,
                "is_max": i == 1,
            }

    # Compute body dimensions in inches
    lx = (bbox["x_max"] - bbox["x_min"]) * METERS_TO_INCHES
    ly = (bbox["y_max"] - bbox["y_min"]) * METERS_TO_INCHES
    lz = (bbox["z_max"] - bbox["z_min"]) * METERS_TO_INCHES

    # Compute face dimensions (the two dimensions perpendicular to face normal)
    face_dims = {"x": (ly, lz), "y": (lx, lz), "z": (lx, ly)}
    for face_id, data in faces_enriched.items():
        w, h = face_dims[data["axis"]]
        data["width"] = w
        data["height"] = h

    return {"dimensions": (lx, ly, lz), "faces": faces_enriched}


def _extract_offsets(arguments: dict, prefix: str) -> tuple[float, float, float] | None:
    """Extract XYZ offset tuple from tool arguments, returning None if all zero."""
    x = arguments.get(f"{prefix}OffsetX", 0)
    y = arguments.get(f"{prefix}OffsetY", 0)
    z = arguments.get(f"{prefix}OffsetZ", 0)
    if x == 0 and y == 0 and z == 0:
        return None
    return (x, y, z)


async def _create_mate(
    assembly_manager,
    document_id: str,
    workspace_id: str,
    element_id: str,
    first_instance_id: str,
    second_instance_id: str,
    first_face_id: str,
    second_face_id: str,
    mate_name: str,
    mate_type: MateType,
    min_limit: float | None = None,
    max_limit: float | None = None,
    first_offset: tuple[float, float, float] | None = None,
    second_offset: tuple[float, float, float] | None = None,
) -> str:
    """Create a mate between two instances using explicit mate connectors.

    Creates mate connectors on faces of each instance, then creates the mate
    between them. Uses BTMInferenceQueryWithOccurrence-1083 with CENTROID
    inference to place connectors at face centers.

    Args:
        first_offset: Optional (x, y, z) offset in inches from first face centroid
        second_offset: Optional (x, y, z) offset in inches from second face centroid

    Returns:
        Mate feature ID.

    Raises:
        ValueError: If inputs are invalid.
        RuntimeError: If mate connectors are created but the final mate cannot be
            created. The temporary mate connectors are cleaned up in this case.
    """
    if not first_instance_id or not second_instance_id:
        raise ValueError("Both firstInstanceId and secondInstanceId are required.")
    if first_instance_id == second_instance_id:
        raise ValueError("firstInstanceId and secondInstanceId must be different instances.")
    if not first_face_id or not second_face_id:
        raise ValueError("Both firstFaceId and secondFaceId are required.")

    # Pre-validate the mate so we don't create partial state if limits are bad.
    preview_mate = MateBuilder(name=mate_name, mate_type=mate_type)
    preview_mate.set_first_connector("preview")
    preview_mate.set_second_connector("preview")
    if min_limit is not None and max_limit is not None:
        preview_mate.set_limits(min_limit, max_limit)
    preview_mate.validate()

    created_mc_ids: list[str] = []

    try:
        # Create explicit mate connector on a face of the first instance
        mc1 = MateConnectorBuilder(
            name=f"{mate_name} - MC1",
            face_id=first_face_id,
            occurrence_path=[first_instance_id],
        )
        if first_offset:
            mc1.set_translation(*first_offset)
        result1 = await assembly_manager.add_feature(
            document_id=document_id,
            workspace_id=workspace_id,
            element_id=element_id,
            feature_data=mc1.build(),
        )
        mc1_id = result1.get("feature", {}).get("featureId", "unknown")
        if mc1_id and mc1_id != "unknown":
            created_mc_ids.append(mc1_id)

        # Create explicit mate connector on a face of the second instance
        mc2 = MateConnectorBuilder(
            name=f"{mate_name} - MC2",
            face_id=second_face_id,
            occurrence_path=[second_instance_id],
        )
        if second_offset:
            mc2.set_translation(*second_offset)
        result2 = await assembly_manager.add_feature(
            document_id=document_id,
            workspace_id=workspace_id,
            element_id=element_id,
            feature_data=mc2.build(),
        )
        mc2_id = result2.get("feature", {}).get("featureId", "unknown")
        if mc2_id and mc2_id != "unknown":
            created_mc_ids.append(mc2_id)

        # Create the mate referencing the explicit mate connectors
        mate = MateBuilder(name=mate_name, mate_type=mate_type)
        mate.set_first_connector(mc1_id)
        mate.set_second_connector(mc2_id)
        if min_limit is not None and max_limit is not None:
            mate.set_limits(min_limit, max_limit)
        result = await assembly_manager.add_feature(
            document_id=document_id,
            workspace_id=workspace_id,
            element_id=element_id,
            feature_data=mate.build(),
        )
        mate_id = result.get("feature", {}).get("featureId", "unknown")
        if not mate_id or mate_id == "unknown":
            raise RuntimeError(
                "Mate creation did not return a feature ID. The mate may have failed silently."
            )
        return mate_id
    except Exception:
        # Best-effort cleanup of any mate connectors we created before the failure.
        for mc_id in created_mc_ids:
            try:
                await assembly_manager.delete_feature(document_id, workspace_id, element_id, mc_id)
            except Exception as cleanup_err:
                logger.warning(
                    f"Failed to clean up mate connector {mc_id} after mate creation failure: {cleanup_err}"
                )
        raise


async def _handle_tool_call(name: str, arguments: Any) -> list[TextContent]:
    """Dispatch tool calls to the appropriate handler."""

    if name == "create_sketch_rectangle":
        try:
            doc_id = arguments["documentId"]
            ws_id = arguments["workspaceId"]
            elem_id = arguments["elementId"]
            sketch_name = arguments.get("name", "Sketch")

            # Resolve sketch plane: explicit face ID, face description, or standard plane.
            face_id = arguments.get("faceId")
            face_description = arguments.get("faceDescription")
            plane_name = arguments.get("plane", "Front")

            if face_id and face_description:
                raise ValueError("Provide either faceId or faceDescription, not both.")

            if face_id:
                resolved_face_id = await geometry_resolver.resolve_face_id(
                    doc_id, ws_id, elem_id, face_id
                )
                sketch = SketchBuilder(name=sketch_name, face_id=resolved_face_id)
                location_label = f"face {resolved_face_id}"
            elif face_description:
                resolved_face_id = await geometry_resolver.resolve_face_id(
                    doc_id, ws_id, elem_id, face_description
                )
                sketch = SketchBuilder(name=sketch_name, face_id=resolved_face_id)
                location_label = f"face '{face_description}' ({resolved_face_id})"
            else:
                plane = SketchPlane[plane_name.upper()]
                plane_id = await geometry_resolver.resolve_plane_id(
                    doc_id, ws_id, elem_id, plane_name
                )
                sketch = SketchBuilder(name=sketch_name, plane=plane, plane_id=plane_id)
                location_label = f"{plane_name} plane"

            sketch.add_rectangle(
                corner1=tuple(arguments["corner1"]),
                corner2=tuple(arguments["corner2"]),
                variable_width=arguments.get("variableWidth"),
                variable_height=arguments.get("variableHeight"),
            )

            feature_data = sketch.build()
            result = await partstudio_manager.add_feature(doc_id, ws_id, elem_id, feature_data)
            feature_id = result.get("feature", {}).get("featureId", "unknown")

            # Pre-flight: verify the sketch is OK before reporting success.
            ok_ids, failed_ids = await geometry_resolver.verify_feature_state(
                doc_id, ws_id, elem_id, [feature_id]
            )
            if failed_ids:
                raise ValueError(
                    f"Sketch feature {feature_id} did not reach OK state. "
                    f"Check geometry and parameters."
                )

            return [
                TextContent(
                    type="text",
                    text=f"Created sketch '{sketch_name}' with rectangle on {location_label}. Feature ID: {feature_id}",
                )
            ]

        except Exception as e:
            logger.exception("Error creating sketch rectangle")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating sketch: {str(e)}\n\nPlease check the document/workspace/element IDs and try again.",
                )
            ]

    elif name == "create_extrude":
        try:
            doc_id = arguments["documentId"]
            ws_id = arguments["workspaceId"]
            elem_id = arguments["elementId"]

            # Resolve sketch reference if it's a name or description instead of an ID.
            sketch_ref = arguments["sketchFeatureId"]
            sketch_feature_id = await geometry_resolver.resolve_sketch_feature_id(
                doc_id, ws_id, elem_id, sketch_ref
            )

            # Validate the source sketch exists and is healthy.
            await geometry_resolver.validate_feature_exists(
                doc_id, ws_id, elem_id, sketch_feature_id, expected_type="newSketch"
            )

            op_type = ExtrudeType[arguments.get("operationType", "NEW")]
            region_index = arguments.get("regionIndex")
            region_point = arguments.get("regionPoint")
            if region_point is not None:
                region_point = tuple(region_point)

            extrude = ExtrudeBuilder(
                name=arguments.get("name", "Extrude"),
                sketch_feature_id=sketch_feature_id,
                operation_type=op_type,
                opposite_direction=arguments.get("oppositeDirection", False),
                region_index=region_index,
                region_point=region_point,
            )

            extrude.set_depth(arguments["depth"], variable_name=arguments.get("variableDepth"))

            feature_data = extrude.build()
            result = await partstudio_manager.add_feature(doc_id, ws_id, elem_id, feature_data)
            feature_id = result.get("featureId", "unknown")

            # Pre-flight: verify the extrude and source sketch are OK.
            ok_ids, failed_ids = await geometry_resolver.verify_feature_state(
                doc_id, ws_id, elem_id, [sketch_feature_id, feature_id]
            )
            if failed_ids:
                raise ValueError(
                    f"Extrude or source sketch did not reach OK state. "
                    f"Failed feature IDs: {failed_ids}"
                )

            return [
                TextContent(
                    type="text",
                    text=f"Created extrude '{arguments.get('name', 'Extrude')}' from sketch {sketch_feature_id}. Feature ID: {feature_id}",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(
                f"API error creating extrude: {e.response.status_code} - {e.response.text[:500]}"
            )
            return [
                TextContent(
                    type="text",
                    text=f"Error creating extrude: API returned {e.response.status_code}. Check that the sketch feature ID is valid and parameters are correct.",
                )
            ]
        except KeyError:
            return [
                TextContent(
                    type="text",
                    text="Error creating extrude: Invalid operation type. Must be one of: NEW, ADD, REMOVE, INTERSECT.",
                )
            ]
        except ValueError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating extrude: {str(e)}",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating extrude")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating extrude: {str(e)}\n\nPlease check the parameters and try again.",
                )
            ]

    elif name == "add_feature_from_prompt":
        try:
            result = await partstudio_manager.add_feature_from_prompt(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["description"],
            )
            lines = [f"Created {result['feature_type']} feature"]
            if result["feature_type"] == "hole":
                lines.append(f"Diameter: {result['diameter']}")
                lines.append(f"Plane: {result['plane']}")
                lines.append(f"Depth type: {result['depth_type']}")
            elif result["feature_type"] == "fillet":
                lines.append(f"Radius: {result['radius']}")
                lines.append(f"Edges: {result['edges_count']}")
            elif result["feature_type"] == "chamfer":
                lines.append(f"Distance: {result['distance']}")
                lines.append(f"Edges: {result['edges_count']}")
            elif result["feature_type"] == "extrude":
                lines.append(f"Depth: {result['depth']}")
                lines.append(f"Sketch: {result['sketch_feature_id']}")
            lines.append(f"Feature ID: {result['feature_id']}")
            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text", text=f"Error adding feature: API returned {e.response.status_code}"
                )
            ]
        except ValueError as e:
            return [TextContent(type="text", text=f"Error: {str(e)}")]
        except Exception as e:
            return [TextContent(type="text", text=f"Error adding feature: {str(e)}")]

    elif name == "create_thicken":
        try:
            # Build thicken
            thicken_op_type = ThickenType[arguments.get("operationType", "NEW")]
            thicken = ThickenBuilder(
                name=arguments.get("name", "Thicken"),
                sketch_feature_id=arguments["sketchFeatureId"],
                operation_type=thicken_op_type,
            )

            thicken.set_thickness(
                arguments["thickness"], variable_name=arguments.get("variableThickness")
            )

            if arguments.get("midplane"):
                thicken.set_midplane(True)

            if arguments.get("oppositeDirection"):
                thicken.set_opposite_direction(True)

            # Add feature to Part Studio
            feature_data = thicken.build()
            result = await partstudio_manager.add_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                feature_data,
            )

            return [
                TextContent(
                    type="text",
                    text=f"Created thicken '{arguments.get('name', 'Thicken')}'. Feature ID: {result.get('featureId', 'unknown')}",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(
                f"API error creating thicken: {e.response.status_code} - {e.response.text[:500]}"
            )
            return [
                TextContent(
                    type="text",
                    text=f"Error creating thicken: API returned {e.response.status_code}. Check that the sketch feature ID is valid and parameters are correct.",
                )
            ]
        except KeyError:
            return [
                TextContent(
                    type="text",
                    text="Error creating thicken: Invalid operation type. Must be one of: NEW, ADD, REMOVE, INTERSECT.",
                )
            ]
        except ValueError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating thicken: {str(e)}",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating thicken")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating thicken: {str(e)}\n\nPlease check the parameters and try again.",
                )
            ]

    elif name == "get_variables":
        try:
            variables = await variable_manager.get_variables(
                arguments["documentId"], arguments["workspaceId"], arguments["elementId"]
            )

            var_list = "\n".join(
                [
                    f"- {var.name} = {var.expression}"
                    + (f" ({var.description})" if var.description else "")
                    for var in variables
                ]
            )

            return [
                TextContent(
                    type="text",
                    text=(
                        f"Variables in Part Studio:\n{var_list}"
                        if var_list
                        else "No variables found"
                    ),
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(
                f"API error getting variables: {e.response.status_code} - {e.response.text[:500]}"
            )
            return [
                TextContent(
                    type="text",
                    text=f"Error getting variables: API returned {e.response.status_code}. Check that the document/workspace/element IDs are valid.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error getting variables")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting variables: {str(e)}",
                )
            ]

    elif name == "set_variable":
        try:
            result = await variable_manager.set_variable(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["name"],
                arguments["expression"],
                arguments.get("description"),
            )

            return [
                TextContent(
                    type="text",
                    text=f"Set variable '{arguments['name']}' = {arguments['expression']}",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(
                f"API error setting variable: {e.response.status_code} - {e.response.text[:500]}"
            )
            return [
                TextContent(
                    type="text",
                    text=f"Error setting variable: API returned {e.response.status_code}. Check the variable expression format (e.g., '0.75 in').",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error setting variable")
            return [
                TextContent(
                    type="text",
                    text=f"Error setting variable: {str(e)}",
                )
            ]

    elif name == "get_features":
        try:
            features = await partstudio_manager.get_features(
                arguments["documentId"], arguments["workspaceId"], arguments["elementId"]
            )

            return [TextContent(type="text", text=f"Features data: {features}")]
        except httpx.HTTPStatusError as e:
            logger.error(
                f"API error getting features: {e.response.status_code} - {e.response.text[:500]}"
            )
            return [
                TextContent(
                    type="text",
                    text=f"Error getting features: API returned {e.response.status_code}. Check that the document/workspace/element IDs are valid.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error getting features")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting features: {str(e)}",
                )
            ]

    elif name == "delete_feature":
        try:
            element_type = arguments.get("elementType", "PARTSTUDIO")
            if element_type == "ASSEMBLY":
                result = await assembly_manager.delete_feature(
                    arguments["documentId"],
                    arguments["workspaceId"],
                    arguments["elementId"],
                    arguments["featureId"],
                )
            else:
                result = await partstudio_manager.delete_feature(
                    arguments["documentId"],
                    arguments["workspaceId"],
                    arguments["elementId"],
                    arguments["featureId"],
                )
            return [TextContent(type="text", text=f"Deleted feature {arguments['featureId']}")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error deleting feature: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error deleting feature: {str(e)}")]

    elif name == "get_feature_tree":
        try:
            result = await partstudio_manager.get_feature_tree(
                arguments["documentId"], arguments["workspaceId"], arguments["elementId"]
            )
            features = result.get("features", [])
            feature_states = result.get("featureStates", {})

            if not features:
                return [TextContent(type="text", text="No features found in Part Studio.")]

            tree_lines = []
            for i, feat in enumerate(features, 1):
                feat_id = feat.get("featureId", feat.get("id", "N/A"))
                feat_type = feat.get("typeName", feat.get("featureType", "unknown"))
                feat_name = feat.get("name", "Unnamed")
                suppressed = feat.get("suppressed", False)
                state_info = feature_states.get(feat_id, {})
                state = state_info.get("featureStatus", "UNKNOWN")

                line = f"{i}. **{feat_name}** (`{feat_id}`)"
                line += f"\n   Type: {feat_type} | State: {state}"
                if suppressed:
                    line += " | **SUPPRESSED**"
                tree_lines.append(line)

            return [
                TextContent(
                    type="text",
                    text=f"Feature Tree ({len(features)} features):\n\n" + "\n\n".join(tree_lines),
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting feature tree: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting feature tree: {str(e)}")]

    elif name == "get_feature_details":
        try:
            result = await partstudio_manager.get_feature_details(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["featureId"],
            )
            import json

            return [
                TextContent(
                    type="text",
                    text=f"Feature details:\n```json\n{json.dumps(result, indent=2)}\n```",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting feature details: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting feature details: {str(e)}")]

    elif name == "get_part_metadata":
        try:
            result = await partstudio_manager.get_part_metadata(
                arguments["documentId"], arguments["workspaceId"], arguments["elementId"]
            )
            bodies = result.get("bodies", [])
            if not bodies:
                return [TextContent(type="text", text="No parts found in Part Studio.")]

            lines = []
            for body in bodies:
                body_id = body.get("id", "N/A")
                name = body.get("name", "Unnamed")
                mass = body.get("mass", [{}])[0].get("value", "N/A") if body.get("mass") else "N/A"
                volume = (
                    body.get("volume", [{}])[0].get("value", "N/A") if body.get("volume") else "N/A"
                )
                density = (
                    body.get("density", [{}])[0].get("value", "N/A")
                    if body.get("density")
                    else "N/A"
                )
                material = body.get("material", {})
                material_name = material.get("name", "N/A") if material else "N/A"

                lines.append(f"**{name}** (ID: {body_id})")
                lines.append(f"  Mass: {mass} kg")
                lines.append(f"  Volume: {volume} m³")
                lines.append(f"  Density: {density} kg/m³")
                lines.append(f"  Material: {material_name}")

            return [TextContent(type="text", text="Part Metadata:\n\n" + "\n\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting part metadata: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting part metadata: {str(e)}")]

    elif name == "analyze_feature_tree":
        try:
            result = await partstudio_manager.analyze_feature_tree(
                arguments["documentId"], arguments["workspaceId"], arguments["elementId"]
            )
            score = result["score"]
            emoji = "🟢" if score >= 80 else "🟡" if score >= 50 else "🔴"

            lines = [f"{emoji} **Feature Tree Health Score: {score}/100**\n"]
            lines.append(f"**Features:** {result['feature_count']} total")
            if result["feature_types"]:
                type_summary = ", ".join(f"{k}: {v}" for k, v in result["feature_types"].items())
                lines.append(f"Types: {type_summary}")

            lines.append(
                f"\n**Parts:** {result['parts_count']} | **Variables:** {result['variables_count']}"
            )
            if result["total_mass"]:
                lines.append(f"Total mass: {result['total_mass']:.4f} kg")

            lines.append("\n**Issues:**")
            if result["error_features"]:
                lines.append(
                    f"  ❌ ERROR features ({len(result['error_features'])}): {', '.join(result['error_features'])}"
                )
            if result["suppressed_features"]:
                lines.append(
                    f"  🔇 Suppressed ({len(result['suppressed_features'])}): {', '.join(result['suppressed_features'])}"
                )
            if result["redundant_pairs"]:
                lines.append(f"  📦 Redundant pairs: {len(result['redundant_pairs'])}")
            if result["hardcoded_values"]:
                lines.append(f"  🔢 Hardcoded values: {len(result['hardcoded_values'])}")

            lines.append("\n**Warnings & Suggestions:**")
            for warning in result["warnings"]:
                lines.append(f"  • {warning}")

            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error analyzing feature tree: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error analyzing feature tree: {str(e)}")]

    elif name == "get_configurations":
        try:
            result = await partstudio_manager.get_configurations(
                arguments["documentId"], arguments["workspaceId"], arguments["elementId"]
            )
            lines = ["**Part Studio Configurations**\n"]

            current = result.get("configuration", "N/A")
            lines.append(f"Current configuration: `{current}`")

            config_list = result.get(
                "configurationParameters", result.get("configurationParameterList", [])
            )
            if config_list:
                lines.append(f"\n**Configurable Parameters ({len(config_list)}):**")
                for param in config_list:
                    param_id = param.get("parameterId", "N/A")
                    param_type = param.get("type", "unknown")
                    param_name = param.get("name", param_id)
                    lines.append(f"\n- **{param_name}** (`{param_id}`) — type: {param_type}")
                    options = param.get("options", [])
                    if options:
                        lines.append(f"  Options: {', '.join(str(o) for o in options)}")
                    default_val = param.get("defaultValue")
                    if default_val is not None:
                        lines.append(f"  Default: {default_val}")
            else:
                lines.append("\nNo configurable parameters found.")

            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting configurations: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting configurations: {str(e)}")]

    elif name == "set_configuration":
        try:
            result = await partstudio_manager.set_configuration(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["configuration"],
            )
            return [
                TextContent(type="text", text=f"Configuration set successfully. Response: {result}")
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error setting configuration: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error setting configuration: {str(e)}")]

    elif name == "rename_feature":
        try:
            await partstudio_manager.rename_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["featureId"],
                arguments["newName"],
            )
            return [TextContent(type="text", text=f"Renamed feature to '{arguments['newName']}'")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error renaming feature: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error renaming feature: {str(e)}")]

    elif name == "suppress_feature":
        try:
            await partstudio_manager.suppress_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["featureId"],
                suppressed=True,
            )
            return [TextContent(type="text", text=f"Suppressed feature {arguments['featureId']}")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error suppressing feature: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error suppressing feature: {str(e)}")]

    elif name == "unsuppress_feature":
        try:
            await partstudio_manager.suppress_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["featureId"],
                suppressed=False,
            )
            return [TextContent(type="text", text=f"Unsuppressed feature {arguments['featureId']}")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error unsuppressing feature: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error unsuppressing feature: {str(e)}")]

    elif name == "reorder_features":
        try:
            await partstudio_manager.reorder_features(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["orderedFeatureIds"],
            )
            return [TextContent(type="text", text="Features reordered successfully.")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error reordering features: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error reordering features: {str(e)}")]

    elif name == "update_feature_parameters":
        try:
            await partstudio_manager.update_feature_parameters(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["featureId"],
                arguments["parameterUpdates"],
            )
            return [
                TextContent(
                    type="text", text=f"Updated parameters for feature {arguments['featureId']}"
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error updating feature parameters: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error updating feature parameters: {str(e)}")]

    elif name == "execute_featurescript":
        try:
            result = await partstudio_manager.execute_featurescript(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["featurescriptCode"],
                arguments.get("featureName", "Custom Feature"),
            )
            feature_id = result.get("feature", {}).get(
                "featureId", result.get("featureId", "unknown")
            )
            return [
                TextContent(type="text", text=f"Executed FeatureScript. Feature ID: {feature_id}")
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error executing FeatureScript: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error executing FeatureScript: {str(e)}")]

    elif name == "cleanup_feature_tree":
        try:
            result = await partstudio_manager.cleanup_feature_tree(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )
            lines = ["Feature Tree Cleanup Results:"]
            if result["renamed"]:
                lines.append(f"\nRenamed {len(result['renamed'])} feature(s):")
                for r in result["renamed"]:
                    lines.append(f"  - {r['old']} → {r['new']} ({r['id']})")
            if result["suppressed"]:
                lines.append(f"\nSuppressed {len(result['suppressed'])} broken feature(s):")
                for s in result["suppressed"]:
                    lines.append(f"  - {s['name']} ({s['id']}): {s['reason']}")
            if not result["renamed"] and not result["suppressed"]:
                lines.append("No changes needed. Feature tree looks clean!")
            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error cleaning up feature tree: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error cleaning up feature tree: {str(e)}")]

    elif name == "find_redundant_features":
        try:
            result = await partstudio_manager.find_redundant_features(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )
            lines = [f"Redundant Feature Analysis: {result['total_candidates']} candidate(s) found"]
            lines.append(f"Safe to merge: {result['safe_to_merge']}")
            if result["candidates"]:
                lines.append("")
                for i, cand in enumerate(result["candidates"], 1):
                    a = cand["feature_a"]
                    b = cand["feature_b"]
                    sim = cand["similarity"]
                    safe = "✓ SAFE" if cand["safe_to_merge"] else "✗ UNSAFE (downstream refs)"
                    lines.append(f"{i}. {a['name']} ({a['id']}) + {b['name']} ({b['id']}) — {safe}")
                    if "radius_match" in sim:
                        lines.append(f"   Same radius: {sim['radius_a']} = {sim['radius_b']}")
                    if "width_match" in sim:
                        lines.append(
                            f"   Same width: {sim['width_a']} = {sim['width_b']}, type: {sim.get('chamfer_type_match', '')}"
                        )
                    if "depth_match" in sim:
                        lines.append(f"   Same depth: {sim['depth_a']} = {sim['depth_b']}")
                    if cand["downstream_references"]:
                        lines.append(
                            f"   Downstream refs: {len(cand['downstream_references'])} feature(s)"
                        )
            else:
                lines.append("No redundant features detected.")
            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error finding redundant features: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error finding redundant features: {str(e)}")]

    elif name == "merge_redundant_features":
        try:
            result = await partstudio_manager.merge_redundant_features(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                dry_run=arguments.get("dryRun", True),
            )
            lines = []
            if result["dry_run"]:
                lines.append("DRY RUN — No changes made")
                lines.append(
                    f"Found {result['analysis']['total_candidates']} candidate(s), {result['analysis']['safe_to_merge']} safe to merge"
                )
                if result["analysis"]["candidates"]:
                    lines.append("")
                    for cand in result["analysis"]["candidates"]:
                        a = cand["feature_a"]
                        b = cand["feature_b"]
                        status = "safe" if cand["safe_to_merge"] else "unsafe (downstream refs)"
                        lines.append(f"- {a['name']} + {b['name']}: {status}")
            else:
                lines.append("MERGE RESULTS")
                lines.append(f"Merged: {len(result['merged'])}")
                for m in result["merged"]:
                    lines.append(
                        f"  - Combined {m['feature_a']['name']} and {m['feature_b']['name']} into one {m['type']}"
                    )
                lines.append(f"Skipped: {len(result['skipped'])}")
                for s in result["skipped"]:
                    lines.append(f"  - {s['reason']}")
                if result["errors"]:
                    lines.append(f"Errors: {len(result['errors'])}")
                    for err_item in result["errors"]:
                        lines.append(f"  - {err_item['error']}")
            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error merging redundant features: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error merging redundant features: {str(e)}")]

    elif name == "optimize_feature_tree":
        try:
            result = await partstudio_manager.optimize_feature_tree(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )
            lines = ["Feature Tree Optimization Report"]
            lines.append("=" * 40)
            summary = result["summary"]
            lines.append("\nChanges Applied:")
            lines.append(f"  Renamed: {summary['features_renamed']}")
            lines.append(f"  Suppressed: {summary['features_suppressed']}")

            lines.append(
                f"\nRedundant Features: {summary['redundant_candidates']} candidate(s), {summary['safe_to_merge']} safe to merge"
            )
            if result["recommendations"]["redundant_features"]:
                for cand in result["recommendations"]["redundant_features"]:
                    a = cand["feature_a"]
                    b = cand["feature_b"]
                    status = "✓ safe" if cand["safe_to_merge"] else "✗ unsafe"
                    lines.append(f"  - {a['name']} + {b['name']}: {status}")

            lines.append(f"\nVariable Extraction Candidates: {summary['variable_candidates']}")
            if result["recommendations"]["extract_variables"]:
                for vc in result["recommendations"]["extract_variables"]:
                    lines.append(f"  - '{vc['expression']}' appears {vc['count']} times")
                    for occ in vc["occurrences"][:3]:
                        lines.append(f"      in {occ['feature_name']} ({occ['parameter_id']})")
                    if len(vc["occurrences"]) > 3:
                        lines.append(f"      ... and {len(vc['occurrences']) - 3} more")

            if (
                summary["features_renamed"] == 0
                and summary["features_suppressed"] == 0
                and summary["redundant_candidates"] == 0
                and summary["variable_candidates"] == 0
            ):
                lines.append("\nFeature tree is already well-optimized!")
            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error optimizing feature tree: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error optimizing feature tree: {str(e)}")]

    elif name == "extract_variable":
        try:
            result = await partstudio_manager.extract_variable(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["featureId"],
                arguments["parameterId"],
                arguments["variableName"],
                arguments["variableExpression"],
            )
            return [
                TextContent(
                    type="text",
                    text=f"Extracted variable '{result['variable']}' = {result['expression']}\n"
                    f"Updated feature {result['feature']} parameter '{result['parameter']}' to reference the variable.",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error extracting variable: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error extracting variable: {str(e)}")]

    elif name == "list_documents":
        try:
            # Map filter type to API value
            filter_map = {"all": None, "owned": "1", "created": "4", "shared": "5"}
            filter_type = filter_map.get(arguments.get("filterType", "all"))

            documents = await document_manager.list_documents(
                filter_type=filter_type,
                sort_by=arguments.get("sortBy", "modifiedAt"),
                sort_order=arguments.get("sortOrder", "desc"),
                limit=arguments.get("limit", 20),
            )

            if not documents:
                return [TextContent(type="text", text="No documents found")]

            doc_list = "\n\n".join(
                [
                    f"**{doc.name}**\n"
                    f"  ID: {doc.id}\n"
                    f"  Modified: {doc.modified_at}\n"
                    f"  Owner: {doc.owner_name or doc.owner_id}"
                    + (f"\n  Description: {doc.description}" if doc.description else "")
                    for doc in documents
                ]
            )

            return [
                TextContent(type="text", text=f"Found {len(documents)} document(s):\n\n{doc_list}")
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error listing documents: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error listing documents: API returned {e.response.status_code}. Please check your API credentials.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error listing documents")
            return [
                TextContent(
                    type="text",
                    text=f"Error listing documents: {str(e)}",
                )
            ]

    elif name == "search_documents":
        try:
            documents = await document_manager.search_documents(
                query=arguments["query"], limit=arguments.get("limit", 20)
            )

            if not documents:
                return [
                    TextContent(
                        type="text", text=f"No documents found matching '{arguments['query']}'"
                    )
                ]

            doc_list = "\n\n".join(
                [
                    f"**{doc.name}**\n  ID: {doc.id}\n  Modified: {doc.modified_at}"
                    for doc in documents
                ]
            )

            return [
                TextContent(
                    type="text",
                    text=f"Found {len(documents)} document(s) matching '{arguments['query']}':\n\n{doc_list}",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error searching documents: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error searching documents: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error searching documents")
            return [
                TextContent(
                    type="text",
                    text=f"Error searching documents: {str(e)}",
                )
            ]

    elif name == "get_document":
        try:
            doc = await document_manager.get_document(arguments["documentId"])

            return [
                TextContent(
                    type="text",
                    text=f"**{doc.name}**\n"
                    f"ID: {doc.id}\n"
                    f"Created: {doc.created_at}\n"
                    f"Modified: {doc.modified_at}\n"
                    f"Owner: {doc.owner_name or doc.owner_id}\n"
                    f"Public: {doc.public}"
                    + (f"\nDescription: {doc.description}" if doc.description else ""),
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error getting document: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting document: API returned {e.response.status_code}. Check that the document ID is valid.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error getting document")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting document: {str(e)}",
                )
            ]

    elif name == "get_document_summary":
        try:
            summary = await document_manager.get_document_summary(arguments["documentId"])

            doc = summary["document"]
            workspaces = summary["workspaces"]

            # Build summary text
            text_parts = [
                f"**{doc.name}**",
                f"ID: {doc.id}",
                f"Modified: {doc.modified_at}",
                "",
                f"Workspaces: {len(workspaces)}",
            ]

            for ws_detail in summary["workspace_details"]:
                ws = ws_detail["workspace"]
                elements = ws_detail["elements"]

                text_parts.append(f"\n**Workspace: {ws.name}**")
                text_parts.append(f"  ID: {ws.id}")
                text_parts.append(f"  Elements: {len(elements)}")

                if elements:
                    text_parts.append("  Element types:")
                    elem_types: dict[str, int] = {}
                    for elem in elements:
                        elem_types[elem.element_type] = elem_types.get(elem.element_type, 0) + 1

                    for elem_type, count in elem_types.items():
                        text_parts.append(f"    - {elem_type}: {count}")

            return [TextContent(type="text", text="\n".join(text_parts))]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error getting document summary: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting document summary: API returned {e.response.status_code}. Check that the document ID is valid.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error getting document summary")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting document summary: {str(e)}",
                )
            ]

    elif name == "list_drawings":
        try:
            drawings = await document_manager.list_drawings(
                arguments["documentId"], arguments["workspaceId"]
            )
            if not drawings:
                return [TextContent(type="text", text="No drawings found in this workspace.")]

            lines = [f"**Drawings ({len(drawings)})**\n"]
            for drawing in drawings:
                lines.append(f"- **{drawing.name}** (ID: `{drawing.id}`)")
                if drawing.thumbnail:
                    lines.append(f"  Thumbnail: {drawing.thumbnail}")

            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error listing drawings: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error listing drawings: {str(e)}")]

    elif name == "get_drawing_views":
        try:
            result = await document_manager.get_drawing_views(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )
            views = result.get("views", [])
            if not views:
                return [TextContent(type="text", text="No views found in this drawing.")]

            lines = [f"**Drawing Views ({len(views)})**\n"]
            for view in views:
                view_name = view.get("name", "Unnamed")
                view_type = view.get("viewType", view.get("type", "Unknown"))
                scale = view.get("scale", "N/A")
                lines.append(f"- **{view_name}** — Type: {view_type}, Scale: {scale}")

            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting drawing views: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting drawing views: {str(e)}")]

    elif name == "drawing_health_check":
        try:
            result = await drawing_manager.health_check(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )
            lines = [
                f"**Drawing Health Check: {result['health_score']}/100**",
                f"Views: {result['total_views']} | Sheets: {result['total_sheets']}",
                f"View types: {', '.join(result['view_types']) or 'None'}",
                "",
            ]
            if result["issues"]:
                lines.append("**Issues:**")
                for issue in result["issues"]:
                    lines.append(f"  ❌ {issue}")
                lines.append("")
            if result["warnings"]:
                lines.append("**Warnings:**")
                for warning in result["warnings"]:
                    lines.append(f"  ⚠️ {warning}")
                lines.append("")
            if result["info"]:
                lines.append("**Info:**")
                for info in result["info"]:
                    lines.append(f"  ℹ️ {info}")
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            logger.exception("Drawing health check failed")
            return [TextContent(type="text", text=f"Error: {str(e)}")]

    elif name == "compare_drawings":
        try:
            result = await drawing_manager.compare_drawings(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementIdA"],
                arguments["elementIdB"],
            )
            lines = [
                f"**Drawing Comparison: {result['drawing_a']} vs {result['drawing_b']}**",
                f"Views: {result['total_a']} → {result['total_b']}",
                "",
            ]
            if result["added_views"]:
                lines.append(f"**Added ({len(result['added_views'])}):**")
                for v in result["added_views"]:
                    lines.append(f"  + {v['name']} ({v['type']})")
                lines.append("")
            if result["removed_views"]:
                lines.append(f"**Removed ({len(result['removed_views'])}):**")
                for v in result["removed_views"]:
                    lines.append(f"  - {v['name']} ({v['type']})")
                lines.append("")
            if result["modified_views"]:
                lines.append(f"**Modified ({len(result['modified_views'])}):**")
                for v in result["modified_views"]:
                    lines.append(f"  ~ {v['name']}: {', '.join(v['changes'])}")
            if not any([result["added_views"], result["removed_views"], result["modified_views"]]):
                lines.append("No differences found.")
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            logger.exception("Drawing comparison failed")
            return [TextContent(type="text", text=f"Error: {str(e)}")]

    elif name == "extract_drawing_dimensions":
        try:
            result = await drawing_manager.extract_dimensions(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )
            lines = [
                f"**Drawing Dimension Analysis ({result['views_analyzed']} views)**",
                "",
            ]
            for dim in result["dimension_summary"]:
                lines.append(
                    f"**{dim['view_name']}** ({dim['view_type']}): "
                    f"{dim['linear_edges']} linear edges, "
                    f"{dim['circular_edges']} circular edges → "
                    f"~{dim['suggested_dimensions']} suggested dimensions"
                )
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            logger.exception("Dimension extraction failed")
            return [TextContent(type="text", text=f"Error: {str(e)}")]

    elif name == "enhanced_bom":
        try:
            result = await assembly_manager.enhanced_bom(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                include_costs=arguments.get("includeCosts", False),
            )
            lines = [
                f"**Enhanced BOM ({result['unique_parts']} unique parts, {result['total_instances']} total instances)**",
                "",
            ]
            for item in result["bom"]:
                line = f"• {item['name']} × {item['quantity']}"
                if item.get("part_number"):
                    line += f" | PN: {item['part_number']}"
                if item.get("material"):
                    line += f" | Material: {item['material']}"
                if item.get("mass_kg"):
                    line += f" | Mass: {item['mass_kg']:.3f} kg"
                if item.get("supplier"):
                    line += f" | Supplier: {item['supplier']}"
                if item.get("cost_per_unit"):
                    line += f" | ${item['cost_per_unit']}/unit"
                lines.append(line)
            if result.get("total_cost"):
                lines.append("")
                lines.append(f"**Total Cost: ${result['total_cost']} {result['currency']}**")
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            logger.exception("Enhanced BOM failed")
            return [TextContent(type="text", text=f"Error: {str(e)}")]

    elif name == "bom_export_csv":
        try:
            csv = await assembly_manager.bom_export_csv(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )
            return [TextContent(type="text", text=csv)]
        except Exception as e:
            logger.exception("BOM CSV export failed")
            return [TextContent(type="text", text=f"Error: {str(e)}")]

    elif name == "get_bom_with_materials":
        try:
            result = await assembly_manager.get_bom_with_materials(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                material_key=arguments.get("materialKey", "aluminum_7075"),
            )
            if "error" in result:
                return [TextContent(type="text", text=f"Error: {result['error']}")]

            lines = [
                f"**Material-Aware BOM ({result['unique_parts']} parts, {result['total_instances']} instances)**",
                f"Material: {result['material_used']} | Total mass: {result.get('total_mass_kg', 'N/A')} kg | Total cost: ${result.get('total_cost_usd', 'N/A')}",
                "",
            ]
            for i, item in enumerate(result.get("bom", []), 1):
                line = f"{i}. {item['name']} × {item['quantity']}"
                if item.get("mass_kg"):
                    line += f" | Mass: {item['mass_kg']:.4f} kg"
                if item.get("total_cost_usd"):
                    line += f" | Cost: ${item['total_cost_usd']}"
                if item.get("yield_strength_mpa"):
                    line += f" | YS: {item['yield_strength_mpa']} MPa"
                lines.append(line)
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            logger.exception("Material-aware BOM failed")
            return [TextContent(type="text", text=f"Error: {str(e)}")]

    elif name == "update_sketch":
        try:
            result = await partstudio_manager.update_sketch(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                feature_id=arguments["featureId"],
                entities=arguments.get("entities"),
                constraints=arguments.get("constraints"),
            )
            return [
                TextContent(
                    type="text",
                    text=f"Updated sketch {arguments['featureId']}.\n"
                    f"Feature ID: {result.get('feature', {}).get('featureId', 'unknown')}",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error updating sketch: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error updating sketch")
            return [TextContent(type="text", text=f"Error updating sketch: {str(e)}")]

    elif name == "dfm_check":
        try:
            result = await dfm_manager.full_dfm_report(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )
            lines = [
                f"**DFM Report: {result['rating'].upper()} ({result['overall_score']}/100)**",
                f"Errors: {result['summary']['errors']} | Warnings: {result['summary']['warnings']}",
                "",
            ]
            for check_name, check_data in result["checks"].items():
                status = "✅" if check_data.get("pass") else "❌"
                lines.append(f"{status} **{check_name.replace('_', ' ').title()}**")
                for issue in check_data.get("issues", []):
                    sev = "🔴" if issue.get("severity") == "error" else "🟡"
                    lines.append(f"   {sev} {issue['detail']}")
                    lines.append(f"      💡 {issue['suggestion']}")
                lines.append("")
            lines.append("**Recommendations:**")
            for rec in result["recommendations"]:
                lines.append(f"  • {rec}")
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            logger.exception("DFM check failed")
            return [TextContent(type="text", text=f"Error: {str(e)}")]

    elif name == "analyze_overhangs":
        try:
            result = await dfm_manager.check_overhangs(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                max_overhang_deg=arguments.get("maxOverhangDegrees", 45.0),
            )
            lines = [
                f"**Overhang Analysis ({result['faces_analyzed']} faces)**",
                f"Threshold: {result['max_overhang_degrees']}° | Faces needing support: {result['faces_needing_support']}",
                "",
            ]
            if result.get("pass"):
                lines.append("✅ All faces are within overhang limits. No supports required.")
            else:
                lines.append("⚠️ Overhang issues found:")
                for issue in result.get("issues", []):
                    lines.append(f"  • {issue['detail']}")
                    lines.append(f"    💡 {issue['suggestion']}")
            lines.append("")
            lines.append(result.get("note", ""))
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            logger.exception("Overhang analysis failed")
            return [TextContent(type="text", text=f"Error: {str(e)}")]

    elif name == "list_versions":
        try:
            versions = await document_manager.list_versions(arguments["documentId"])

            if not versions:
                return [TextContent(type="text", text="No versions found for this document.")]

            lines = [f"Document Versions ({len(versions)}):", ""]
            for i, v in enumerate(versions, 1):
                creator = v.get("creator", {}).get("name", "Unknown")
                lines.append(f"{i}. {v.get('name', 'Unnamed')} (ID: {v.get('id', 'N/A')})")
                lines.append(f"   Created: {v.get('createdAt', 'N/A')} by {creator}")
                if v.get("description"):
                    lines.append(f"   Description: {v['description']}")
            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error listing versions: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error listing versions: {str(e)}")]

    elif name == "create_version":
        try:
            result = await document_manager.create_version(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["name"],
                description=arguments.get("description"),
            )
            return [
                TextContent(
                    type="text",
                    text=f"Created version '{result.get('name', arguments['name'])}' (ID: {result.get('id', 'N/A')}) from workspace {arguments['workspaceId']}.",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating version: API returned {e.response.status_code}",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error creating version: {str(e)}")]

    elif name == "find_part_studios":
        try:
            part_studios = await document_manager.find_part_studios(
                arguments["documentId"],
                arguments["workspaceId"],
                name_pattern=arguments.get("namePattern"),
            )

            if not part_studios:
                pattern_msg = (
                    f" matching '{arguments['namePattern']}'"
                    if arguments.get("namePattern")
                    else ""
                )
                return [TextContent(type="text", text=f"No Part Studios found{pattern_msg}")]

            ps_list = "\n".join([f"- **{ps.name}** (ID: {ps.id})" for ps in part_studios])

            pattern_msg = (
                f" matching '{arguments['namePattern']}'" if arguments.get("namePattern") else ""
            )
            return [
                TextContent(
                    type="text",
                    text=f"Found {len(part_studios)} Part Studio(s){pattern_msg}:\n\n{ps_list}",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error finding part studios: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error finding part studios: API returned {e.response.status_code}. Check that the document/workspace IDs are valid.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error finding part studios")
            return [
                TextContent(
                    type="text",
                    text=f"Error finding part studios: {str(e)}",
                )
            ]

    elif name == "get_parts":
        try:
            parts = await partstudio_manager.get_parts(
                arguments["documentId"], arguments["workspaceId"], arguments["elementId"]
            )

            if not parts:
                return [TextContent(type="text", text="No parts found in Part Studio")]

            parts_list = []
            for i, part in enumerate(parts, 1):
                part_info = f"**Part {i}: {part.get('name', 'Unnamed')}**"
                if "partId" in part:
                    part_info += f"\n  Part ID: {part['partId']}"
                if "bodyType" in part:
                    part_info += f"\n  Body Type: {part['bodyType']}"
                if "state" in part:
                    part_info += f"\n  State: {part['state']}"
                parts_list.append(part_info)

            return [
                TextContent(
                    type="text", text=f"Found {len(parts)} part(s):\n\n" + "\n\n".join(parts_list)
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error getting parts: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting parts: API returned {e.response.status_code}. Check that the document/workspace/element IDs are valid.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error getting parts")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting parts: {str(e)}",
                )
            ]

    elif name == "get_elements":
        try:
            elements = await document_manager.get_elements(
                arguments["documentId"],
                arguments["workspaceId"],
                element_type=arguments.get("elementType"),
            )

            if not elements:
                type_msg = (
                    f" of type '{arguments['elementType']}'" if arguments.get("elementType") else ""
                )
                return [TextContent(type="text", text=f"No elements found{type_msg}")]

            elem_list = []
            for elem in elements:
                elem_info = f"**{elem.name}**"
                elem_info += f"\n  ID: {elem.id}"
                elem_info += f"\n  Type: {elem.element_type}"
                if elem.data_type:
                    elem_info += f"\n  Data Type: {elem.data_type}"
                elem_list.append(elem_info)

            type_msg = (
                f" of type '{arguments['elementType']}'" if arguments.get("elementType") else ""
            )
            return [
                TextContent(
                    type="text",
                    text=f"Found {len(elements)} element(s){type_msg}:\n\n"
                    + "\n\n".join(elem_list),
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error getting elements: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting elements: API returned {e.response.status_code}. Check that the document/workspace IDs are valid.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error getting elements")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting elements: {str(e)}",
                )
            ]

    elif name == "get_assembly":
        try:
            assembly_data = await assembly_manager.get_assembly_definition(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
            )

            root_assembly = assembly_data.get("rootAssembly", {})
            instances = root_assembly.get("instances", [])

            if not instances:
                return [TextContent(type="text", text="No instances found in assembly")]

            instance_list = []
            for i, instance in enumerate(instances, 1):
                inst_info = f"**Instance {i}: {instance.get('name', 'Unnamed')}**"
                inst_info += f"\n  ID: {instance.get('id', 'N/A')}"
                inst_info += f"\n  Type: {instance.get('type', 'N/A')}"
                if "partId" in instance:
                    inst_info += f"\n  Part ID: {instance['partId']}"
                if "elementId" in instance:
                    inst_info += f"\n  Element ID: {instance['elementId']}"
                if "suppressed" in instance:
                    inst_info += f"\n  Suppressed: {instance['suppressed']}"
                instance_list.append(inst_info)

            return [
                TextContent(
                    type="text",
                    text=(
                        f"Assembly Structure:\n\n"
                        f"Found {len(instances)} instance(s):\n\n" + "\n\n".join(instance_list)
                    ),
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error getting assembly: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting assembly: API returned {e.response.status_code}. Check that the document/workspace/element IDs are valid.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error getting assembly")
            return [
                TextContent(
                    type="text",
                    text=f"Error getting assembly: {str(e)}",
                )
            ]

    elif name == "get_bom":
        try:
            result = await assembly_manager.get_bom(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )

            lines = ["Bill of Materials (BOM)"]
            lines.append("=" * 40)
            lines.append(f"Total instances: {result['total_instances']}")
            lines.append(f"Unique parts: {result['unique_parts']}")
            lines.append("")

            for i, part in enumerate(result["bom"], 1):
                lines.append(f"{i}. {part['name']} × {part['quantity']}")
                if part.get("material"):
                    lines.append(f"   Material: {part['material']}")
                if part.get("mass") is not None:
                    lines.append(f"   Mass: {part['mass']:.4f} {part.get('mass_units', 'kg')}")
                if part.get("volume") is not None:
                    lines.append(
                        f"   Volume: {part['volume']:.6f} {part.get('volume_units', 'm^3')}"
                    )
                lines.append(f"   Part ID: {part['part_id'] or 'N/A'}")
                lines.append("")

            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text", text=f"Error generating BOM: API returned {e.response.status_code}"
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error generating BOM: {str(e)}")]

    elif name == "create_document":
        try:
            doc = await document_manager.create_document(
                name=arguments["name"],
                description=arguments.get("description"),
                is_public=arguments.get("isPublic", False),
            )

            return [
                TextContent(
                    type="text",
                    text=f"Created document '{doc.name}'\n"
                    f"Document ID: {doc.id}\n"
                    f"Use this ID with other commands to work with this document.",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error creating document: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating document: API returned {e.response.status_code}. Check your API credentials and permissions.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating document")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating document: {str(e)}",
                )
            ]

    elif name == "create_part_studio":
        try:
            result = await partstudio_manager.create_part_studio(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                name=arguments["name"],
            )

            element_id = result.get("id", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Created Part Studio '{arguments['name']}'\n"
                    f"Element ID: {element_id}\n"
                    f"Use this ID with sketch and feature commands.",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error creating Part Studio: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating Part Studio: API returned {e.response.status_code}. Check the document/workspace IDs.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating Part Studio")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating Part Studio: {str(e)}",
                )
            ]

    elif name == "create_assembly":
        try:
            result = await assembly_manager.create_assembly(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                name=arguments["name"],
            )
            element_id = result.get("id", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Created Assembly '{arguments['name']}'\nElement ID: {element_id}",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error creating assembly: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating assembly: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating assembly")
            return [TextContent(type="text", text=f"Error creating assembly: {str(e)}")]

    elif name == "add_assembly_instance":
        try:
            result = await assembly_manager.add_instance(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                part_studio_element_id=arguments["partStudioElementId"],
                part_id=arguments.get("partId"),
                is_assembly=arguments.get("isAssembly", False),
            )
            instance_id = result.get("id", "unknown")
            instance_name = result.get("name", "unnamed")
            return [
                TextContent(
                    type="text",
                    text=f"Added instance '{instance_name}' to assembly.\nInstance ID: {instance_id}",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error adding instance: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error adding instance: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error adding instance")
            return [TextContent(type="text", text=f"Error adding instance: {str(e)}")]

    elif name == "transform_instance":
        try:
            transform = build_transform_matrix(
                tx=arguments.get("translateX", 0),
                ty=arguments.get("translateY", 0),
                tz=arguments.get("translateZ", 0),
                rx=arguments.get("rotateX", 0),
                ry=arguments.get("rotateY", 0),
                rz=arguments.get("rotateZ", 0),
            )
            occurrences = [{"path": [arguments["instanceId"]], "transform": transform}]
            await assembly_manager.transform_occurrences(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                occurrences=occurrences,
            )
            return [
                TextContent(type="text", text=f"Transformed instance {arguments['instanceId']}.")
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error transforming instance: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error transforming instance: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error transforming instance")
            return [TextContent(type="text", text=f"Error transforming instance: {str(e)}")]

    elif name == "create_fastened_mate":
        try:
            mate_name = arguments.get("name", "Fastened mate")
            feature_id = await _create_mate(
                assembly_manager,
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["firstInstanceId"],
                arguments["secondInstanceId"],
                arguments["firstFaceId"],
                arguments["secondFaceId"],
                mate_name,
                MateType.FASTENED,
                first_offset=_extract_offsets(arguments, "first"),
                second_offset=_extract_offsets(arguments, "second"),
            )
            return [
                TextContent(
                    type="text",
                    text=f"Created fastened mate '{mate_name}'. Feature ID: {feature_id}",
                )
            ]
        except httpx.HTTPStatusError as e:
            error_body = ""
            try:
                error_body = e.response.text[:500]
            except Exception:
                pass
            logger.error(f"API error creating mate: {e.response.status_code} - {error_body}")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating mate: API returned {e.response.status_code}. Details: {error_body}",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating mate")
            return [TextContent(type="text", text=f"Error creating mate: {str(e)}")]

    elif name == "create_revolute_mate":
        try:
            mate_name = arguments.get("name", "Revolute mate")
            feature_id = await _create_mate(
                assembly_manager,
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["firstInstanceId"],
                arguments["secondInstanceId"],
                arguments["firstFaceId"],
                arguments["secondFaceId"],
                mate_name,
                MateType.REVOLUTE,
                min_limit=arguments.get("minLimit"),
                max_limit=arguments.get("maxLimit"),
                first_offset=_extract_offsets(arguments, "first"),
                second_offset=_extract_offsets(arguments, "second"),
            )
            return [
                TextContent(
                    type="text",
                    text=f"Created revolute mate '{mate_name}'. Feature ID: {feature_id}",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error creating mate: {e.response.status_code}")
            return [
                TextContent(
                    type="text", text=f"Error creating mate: API returned {e.response.status_code}."
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating mate")
            return [TextContent(type="text", text=f"Error creating mate: {str(e)}")]

    elif name == "create_slider_mate":
        try:
            mate_name = arguments.get("name", "Slider mate")
            feature_id = await _create_mate(
                assembly_manager,
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["firstInstanceId"],
                arguments["secondInstanceId"],
                arguments["firstFaceId"],
                arguments["secondFaceId"],
                mate_name,
                MateType.SLIDER,
                min_limit=arguments.get("minLimit"),
                max_limit=arguments.get("maxLimit"),
                first_offset=_extract_offsets(arguments, "first"),
                second_offset=_extract_offsets(arguments, "second"),
            )
            return [
                TextContent(
                    type="text", text=f"Created slider mate '{mate_name}'. Feature ID: {feature_id}"
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error creating mate: {e.response.status_code}")
            return [
                TextContent(
                    type="text", text=f"Error creating mate: API returned {e.response.status_code}."
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating mate")
            return [TextContent(type="text", text=f"Error creating mate: {str(e)}")]

    elif name == "create_cylindrical_mate":
        try:
            mate_name = arguments.get("name", "Cylindrical mate")
            feature_id = await _create_mate(
                assembly_manager,
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                arguments["firstInstanceId"],
                arguments["secondInstanceId"],
                arguments["firstFaceId"],
                arguments["secondFaceId"],
                mate_name,
                MateType.CYLINDRICAL,
                min_limit=arguments.get("minLimit"),
                max_limit=arguments.get("maxLimit"),
                first_offset=_extract_offsets(arguments, "first"),
                second_offset=_extract_offsets(arguments, "second"),
            )
            return [
                TextContent(
                    type="text",
                    text=f"Created cylindrical mate '{mate_name}'. Feature ID: {feature_id}",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error creating mate: {e.response.status_code}")
            return [
                TextContent(
                    type="text", text=f"Error creating mate: API returned {e.response.status_code}."
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating mate")
            return [TextContent(type="text", text=f"Error creating mate: {str(e)}")]

    elif name == "create_mate_connector":
        try:
            doc_id = arguments["documentId"]
            ws_id = arguments["workspaceId"]
            asm_id = arguments["elementId"]
            instance_id = arguments["instanceId"]
            face_id = arguments.get("faceId")
            face_description = arguments.get("faceDescription")
            ps_elem_id = arguments.get("partStudioElementId")

            if face_id and face_description:
                raise ValueError("Provide either faceId or faceDescription, not both.")

            if face_description:
                if not ps_elem_id:
                    raise ValueError(
                        "partStudioElementId is required when using faceDescription for a mate connector."
                    )
                resolved_face_id = await geometry_resolver.resolve_face_id(
                    doc_id, ws_id, ps_elem_id, face_description
                )
                face_id = resolved_face_id
            elif not face_id:
                raise ValueError("faceId is required for create_mate_connector.")

            mc = MateConnectorBuilder(
                name=arguments.get("name", "Mate connector"),
                face_id=face_id,
                occurrence_path=[instance_id],
            )
            if arguments.get("flipPrimary"):
                mc.set_flip_primary(True)
            secondary = arguments.get("secondaryAxisType")
            if secondary and secondary != "PLUS_X":
                mc.set_secondary_axis(secondary)
            ox = arguments.get("offsetX", 0)
            oy = arguments.get("offsetY", 0)
            oz = arguments.get("offsetZ", 0)
            if ox != 0 or oy != 0 or oz != 0:
                mc.set_translation(ox, oy, oz)
            result = await assembly_manager.add_feature(
                document_id=doc_id,
                workspace_id=ws_id,
                element_id=asm_id,
                feature_data=mc.build(),
            )
            feature_id = result.get("feature", {}).get("featureId", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Created mate connector '{arguments.get('name', 'Mate connector')}' on instance {instance_id}. Feature ID: {feature_id}",
                )
            ]
        except ValueError as e:
            return [TextContent(type="text", text=f"Invalid input: {str(e)}")]
        except httpx.HTTPStatusError as e:
            error_body = ""
            try:
                error_body = e.response.text[:500]
            except Exception:
                pass
            logger.error(
                f"API error creating mate connector: {e.response.status_code} - {error_body}"
            )
            return [
                TextContent(
                    type="text",
                    text=f"Error creating mate connector: API returned {e.response.status_code}. Details: {error_body}",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating mate connector")
            return [TextContent(type="text", text=f"Error creating mate connector: {str(e)}")]

    elif name == "create_sketch_circle":
        try:
            doc_id = arguments["documentId"]
            ws_id = arguments["workspaceId"]
            elem_id = arguments["elementId"]
            sketch_name = arguments.get("name", "Sketch")

            face_id = arguments.get("faceId")
            face_description = arguments.get("faceDescription")
            plane_name = arguments.get("plane", "Front")

            if face_id and face_description:
                raise ValueError("Provide either faceId or faceDescription, not both.")

            if face_id:
                resolved_face_id = await geometry_resolver.resolve_face_id(
                    doc_id, ws_id, elem_id, face_id
                )
                sketch = SketchBuilder(name=sketch_name, face_id=resolved_face_id)
                location_label = f"face {resolved_face_id}"
            elif face_description:
                resolved_face_id = await geometry_resolver.resolve_face_id(
                    doc_id, ws_id, elem_id, face_description
                )
                sketch = SketchBuilder(name=sketch_name, face_id=resolved_face_id)
                location_label = f"face '{face_description}' ({resolved_face_id})"
            else:
                plane = SketchPlane[plane_name.upper()]
                plane_id = await geometry_resolver.resolve_plane_id(
                    doc_id, ws_id, elem_id, plane_name
                )
                sketch = SketchBuilder(name=sketch_name, plane=plane, plane_id=plane_id)
                location_label = f"{plane_name} plane"

            sketch.add_circle(
                center=(arguments.get("centerX", 0), arguments.get("centerY", 0)),
                radius=arguments["radius"],
            )
            feature_data = sketch.build()
            result = await partstudio_manager.add_feature(doc_id, ws_id, elem_id, feature_data)
            feature_id = result.get("feature", {}).get("featureId", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Created sketch with circle on {location_label}. Feature ID: {feature_id}",
                )
            ]
        except Exception as e:
            logger.exception("Error creating sketch circle")
            return [TextContent(type="text", text=f"Error creating sketch circle: {str(e)}")]

    elif name == "create_sketch_line":
        try:
            doc_id = arguments["documentId"]
            ws_id = arguments["workspaceId"]
            elem_id = arguments["elementId"]
            sketch_name = arguments.get("name", "Sketch")

            face_id = arguments.get("faceId")
            face_description = arguments.get("faceDescription")
            plane_name = arguments.get("plane", "Front")

            if face_id and face_description:
                raise ValueError("Provide either faceId or faceDescription, not both.")

            if face_id:
                resolved_face_id = await geometry_resolver.resolve_face_id(
                    doc_id, ws_id, elem_id, face_id
                )
                sketch = SketchBuilder(name=sketch_name, face_id=resolved_face_id)
                location_label = f"face {resolved_face_id}"
            elif face_description:
                resolved_face_id = await geometry_resolver.resolve_face_id(
                    doc_id, ws_id, elem_id, face_description
                )
                sketch = SketchBuilder(name=sketch_name, face_id=resolved_face_id)
                location_label = f"face '{face_description}' ({resolved_face_id})"
            else:
                plane = SketchPlane[plane_name.upper()]
                plane_id = await geometry_resolver.resolve_plane_id(
                    doc_id, ws_id, elem_id, plane_name
                )
                sketch = SketchBuilder(name=sketch_name, plane=plane, plane_id=plane_id)
                location_label = f"{plane_name} plane"

            sketch.add_line(
                start=tuple(arguments["startPoint"]),
                end=tuple(arguments["endPoint"]),
            )
            feature_data = sketch.build()
            result = await partstudio_manager.add_feature(doc_id, ws_id, elem_id, feature_data)
            feature_id = result.get("feature", {}).get("featureId", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Created sketch with line on {location_label}. Feature ID: {feature_id}",
                )
            ]
        except Exception as e:
            logger.exception("Error creating sketch line")
            return [TextContent(type="text", text=f"Error creating sketch line: {str(e)}")]

    elif name == "create_sketch_arc":
        try:
            doc_id = arguments["documentId"]
            ws_id = arguments["workspaceId"]
            elem_id = arguments["elementId"]
            sketch_name = arguments.get("name", "Sketch")

            face_id = arguments.get("faceId")
            face_description = arguments.get("faceDescription")
            plane_name = arguments.get("plane", "Front")

            if face_id and face_description:
                raise ValueError("Provide either faceId or faceDescription, not both.")

            if face_id:
                resolved_face_id = await geometry_resolver.resolve_face_id(
                    doc_id, ws_id, elem_id, face_id
                )
                sketch = SketchBuilder(name=sketch_name, face_id=resolved_face_id)
                location_label = f"face {resolved_face_id}"
            elif face_description:
                resolved_face_id = await geometry_resolver.resolve_face_id(
                    doc_id, ws_id, elem_id, face_description
                )
                sketch = SketchBuilder(name=sketch_name, face_id=resolved_face_id)
                location_label = f"face '{face_description}' ({resolved_face_id})"
            else:
                plane = SketchPlane[plane_name.upper()]
                plane_id = await geometry_resolver.resolve_plane_id(
                    doc_id, ws_id, elem_id, plane_name
                )
                sketch = SketchBuilder(name=sketch_name, plane=plane, plane_id=plane_id)
                location_label = f"{plane_name} plane"

            sketch.add_arc(
                center=(arguments.get("centerX", 0), arguments.get("centerY", 0)),
                radius=arguments["radius"],
                start_angle=arguments.get("startAngle", 0),
                end_angle=arguments.get("endAngle", 180),
            )
            feature_data = sketch.build()
            result = await partstudio_manager.add_feature(doc_id, ws_id, elem_id, feature_data)
            feature_id = result.get("feature", {}).get("featureId", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Created sketch with arc on {location_label}. Feature ID: {feature_id}",
                )
            ]
        except Exception as e:
            logger.exception("Error creating sketch arc")
            return [TextContent(type="text", text=f"Error creating sketch arc: {str(e)}")]

    elif name == "create_fillet":
        try:
            fillet = FilletBuilder(name=arguments.get("name", "Fillet"), radius=arguments["radius"])
            for edge_id in arguments["edgeIds"]:
                fillet.add_edge(edge_id)
            if arguments.get("variableRadius"):
                fillet.set_radius(arguments["radius"], variable_name=arguments["variableRadius"])
            feature_data = fillet.build()
            result = await partstudio_manager.add_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                feature_data,
            )
            feature_id = result.get("feature", {}).get(
                "featureId", result.get("featureId", "unknown")
            )
            return [TextContent(type="text", text=f"Created fillet. Feature ID: {feature_id}")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating fillet: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error creating fillet: {str(e)}")]

    elif name == "create_chamfer":
        try:
            chamfer_type = ChamferType[arguments.get("chamferType", "EQUAL_OFFSETS")]
            chamfer = ChamferBuilder(
                name=arguments.get("name", "Chamfer"),
                distance=arguments["distance"],
                chamfer_type=chamfer_type,
            )
            for edge_id in arguments["edgeIds"]:
                chamfer.add_edge(edge_id)
            if arguments.get("variableDistance"):
                chamfer.set_distance(
                    arguments["distance"], variable_name=arguments["variableDistance"]
                )
            feature_data = chamfer.build()
            result = await partstudio_manager.add_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                feature_data,
            )
            feature_id = result.get("feature", {}).get(
                "featureId", result.get("featureId", "unknown")
            )
            return [TextContent(type="text", text=f"Created chamfer. Feature ID: {feature_id}")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating chamfer: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error creating chamfer: {str(e)}")]

    elif name == "create_revolve":
        try:
            revolve_op_type = RevolveType[arguments.get("operationType", "NEW")]
            revolve = RevolveBuilder(
                name=arguments.get("name", "Revolve"),
                sketch_feature_id=arguments["sketchFeatureId"],
                axis=arguments.get("axis", "Y"),
                angle=arguments.get("angle", 360.0),
                operation_type=revolve_op_type,
            )
            feature_data = revolve.build()
            result = await partstudio_manager.add_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                feature_data,
            )
            feature_id = result.get("feature", {}).get(
                "featureId", result.get("featureId", "unknown")
            )
            return [TextContent(type="text", text=f"Created revolve. Feature ID: {feature_id}")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating revolve: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error creating revolve: {str(e)}")]

    elif name == "create_linear_pattern":
        try:
            pattern = LinearPatternBuilder(
                name=arguments.get("name", "Linear pattern"),
                distance=arguments["distance"],
                count=arguments.get("count", 2),
            )
            for fid in arguments["featureIds"]:
                pattern.add_feature(fid)
            pattern.set_direction(arguments.get("direction", "X"))
            feature_data = pattern.build()
            result = await partstudio_manager.add_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                feature_data,
            )
            feature_id = result.get("feature", {}).get(
                "featureId", result.get("featureId", "unknown")
            )
            return [
                TextContent(type="text", text=f"Created linear pattern. Feature ID: {feature_id}")
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating pattern: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error creating pattern: {str(e)}")]

    elif name == "create_circular_pattern":
        try:
            circular_pattern = CircularPatternBuilder(
                name=arguments.get("name", "Circular pattern"),
                count=arguments["count"],
            )
            circular_pattern.set_angle(arguments.get("angle", 360.0))
            circular_pattern.set_axis(arguments.get("axis", "Z"))
            for fid in arguments["featureIds"]:
                circular_pattern.add_feature(fid)
            feature_data = circular_pattern.build()
            result = await partstudio_manager.add_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                feature_data,
            )
            feature_id = result.get("feature", {}).get(
                "featureId", result.get("featureId", "unknown")
            )
            return [
                TextContent(type="text", text=f"Created circular pattern. Feature ID: {feature_id}")
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating pattern: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error creating pattern: {str(e)}")]

    elif name == "create_boolean":
        try:
            bool_type = BooleanType[arguments["booleanType"]]
            boolean = BooleanBuilder(name=arguments.get("name", "Boolean"), boolean_type=bool_type)
            for body_id in arguments["toolBodyIds"]:
                boolean.add_tool_body(body_id)
            for body_id in arguments.get("targetBodyIds", []):
                boolean.add_target_body(body_id)
            feature_data = boolean.build()
            result = await partstudio_manager.add_feature(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
                feature_data,
            )
            feature_id = result.get("feature", {}).get(
                "featureId", result.get("featureId", "unknown")
            )
            return [
                TextContent(
                    type="text",
                    text=f"Created boolean {arguments['booleanType'].lower()}. Feature ID: {feature_id}",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating boolean: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error creating boolean: {str(e)}")]

    elif name == "eval_featurescript":
        try:
            result = await featurescript_manager.evaluate(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                script=arguments["script"],
            )
            import json

            return [
                TextContent(
                    type="text", text=f"FeatureScript result:\n{json.dumps(result, indent=2)}"
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error evaluating FeatureScript: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error evaluating FeatureScript: {str(e)}")]

    elif name == "get_bounding_box":
        try:
            result = await featurescript_manager.get_bounding_box(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
            )
            import json

            return [TextContent(type="text", text=f"Bounding box:\n{json.dumps(result, indent=2)}")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting bounding box: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting bounding box: {str(e)}")]

    elif name == "get_edges":
        try:
            result = await edge_query.get_edges(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
            )
            import json

            edges = result.get("result", {}).get("value", [])
            return [
                TextContent(
                    type="text",
                    text=f"Found {len(edges)} edges.\n\n{json.dumps(result, indent=2)[:2000]}",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting edges: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting edges: {str(e)}")]

    elif name == "find_circular_edges":
        try:
            edges = await edge_query.find_circular_edges(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                radius=arguments.get("radius"),
                tolerance=arguments.get("tolerance", 0.001),
            )
            if not edges:
                return [TextContent(type="text", text="No circular edges found matching criteria.")]
            return [
                TextContent(
                    type="text",
                    text=f"Found {len(edges)} circular edge(s):\n"
                    + "\n".join(f"  • {e}" for e in edges),
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error finding circular edges: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error finding circular edges: {str(e)}")]

    elif name == "find_edges_by_feature":
        try:
            edges = await edge_query.find_edges_by_feature(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                feature_id=arguments["featureId"],
            )
            if not edges:
                return [TextContent(type="text", text="No edges found for this feature.")]
            return [
                TextContent(
                    type="text",
                    text=f"Found {len(edges)} edge(s) from feature {arguments['featureId']}:\n"
                    + "\n".join(f"  • {e}" for e in edges),
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error finding edges: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error finding edges: {str(e)}")]

    elif name == "export_part_studio":
        try:
            result = await export_manager.export_part_studio(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                format_name=arguments.get("format", "STL"),
                part_id=arguments.get("partId"),
            )
            translation_id = result.get("id", "unknown")
            state = result.get("requestState", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Export started. Translation ID: {translation_id}\nState: {state}",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text", text=f"Error exporting: API returned {e.response.status_code}."
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error exporting: {str(e)}")]

    elif name == "export_assembly":
        try:
            result = await export_manager.export_assembly(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                format_name=arguments.get("format", "STL"),
            )
            translation_id = result.get("id", "unknown")
            state = result.get("requestState", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Export started. Translation ID: {translation_id}\nState: {state}",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text", text=f"Error exporting: API returned {e.response.status_code}."
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error exporting: {str(e)}")]

    elif name == "import_file":
        try:
            result = await export_manager.import_file(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                file_path=arguments["filePath"],
                format_name=arguments["format"],
                destination_element_id=arguments.get("destinationElementId"),
            )
            translation_id = result.get("id", "unknown")
            state = result.get("requestState", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Import started. Translation ID: {translation_id}\nState: {state}\nUse get_translation_status to poll for completion.",
                )
            ]
        except ValueError as e:
            return [TextContent(type="text", text=f"Error: {str(e)}")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text", text=f"Error importing: API returned {e.response.status_code}."
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error importing: {str(e)}")]

    elif name == "get_translation_status":
        try:
            result = await export_manager.get_translation_status(arguments["translationId"])
            state = result.get("requestState", "UNKNOWN")
            lines = [f"**Translation Status: {state}**"]
            if state == "DONE":
                result_url = result.get("resultExternalDataIds", [])
                if result_url:
                    lines.append(f"Result URL: {result_url}")
                lines.append("Translation completed successfully.")
            elif state == "FAILED":
                fail_reason = result.get("failureReason", "Unknown error")
                lines.append(f"Failure reason: {fail_reason}")
            else:
                lines.append("Translation is still in progress. Check again later.")
            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error checking translation status: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error checking translation status: {str(e)}")]

    elif name == "check_assembly_interference":
        try:
            interference_result = await check_assembly_interference(
                assembly_manager=assembly_manager,
                partstudio_manager=partstudio_manager,
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
            )
            return [TextContent(type="text", text=format_interference_result(interference_result))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error checking interference: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error checking interference: {str(e)}")]

    elif name == "analyze_assembly":
        try:
            result = await assembly_manager.analyze_assembly(
                arguments["documentId"],
                arguments["workspaceId"],
                arguments["elementId"],
            )
            lines = [
                f"**Assembly Analysis: {result['total_instances']} instances, {result['total_mates']} mates**\n"
            ]

            # Mate type summary
            if result["mate_type_summary"]:
                lines.append("**Mate Types:**")
                for mate_type, count in result["mate_type_summary"].items():
                    lines.append(f"  {mate_type}: {count}")
                lines.append("")

            # Mated vs unmated
            lines.append(
                f"**Mated parts:** {result['mated_count']} | **Unmated parts:** {result['unmated_count']}"
            )

            # Unmated parts detail
            if result["unmated_parts"]:
                lines.append("\n**Unmated (floating) parts:**")
                for part in result["unmated_parts"]:
                    lines.append(f"  - {part['name']} (ID: {part['instance_id']})")

            # Warnings
            if result["warnings"]:
                lines.append("\n**Warnings:**")
                for warning in result["warnings"]:
                    lines.append(f"  ⚠️ {warning}")
            else:
                lines.append("\n✅ No constraint issues detected.")

            return [TextContent(type="text", text="\n".join(lines))]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error analyzing assembly: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error analyzing assembly: {str(e)}")]

    elif name == "get_assembly_positions":
        try:
            report = await get_assembly_positions(
                assembly_manager=assembly_manager,
                partstudio_manager=partstudio_manager,
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
            )
            return [TextContent(type="text", text=report)]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting positions: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting positions: {str(e)}")]

    elif name == "set_instance_position":
        try:
            msg = await set_absolute_position(
                assembly_manager=assembly_manager,
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                instance_id=arguments["instanceId"],
                x_inches=arguments["x"],
                y_inches=arguments["y"],
                z_inches=arguments["z"],
            )
            return [TextContent(type="text", text=msg)]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error setting position: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error setting position: {str(e)}")]

    elif name == "align_instance_to_face":
        try:
            msg = await align_to_face(
                assembly_manager=assembly_manager,
                partstudio_manager=partstudio_manager,
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                source_instance_id=arguments["sourceInstanceId"],
                target_instance_id=arguments["targetInstanceId"],
                face=arguments["face"],
            )
            return [TextContent(type="text", text=msg)]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error aligning instance: API returned {e.response.status_code}.",
                )
            ]
        except ValueError as e:
            return [TextContent(type="text", text=f"Invalid input: {str(e)}")]
        except Exception as e:
            return [TextContent(type="text", text=f"Error aligning instance: {str(e)}")]

    elif name == "get_body_details":
        try:
            result = await partstudio_manager.get_body_details(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
            )

            bodies = result.get("bodies", [])
            if not bodies:
                return [TextContent(type="text", text="No bodies found in Part Studio.")]

            output_parts = []
            for body in bodies:
                body_id = body.get("id", "N/A")
                body_type = body.get("type", "N/A")

                faces = body.get("faces", [])

                # Collect planar face data for enrichment
                planar_data = []
                for face in faces:
                    surface = face.get("surface", {})
                    if surface.get("type", "").lower() == "plane":
                        normal = surface.get("normal", {})
                        origin = surface.get("origin", {})
                        planar_data.append(
                            {
                                "id": face.get("id", "N/A"),
                                "nx": normal.get("x", 0),
                                "ny": normal.get("y", 0),
                                "nz": normal.get("z", 0),
                                "ox": origin.get("x", 0),
                                "oy": origin.get("y", 0),
                                "oz": origin.get("z", 0),
                            }
                        )

                enriched = _enrich_rectangular_body(planar_data)

                if enriched:
                    dims = enriched["dimensions"]
                    part_header = f"**Body: {body_id}** (type: {body_type})"
                    part_header += f'\n  Bounding box: {dims[0]:.3f}" x {dims[1]:.3f}" x {dims[2]:.3f}" (X x Y x Z)'

                    faces_info = []
                    for face in faces:
                        face_id = face.get("id", "N/A")
                        surface = face.get("surface", {})
                        surface_type = surface.get("type", "unknown")

                        if face_id in enriched["faces"]:
                            ef = enriched["faces"][face_id]
                            face_line = f"  Face `{face_id}`: {surface_type}"
                            face_line += f" | {ef['label']} face"
                            face_line += f' | {ef["width"]:.2f}" x {ef["height"]:.2f}"'
                            face_line += f" | outward normal={ef['outward_normal']}"
                        else:
                            face_line = f"  Face `{face_id}`: {surface_type}"

                        faces_info.append(face_line)

                    faces_info.append("")
                    faces_info.append(
                        "  MC axes: Z=outward normal, X=world+X (for Y/Z faces). "
                        "offsetZ>0 moves AWAY from body, <0 moves INTO body."
                    )

                    output_parts.append(part_header + "\n" + "\n".join(faces_info))
                else:
                    # Fallback to original format for non-rectangular bodies
                    part_header = f"**Body: {body_id}** (type: {body_type})"
                    faces_info = []
                    for face in faces:
                        face_id = face.get("id", "N/A")
                        surface = face.get("surface", {})
                        surface_type = surface.get("type", "unknown")
                        face_line = f"  Face `{face_id}`: {surface_type}"
                        stype_lower = surface_type.lower()
                        if stype_lower == "plane":
                            normal = surface.get("normal", {})
                            origin = surface.get("origin", {})
                            nx = normal.get("x", 0)
                            ny = normal.get("y", 0)
                            nz = normal.get("z", 0)
                            ox = origin.get("x", 0)
                            oy = origin.get("y", 0)
                            oz = origin.get("z", 0)
                            face_line += f" | normal=({nx:.4f}, {ny:.4f}, {nz:.4f})"
                            face_line += f" | origin=({ox:.6f}, {oy:.6f}, {oz:.6f})m"
                        elif stype_lower == "cylinder":
                            radius = surface.get("radius", 0)
                            face_line += f" | radius={radius:.6f}m"
                        faces_info.append(face_line)
                    output_parts.append(part_header + "\n" + "\n".join(faces_info))

            return [
                TextContent(
                    type="text",
                    text=f"Body Details ({len(bodies)} bodies):\n\n" + "\n\n".join(output_parts),
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting body details: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting body details: {str(e)}")]

    elif name == "get_assembly_features":
        try:
            result = await assembly_manager.get_features(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
            )

            features = result.get("features", [])
            feature_states = result.get("featureStates", {})

            if not features:
                return [TextContent(type="text", text="No features found in assembly.")]

            feature_lines = []
            for i, feat in enumerate(features, 1):
                feat_type = feat.get("typeName", feat.get("btType", "unknown"))
                feat_id = feat.get("featureId", "N/A")
                feat_name = feat.get("name", "Unnamed")
                state_info = feature_states.get(feat_id, {})
                state = state_info.get("featureStatus", "UNKNOWN")

                line = f"{i}. **{feat_name}** ({feat_type})"
                line += f"\n   ID: `{feat_id}` | State: {state}"

                # For mates, show mate type
                if feat_type == "mate" or feat.get("btType") == "BTMMate-64":
                    params = feat.get("parameters", [])
                    for p in params:
                        if p.get("parameterId") == "mateType":
                            line += f" | Type: {p.get('value', 'N/A')}"
                            break

                feature_lines.append(line)

            return [
                TextContent(
                    type="text",
                    text=f"Assembly Features ({len(features)}):\n\n" + "\n\n".join(feature_lines),
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error getting assembly features: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error getting assembly features: {str(e)}")]

    elif name == "get_face_coordinate_system":
        try:
            from .analysis.face_cs import query_face_coordinate_system

            cs = await query_face_coordinate_system(
                assembly_manager=assembly_manager,
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                instance_id=arguments["instanceId"],
                face_id=arguments["faceId"],
            )

            ox, oy, oz = cs.origin_inches
            zx, zy, zz = cs.z_axis
            xx, xy, xz = cs.x_axis
            yx, yy, yz = cs.y_axis

            text = (
                f"Face `{arguments['faceId']}` coordinate system on instance `{arguments['instanceId']}`:\n\n"
                f"  Origin: ({ox:.4f}, {oy:.4f}, {oz:.4f}) inches\n"
                f"  Z-axis (outward normal): ({zx:.6f}, {zy:.6f}, {zz:.6f})\n"
                f"  X-axis: ({xx:.6f}, {xy:.6f}, {xz:.6f})\n"
                f"  Y-axis: ({yx:.6f}, {yy:.6f}, {yz:.6f})"
            )
            return [TextContent(type="text", text=text)]
        except RuntimeError as e:
            return [TextContent(type="text", text=f"Error querying face CS: {str(e)}")]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error querying face CS: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error querying face CS: {str(e)}")]

    elif name == "get_audit_log":
        try:
            entries = audit_logger.get_entries(
                tool_name=arguments.get("toolName"),
                limit=arguments.get("limit", 50),
                since=arguments.get("since"),
            )
            if not entries:
                return [TextContent(type="text", text="No audit log entries found.")]

            lines = [f"Audit Log ({len(entries)} entries)", ""]
            for i, entry in enumerate(entries, 1):
                status = "✓" if entry["success"] else "✗"
                lines.append(f"{i}. [{status}] {entry['tool_name']} at {entry['timestamp']}")
                args_summary = ", ".join(
                    f"{k}={v}"
                    for k, v in entry["arguments"].items()
                    if k in ("documentId", "workspaceId", "elementId")
                )
                if args_summary:
                    lines.append(f"   Args: {args_summary}")
                if entry.get("error"):
                    lines.append(f"   Error: {entry['error']}")
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            return [TextContent(type="text", text=f"Error reading audit log: {str(e)}")]

    elif name == "clear_audit_log":
        try:
            audit_logger.clear()
            return [TextContent(type="text", text="Audit log cleared.")]
        except Exception as e:
            return [TextContent(type="text", text=f"Error clearing audit log: {str(e)}")]

    elif name == "start_recording":
        try:
            macro_recorder.start_recording(arguments["name"], arguments.get("description", ""))
            return [
                TextContent(
                    type="text",
                    text=f"Started recording macro '{arguments['name']}'. All subsequent tool calls will be captured.",
                )
            ]
        except RuntimeError as e:
            return [TextContent(type="text", text=f"Error: {str(e)}")]
        except Exception as e:
            return [TextContent(type="text", text=f"Error starting recording: {str(e)}")]

    elif name == "stop_recording":
        try:
            result = macro_recorder.stop_recording()
            lines = [
                f"Stopped recording macro '{result['name']}'.",
                f"Description: {result['description'] or '(none)'}",
                f"Steps captured: {result['step_count']}",
            ]
            if result["steps"]:
                lines.append("\nPreview:")
                for i, step in enumerate(result["steps"], 1):
                    lines.append(
                        f"  {i}. {step['tool_name']}({', '.join(step['arguments'].keys())})"
                    )
            return [TextContent(type="text", text="\n".join(lines))]
        except RuntimeError as e:
            return [TextContent(type="text", text=f"Error: {str(e)}")]
        except Exception as e:
            return [TextContent(type="text", text=f"Error stopping recording: {str(e)}")]

    elif name == "save_macro":
        try:
            name = arguments["name"]
            description = arguments.get("description", "")
            steps = arguments.get("steps")
            if steps is None:
                # Use last recording if available
                last = macro_recorder.stop_recording() if macro_recorder.is_recording() else None
                if last is None:
                    return [
                        TextContent(
                            type="text",
                            text="Error: No recording in progress and no steps provided. Start a recording first or pass explicit steps.",
                        )
                    ]
                steps = last["steps"]
            file_path = macro_recorder.save_macro(name, steps, description)
            return [
                TextContent(
                    type="text", text=f"Macro '{name}' saved ({len(steps)} steps) to {file_path}"
                )
            ]
        except Exception as e:
            return [TextContent(type="text", text=f"Error saving macro: {str(e)}")]

    elif name == "list_macros":
        try:
            macros = macro_recorder.list_macros()
            if not macros:
                return [TextContent(type="text", text="No saved macros found.")]
            lines = [f"**Saved Macros ({len(macros)})**\n"]
            for macro_entry in macros:
                lines.append(f"- **{macro_entry['name']}** — {macro_entry['step_count']} steps")
                if macro_entry["description"]:
                    lines.append(f"  {macro_entry['description']}")
                lines.append(f"  Created: {macro_entry['created_at']}")
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            return [TextContent(type="text", text=f"Error listing macros: {str(e)}")]

    elif name == "run_macro":
        try:
            macro = macro_recorder.get_macro(arguments["name"])
            if macro is None:
                return [TextContent(type="text", text=f"Macro '{arguments['name']}' not found.")]

            steps = macro.get("steps", [])
            if not steps:
                return [TextContent(type="text", text=f"Macro '{arguments['name']}' has no steps.")]

            lines = [f"Running macro '{macro['name']}' ({len(steps)} steps)...\n"]
            success_count = 0
            failure_count = 0
            for i, step in enumerate(steps, 1):
                tool_name = step["tool_name"]
                step_args = step["arguments"]
                try:
                    step_result = await _handle_tool_call(tool_name, step_args)
                    has_err = any("Error" in (t.text or "") for t in step_result)
                    if has_err:
                        failure_count += 1
                        lines.append(f"  {i}. {tool_name} — FAILED")
                    else:
                        success_count += 1
                        lines.append(f"  {i}. {tool_name} — OK")
                except Exception as step_e:
                    failure_count += 1
                    lines.append(f"  {i}. {tool_name} — ERROR: {str(step_e)}")

            lines.append(
                f"\nResult: {success_count} succeeded, {failure_count} failed out of {len(steps)} steps."
            )
            return [TextContent(type="text", text="\n".join(lines))]
        except Exception as e:
            return [TextContent(type="text", text=f"Error running macro: {str(e)}")]

    elif name == "delete_macro":
        try:
            deleted = macro_recorder.delete_macro(arguments["name"])
            if deleted:
                return [TextContent(type="text", text=f"Macro '{arguments['name']}' deleted.")]
            else:
                return [TextContent(type="text", text=f"Macro '{arguments['name']}' not found.")]
        except Exception as e:
            return [TextContent(type="text", text=f"Error deleting macro: {str(e)}")]

    elif name == "make_folder":
        try:
            project = await document_manager.create_project(
                name=arguments["name"],
                description=arguments.get("description"),
            )
            project_id = project.get("id", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Created folder '{arguments['name']}'\n"
                    f"Project ID: {project_id}\n"
                    f"Use this ID with clean_directory to manage documents in this folder.",
                )
            ]
        except httpx.HTTPStatusError as e:
            logger.error(f"API error creating folder: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error creating folder: API returned {e.response.status_code}. Check permissions and try again.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating folder")
            return [TextContent(type="text", text=f"Error creating folder: {str(e)}")]

    elif name == "clean_directory":
        try:
            project_id = arguments["projectId"]
            name_pattern = arguments.get("namePattern", "").lower()
            delete_project = arguments.get("deleteProject", False)
            dry_run = arguments.get("dryRun", False)

            # List documents in the project
            docs = await document_manager.list_documents_in_project(project_id)

            if name_pattern:
                docs = [d for d in docs if name_pattern in d.name.lower()]

            if not docs:
                msg = "No documents found to delete"
                if name_pattern:
                    msg += f" matching pattern '{name_pattern}'"
                if delete_project and not dry_run:
                    await document_manager.delete_project(project_id)
                    msg += f". Folder '{project_id}' has been deleted."
                return [TextContent(type="text", text=msg + ".")]

            lines = []
            if dry_run:
                lines.append(
                    f"[DRY RUN] Would delete {len(docs)} document(s) from folder '{project_id}':"
                )
                for doc in docs:
                    lines.append(f"  - {doc.name} (ID: {doc.id})")
                if delete_project:
                    lines.append(f"  - Folder '{project_id}' would also be deleted.")
                return [TextContent(type="text", text="\n".join(lines))]

            # Actually delete
            success = 0
            failed = 0
            for doc in docs:
                try:
                    await document_manager.delete_document(doc.id)
                    success += 1
                except Exception as del_err:
                    logger.error(f"Failed to delete document {doc.id}: {del_err}")
                    failed += 1

            lines.append(f"Deleted {success}/{len(docs)} document(s) from folder '{project_id}'.")
            if failed:
                lines.append(f"{failed} deletion(s) failed (see logs).")

            if delete_project:
                try:
                    await document_manager.delete_project(project_id)
                    lines.append(f"Folder '{project_id}' has been deleted.")
                except Exception as proj_err:
                    logger.error(f"Failed to delete folder {project_id}: {proj_err}")
                    lines.append(f"Could not delete folder: {proj_err}")

            return [TextContent(type="text", text="\n".join(lines))]

        except httpx.HTTPStatusError as e:
            logger.error(f"API error cleaning directory: {e.response.status_code}")
            return [
                TextContent(
                    type="text",
                    text=f"Error cleaning directory: API returned {e.response.status_code}. Check the project ID and permissions.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error cleaning directory")
            return [TextContent(type="text", text=f"Error cleaning directory: {str(e)}")]

    elif name == "create_sketch_on_geometry":
        try:
            # Build empty sketch data if not provided
            entities = arguments.get("entities", [])
            constraints = arguments.get("constraints", [])
            sketch_data = {"entities": entities, "constraints": constraints}

            result = await partstudio_manager.create_sketch_on_geometry(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                name=arguments.get("name", "Sketch"),
                source_feature_id=arguments["sourceFeatureId"],
                sketch_data=sketch_data,
            )

            feature_id = result.get("feature", {}).get("featureId", "unknown")
            return [
                TextContent(
                    type="text",
                    text=f"Created sketch '{arguments.get('name', 'Sketch')}' on geometry from feature {arguments['sourceFeatureId']}.\n"
                    f"Feature ID: {feature_id}\n"
                    f"Face area: {result.get('face_area', 'unknown')}",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error creating sketch on geometry: API returned {e.response.status_code}. Check that the source feature ID is valid.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error creating sketch on geometry")
            return [TextContent(type="text", text=f"Error creating sketch on geometry: {str(e)}")]

    elif name == "group_features":
        try:
            result = await partstudio_manager.group_features(
                document_id=arguments["documentId"],
                workspace_id=arguments["workspaceId"],
                element_id=arguments["elementId"],
                name=arguments["name"],
                feature_ids=arguments["featureIds"],
            )
            return [
                TextContent(
                    type="text",
                    text=f"Created feature group '{arguments['name']}' with {len(arguments['featureIds'])} feature(s).",
                )
            ]
        except httpx.HTTPStatusError as e:
            return [
                TextContent(
                    type="text",
                    text=f"Error grouping features: API returned {e.response.status_code}.",
                )
            ]
        except Exception as e:
            logger.exception("Unexpected error grouping features")
            return [TextContent(type="text", text=f"Error grouping features: {str(e)}")]

    else:
        raise ValueError(f"Unknown tool: {name}")


@app.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    """Handle tool calls with audit logging, macro recording, and usage metering."""
    macro_recorder.record_step(name, arguments)
    api_key_text = _current_api_key.get()
    api_key_obj = None

    # Validate rate limit upfront if we're in authenticated mode
    if api_key_text:
        api_key_obj = auth_module.get_key_by_hash(api_key_text)
        if api_key_obj is None:
            raise PermissionError("Invalid API key.")
        auth_module.check_rate_limit(api_key_obj)

    try:
        result = await _handle_tool_call(name, arguments)
        has_error = any("Error" in (t.text or "") for t in result)
        audit_logger.log(name, arguments, not has_error)
        if api_key_obj:
            auth_module.log_usage(api_key_obj.key_id, name, success=not has_error)
        return result
    except Exception as e:
        audit_logger.log(name, arguments, False, str(e))
        if api_key_obj:
            auth_module.log_usage(api_key_obj.key_id, name, success=False)
        raise


async def main_stdio():
    """Run the MCP server with stdio transport."""
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


def create_sse_app():
    """Create SSE ASGI application with auth and billing endpoints."""
    from mcp.server.sse import SseServerTransport

    sse = SseServerTransport("/messages")

    # CORS configuration
    _cors_origins = os.getenv("OSA_CORS_ORIGINS", "*")
    _cors_origins_list = [o.strip() for o in _cors_origins.split(",") if o.strip()]

    def _cors_headers(origin: str | None = None) -> list[list[bytes]]:
        allowed = (
            origin
            if origin and origin in _cors_origins_list
            else (_cors_origins_list[0] if _cors_origins_list else "*")
        )
        return [
            [b"access-control-allow-origin", allowed.encode()],
            [b"access-control-allow-methods", b"GET, POST, DELETE, OPTIONS"],
            [b"access-control-allow-headers", b"content-type, x-api-key, stripe-signature"],
            [b"access-control-max-age", b"86400"],
        ]

    async def _read_body(receive):
        body = b""
        while True:
            message = await receive()
            if message["type"] == "http.request":
                body += message.get("body", b"")
                if not message.get("more_body", False):
                    break
        return body

    async def app_logic(scope, receive, send):
        """Main ASGI app logic."""
        if scope["type"] != "http":
            return

        path = scope["path"]
        method = scope["method"]
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        origin = headers.get("origin")

        # Wrap send to inject CORS headers into every response
        cors_hdrs = _cors_headers(origin)
        original_send = send

        async def send_with_cors(message):
            if message.get("type") == "http.response.start":
                existing = message.get("headers", [])
                message["headers"] = existing + cors_hdrs
            await original_send(message)

        send = send_with_cors

        # ─── CORS preflight ──────────────────────────────────────────────────
        if method == "OPTIONS":
            await send(
                {
                    "type": "http.response.start",
                    "status": 204,
                    "headers": [],
                }
            )
            await send({"type": "http.response.body", "body": b""})
            return

        # ─── Health check (liveness) ─────────────────────────────────────────
        if path == "/health" and method == "GET":
            await auth_module.send_json(send, 200, {"status": "ok", "version": "0.4.0"})
            return

        # ─── Readiness check (dependencies) ──────────────────────────────────
        if path == "/ready" and method == "GET":
            ready = {"status": "ready", "version": "0.4.0"}
            try:
                auth_module._init_db()
                ready["database"] = "ok"
            except Exception as db_exc:
                ready["database"] = "error"
                ready["status"] = "not_ready"
                logger.warning(f"Readiness check DB error: {db_exc}")
            await auth_module.send_json(send, 200 if ready["status"] == "ready" else 503, ready)
            return

        # ─── Billing: Checkout ───────────────────────────────────────────────
        if path == "/v1/billing/checkout" and method == "POST":
            body = await _read_body(receive)
            try:
                data = json.loads(body) if body else {}
            except json.JSONDecodeError:
                await auth_module.send_json(send, 400, {"error": "Invalid JSON"})
                return
            email = data.get("email", "")
            tier = data.get("tier", "pro")
            api_key_id = data.get("api_key_id")
            if not email:
                await auth_module.send_json(send, 400, {"error": "email is required"})
                return
            try:
                session = billing_module.create_checkout_session(
                    email=email, tier=tier, api_key_id=api_key_id
                )
                await auth_module.send_json(send, 200, {"checkout_url": session.url})
            except Exception as exc:
                logger.exception("Checkout creation failed")
                await auth_module.send_json(send, 500, {"error": str(exc)})
            return

        # ─── Billing: Portal ─────────────────────────────────────────────────
        if path == "/v1/billing/portal" and method == "POST":
            body = await _read_body(receive)
            try:
                data = json.loads(body) if body else {}
            except json.JSONDecodeError:
                await auth_module.send_json(send, 400, {"error": "Invalid JSON"})
                return
            customer_id = data.get("stripe_customer_id", "")
            if not customer_id:
                await auth_module.send_json(send, 400, {"error": "stripe_customer_id is required"})
                return
            try:
                session = billing_module.create_portal_session(customer_id)
                await auth_module.send_json(send, 200, {"portal_url": session.url})
            except Exception as exc:
                logger.exception("Portal creation failed")
                await auth_module.send_json(send, 500, {"error": str(exc)})
            return

        # ─── Billing: Webhook ────────────────────────────────────────────────
        if path == "/v1/billing/webhook" and method == "POST":
            body = await _read_body(receive)
            sig_header = headers.get("stripe-signature", "")
            try:
                result = billing_module.handle_webhook(body, sig_header)
                await auth_module.send_json(send, 200, result)
            except Exception as exc:
                logger.exception("Webhook handling failed")
                await auth_module.send_json(send, 400, {"error": str(exc)})
            return

        # ─── Dashboard ───────────────────────────────────────────────────────
        if path == "/dashboard" and method == "GET":
            api_key = auth_module.extract_api_key(scope)
            if not api_key:
                await auth_module.send_json(send, 401, {"error": "Missing X-API-Key header."})
                return
            html = render_dashboard(api_key)
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [[b"content-type", b"text/html"]],
                }
            )
            await send({"type": "http.response.body", "body": html.encode()})
            return

        # ─── Static landing pages ────────────────────────────────────────────
        landing_routes = {
            "/": "index.html",
            "/index.html": "index.html",
            "/success": "success.html",
            "/cancel": "cancel.html",
            "/docs": "docs.html",
        }
        if path in landing_routes:
            import pathlib

            landing_path = pathlib.Path(__file__).parent.parent / "landing" / landing_routes[path]
            if landing_path.exists():
                html = landing_path.read_text()
                await send(
                    {
                        "type": "http.response.start",
                        "status": 200,
                        "headers": [[b"content-type", b"text/html"]],
                    }
                )
                await send({"type": "http.response.body", "body": html.encode()})
            else:
                await auth_module.send_json(send, 404, {"error": f"Page not found: {path}"})
            return

        # ─── Workspaces API ──────────────────────────────────────────────────
        if path == "/v1/workspaces" and method == "POST":
            api_key = auth_module.extract_api_key(scope)
            if not api_key:
                await auth_module.send_json(send, 401, {"error": "Missing X-API-Key header."})
                return
            body = await _read_body(receive)
            try:
                data = json.loads(body) if body else {}
            except json.JSONDecodeError:
                await auth_module.send_json(send, 400, {"error": "Invalid JSON"})
                return
            name = data.get("name", "")
            if not name:
                await auth_module.send_json(send, 400, {"error": "name is required"})
                return
            try:
                ws = workspaces_module.create_workspace(name, api_key)
                await auth_module.send_json(
                    send,
                    201,
                    {
                        "workspace_id": ws.workspace_id,
                        "name": ws.name,
                        "tier": ws.tier,
                    },
                )
            except PermissionError as exc:
                await auth_module.send_json(send, 403, {"error": str(exc)})
            except Exception as exc:
                logger.exception("Workspace creation failed")
                await auth_module.send_json(send, 500, {"error": str(exc)})
            return

        if path == "/v1/workspaces" and method == "GET":
            api_key = auth_module.extract_api_key(scope)
            if not api_key:
                await auth_module.send_json(send, 401, {"error": "Missing X-API-Key header."})
                return
            workspaces = workspaces_module.get_workspaces_for_key(api_key)
            await auth_module.send_json(send, 200, {"workspaces": workspaces})
            return

        # Workspace member routes: /v1/workspaces/{id}/members
        if path.startswith("/v1/workspaces/") and "/members" in path:
            parts = path.strip("/").split("/")
            if len(parts) >= 4 and parts[1] == "workspaces":
                ws_id = parts[3]
                member_key_id = parts[4] if len(parts) >= 5 else None
                api_key = auth_module.extract_api_key(scope)
                if not api_key:
                    await auth_module.send_json(send, 401, {"error": "Missing X-API-Key header."})
                    return

                if method == "POST" and member_key_id is None:
                    body = await _read_body(receive)
                    try:
                        data = json.loads(body) if body else {}
                    except json.JSONDecodeError:
                        await auth_module.send_json(send, 400, {"error": "Invalid JSON"})
                        return
                    target_key_id = data.get("key_id", "")
                    role = data.get("role", "member")
                    if not target_key_id:
                        await auth_module.send_json(send, 400, {"error": "key_id is required"})
                        return
                    try:
                        workspaces_module.add_member(ws_id, api_key, target_key_id, role)
                        await auth_module.send_json(send, 200, {"status": "added"})
                    except PermissionError as exc:
                        await auth_module.send_json(send, 403, {"error": str(exc)})
                    except Exception as exc:
                        logger.exception("Add member failed")
                        await auth_module.send_json(send, 500, {"error": str(exc)})
                    return

                if method == "DELETE" and member_key_id:
                    try:
                        workspaces_module.remove_member(ws_id, api_key, member_key_id)
                        await auth_module.send_json(send, 200, {"status": "removed"})
                    except PermissionError as exc:
                        await auth_module.send_json(send, 403, {"error": str(exc)})
                    except Exception as exc:
                        logger.exception("Remove member failed")
                        await auth_module.send_json(send, 500, {"error": str(exc)})
                    return

                if method == "GET" and member_key_id is None:
                    try:
                        members = workspaces_module.get_workspace_members(ws_id)
                        await auth_module.send_json(send, 200, {"members": members})
                    except Exception as exc:
                        logger.exception("List members failed")
                        await auth_module.send_json(send, 500, {"error": str(exc)})
                    return

        # ─── SSE endpoint (requires API key) ─────────────────────────────────
        if path == "/sse":
            api_key = auth_module.extract_api_key(scope)
            if not api_key:
                await auth_module.send_json(
                    send,
                    401,
                    {
                        "error": "Missing X-API-Key header. Get a key at /v1/billing/checkout or use self-hosted stdio mode."
                    },
                )
                return
            key_obj = auth_module.get_key_by_hash(api_key)
            if key_obj is None:
                await auth_module.send_json(send, 401, {"error": "Invalid API key."})
                return
            # Use effective tier (personal or via workspace)
            effective_tier = workspaces_module.get_effective_tier(api_key)
            # Temporarily override the key's tier for rate limit check
            original_tier = key_obj.tier
            if effective_tier != original_tier:
                # We can't easily mutate the dataclass, so we'll create a custom limit check
                limit = auth_module.TIER_LIMITS.get(effective_tier, auth_module.TIER_LIMITS["free"])
                used = auth_module.get_usage_today(key_obj.key_id)
                if used >= limit:
                    await auth_module.send_json(
                        send,
                        429,
                        {
                            "error": f"Rate limit exceeded for tier '{effective_tier}': {used}/{limit} calls today."
                        },
                    )
                    return
            else:
                try:
                    auth_module.check_rate_limit(key_obj)
                except auth_module.RateLimitExceeded as exc:
                    await auth_module.send_json(send, 429, {"error": str(exc)})
                    return

            token = _current_api_key.set(api_key)
            try:
                async with sse.connect_sse(scope, receive, send) as streams:
                    await app.run(streams[0], streams[1], app.create_initialization_options())
            finally:
                _current_api_key.reset(token)
            return

        # ─── Messages endpoint ───────────────────────────────────────────────
        if path == "/messages" and method == "POST":
            await sse.handle_post_message(scope, receive, send)
            return

        # ─── 404 fallback ────────────────────────────────────────────────────
        await send(
            {
                "type": "http.response.start",
                "status": 404,
                "headers": [[b"content-type", b"text/plain"]],
            }
        )
        await send({"type": "http.response.body", "body": b"Not Found"})

    return app_logic


def create_sse_app_with_lifespan():
    """Create SSE ASGI application with lifespan support for graceful shutdown."""
    app_logic = create_sse_app()

    async def lifespan_app(scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif message["type"] == "lifespan.shutdown":
                    logger.info("Shutting down Onshape MCP server...")
                    try:
                        await client.close()
                        logger.info("Onshape client closed cleanly.")
                    except Exception as exc:
                        logger.warning(f"Error closing Onshape client: {exc}")
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        else:
            await app_logic(scope, receive, send)

    return lifespan_app


# Create module-level SSE app for uvicorn reload
sse_app = create_sse_app_with_lifespan()


def main():
    """Main entry point - run stdio by default."""
    # Check if we should run in SSE mode
    if "--sse" in sys.argv or os.getenv("MCP_TRANSPORT") == "sse":
        import uvicorn

        # Get port from args or env
        port = 3000
        for i, arg in enumerate(sys.argv):
            if arg == "--port" and i + 1 < len(sys.argv):
                port = int(sys.argv[i + 1])
        port = int(os.getenv("MCP_PORT", port))

        # Check if reload is requested
        reload = "--reload" in sys.argv or os.getenv("MCP_RELOAD") == "true"

        # Use 0.0.0.0 for Docker; allow override via env
        host = os.getenv("MCP_HOST", "0.0.0.0")
        print(f"Starting Onshape MCP server in SSE mode on {host}:{port}", file=sys.stderr)
        if reload:
            print("Auto-reload enabled - server will restart on code changes", file=sys.stderr)
            # When using reload, we need to pass the module path string
            # and uvicorn will import and re-import on changes
            uvicorn.run(
                "onshape_mcp.server:sse_app",
                host=host,
                port=port,
                reload=True,
                reload_dirs=["./onshape_mcp"],
            )
        else:
            # Without reload, pass the app instance directly
            uvicorn.run(sse_app, host=host, port=port)
    else:
        # Default to stdio
        asyncio.run(main_stdio())


if __name__ == "__main__":
    main()
