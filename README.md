# Onshape AI Agent — Adam-Grade Feature-Tree Editing via MCP

An open-source, provider-agnostic AI agent for [Onshape](https://www.onshape.com/) that matches or exceeds **Adam**'s feature-tree editing capabilities through the **Model Context Protocol (MCP)**. Use it with Claude Desktop, Cursor, Gemini CLI, Windsurf, or any other MCP-compatible client — no vendor lock-in.

## What It Does

This MCP server exposes Adam-grade CAD manipulation primitives that let any LLM:

- **Inspect** feature trees, part metadata, sketch contents, and geometry
- **Edit** features by renaming, suppressing, reordering, or updating parameters
- **Parametrize** designs by extracting hardcoded values into named variables
- **Execute** custom FeatureScript for operations not available in the REST API
- **Query** edges by radius, type, or feature for intelligent fillet/chamfer workflows
- **Clean up** messy feature trees automatically (rename generics, suppress broken features)
- **Analyze** designs for manufacturability (DFM) and drawing completeness
- **Sketch on geometry** — create parametric sketches on faces from existing features

All changes are **parametric** — they live in the feature tree, not as black-box mesh exports.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  MCP Clients (Any Provider)                 │
│   Claude Desktop │ Cursor │ Gemini CLI │ Windsurf │ etc.   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼ MCP protocol (stdio / SSE)
┌─────────────────────────────────────────────────────────────┐
│              Onshape AI Agent — MCP Server                  │
│  ┌──────────────┐ ┌──────────────┐ ┌─────────────────────┐  │
│  │  Core Tools  │ │ Adam-Style   │ │ FeatureScript       │  │
│  │  (45+ tools) │ │  Workflows   │ │  Generation/Exec    │  │
│  └──────────────┘ └──────────────┘ └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼ Onshape REST API + FeatureScript
┌─────────────────────────────────────────────────────────────┐
│                        Onshape Cloud                         │
│              Part Studios │ Assemblies │ Drawings            │
└─────────────────────────────────────────────────────────────┘
```

## Installation

### Prerequisites

- Python 3.10+
- Onshape account with API access

### Setup

```bash
# Clone the repository
git clone <repo-url>
cd onshape-ai-agent

# Create a virtual environment
uv venv
source .venv/bin/activate

# Install dependencies
uv pip install -e ".[dev]"
```

### Onshape API Keys

1. Go to the [Onshape Developer Portal](https://dev-portal.onshape.com/)
2. Sign in with your Onshape account
3. Create a new API key
4. Copy the **Access Key** and **Secret Key**

## Usage

### Running the Server

```bash
# stdio mode (for Claude Desktop, Cursor, etc.)
onshape-ai-agent

# Or directly
python -m onshape_mcp.server

# SSE mode (for web clients)
python -m onshape_mcp.server --sse --port 3000
```

### Hosted SaaS (No Setup Required)

Don't want to self-host? Use the managed cloud endpoint:

| Tier | Price | Daily Calls | Best For |
|------|-------|-------------|----------|
| **Free** | $0 | 100 | Evaluation, hobbyists |
| **Pro** | $29/mo | 10,000 | Individual engineers |
| **Team** | $79/mo | 50,000 | Small engineering teams |
| **Enterprise** | Custom | Unlimited | Large orgs, on-premise, SOC 2 |

**Get started:**
1. Sign up at `https://onshape-ai-agent.com` (placeholder)
2. Copy your API key
3. Connect via SSE with the `X-API-Key` header

See [`docs/BILLING_SETUP.md`](docs/BILLING_SETUP.md) for self-hosted billing configuration with Stripe.

The open-source stdio server remains **free and unlimited** for local use.

### Configuring with Claude Desktop

Add to your Claude Desktop config (typically `~/Library/Application Support/Claude/claude_desktop_config.json` on macOS or `%APPDATA%\Claude\claude_desktop_config.json` on Windows):

```json
{
  "mcpServers": {
    "onshape": {
      "command": "/absolute/path/to/onshape-ai-agent/.venv/bin/python",
      "args": ["-m", "onshape_mcp.server"],
      "env": {
        "ONSHAPE_ACCESS_KEY": "your_access_key_here",
        "ONSHAPE_SECRET_KEY": "your_secret_key_here"
      }
    }
  }
}
```

### Configuring with Cursor

Add to your Cursor MCP settings (`~/.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "onshape": {
      "command": "/absolute/path/to/onshape-ai-agent/.venv/bin/python",
      "args": ["-m", "onshape_mcp.server"],
      "env": {
        "ONSHAPE_ACCESS_KEY": "your_access_key_here",
        "ONSHAPE_SECRET_KEY": "your_secret_key_here"
      }
    }
  }
}
```

## Available Tools

### Document & Navigation
| Tool | Description |
|------|-------------|
| `list_documents` | List documents with filtering and sorting |
| `search_documents` | Search documents by name or description |
| `get_document` | Get detailed document information |
| `get_document_summary` | Comprehensive summary with workspaces and elements |
| `find_part_studios` | Find Part Studios with optional name filtering |
| `get_elements` | Get all elements in a workspace |
| `get_parts` | Get all parts from a Part Studio |
| `create_document` | Create a new Onshape document |
| `create_part_studio` | Create a new Part Studio |

### Feature Tree Introspection (Adam-Grade)
| Tool | Description |
|------|-------------|
| `get_feature_tree` | Structured feature tree with names, types, IDs, suppression state |
| `get_feature_details` | Deep-dive into a single feature's parameters and dependencies |
| `get_part_metadata` | Mass, volume, density, center of mass for all parts |
| `get_variables` | Read the variable table |
| `get_configurations` | Get all configurable parameters and current configuration state |
| `analyze_feature_tree` | Comprehensive health check with score, issues, and suggestions |
| `get_body_details` | Face-level geometry with deterministic IDs |
| `get_edges` | All edges with geometry type and radius |
| `find_circular_edges` | Find circular edges filtered by radius |
| `find_edges_by_feature` | Find edges created by a specific feature |

### Feature Tree Modification (Adam-Grade)
| Tool | Description |
|------|-------------|
| `rename_feature` | Rename a feature to a descriptive name |
| `suppress_feature` | Hide a feature without deleting it |
| `unsuppress_feature` | Restore a suppressed feature |
| `reorder_features` | Reorder the feature tree |
| `update_feature_parameters` | Change dimensions, depths, angles, etc. |
| `delete_feature` | Remove a feature from the tree |
| `set_variable` | Create or update a variable |
| `extract_variable` | Extract a hardcoded parameter into a named variable |
| `set_configuration` | Set the active configuration for a Part Studio |

### FeatureScript & Custom Operations
| Tool | Description |
|------|-------------|
| `eval_featurescript` | Evaluate a read-only FeatureScript expression |
| `execute_featurescript` | Execute custom FeatureScript by creating a Feature Studio |
| `get_bounding_box` | Get the tight bounding box of all parts |

### Workflow Automation (Adam-Grade)
| Tool | Description |
|------|-------------|
| `cleanup_feature_tree` | Auto-rename generic features, suppress broken ones |
| `find_redundant_features` | Identify adjacent same-type features with identical parameters |
| `merge_redundant_features` | Merge redundant features (dry-run by default) |
| `optimize_feature_tree` | One-pass super-cleanup: rename + suppress + redundancy + hardcoded scan |
| `add_feature_from_prompt` | Add hole, fillet, chamfer, or extrude from a natural language description |

### Sketch & Feature Creation
| Tool | Description |
|------|-------------|
| `create_sketch_rectangle` | Rectangle with optional variable references |
| `create_sketch_circle` | Circle on a standard plane |
| `create_sketch_line` | Line on a standard plane |
| `create_sketch_arc` | Arc on a standard plane |
| `create_sketch_on_geometry` | Sketch on a face from an existing feature |
| `create_extrude` | Extrude a sketch |
| `create_thicken` | Thicken a sketch |
| `create_revolve` | Revolve a sketch around an axis |
| `create_fillet` | Round edges by edge IDs |
| `create_chamfer` | Bevel edges by edge IDs |
| `create_linear_pattern` | Repeat features along an axis |
| `create_circular_pattern` | Repeat features around an axis |
| `create_boolean` | Union, subtract, or intersect bodies |
| `group_features` | Group features into a named folder in the feature tree |

### Assembly Management
| Tool | Description |
|------|-------------|
| `create_assembly` | Create a new Assembly |
| `add_assembly_instance` | Add a part or sub-assembly instance |
| `transform_instance` | Apply a relative transform |
| `set_instance_position` | Set absolute position |
| `align_instance_to_face` | Align instance flush against a face |
| `create_mate_connector` | Create an explicit mate connector |
| `create_fastened_mate` | Rigid mate between two instances |
| `create_revolute_mate` | Rotational mate |
| `create_slider_mate` | Linear motion mate |
| `create_cylindrical_mate` | Slide + rotate mate |
| `get_assembly` | Get assembly structure |
| `get_assembly_features` | Get all features with their state |
| `get_assembly_positions` | Get positions and bounds of all instances |
| `check_assembly_interference` | Check for overlapping parts |
| `get_bom` | Bill of Materials with quantities, mass, and material |
| `analyze_assembly` | Analyze mates, find unmated parts, detect constraint issues |
| `get_face_coordinate_system` | Query outward-facing coordinate system for a face |

### DFM & Manufacturing Analysis
| Tool | Description |
|------|-------------|
| `dfm_check` | Full Design for Manufacturing report (wall thickness, draft, undercuts, holes) |
| `analyze_overhangs` | Check overhang angles for additive manufacturing support requirements |
| `enhanced_bom` | BOM with part numbers, suppliers, material, mass, and cost fields |
| `bom_export_csv` | Export BOM to CSV for Excel/ERP import |

### Document Organization
| Tool | Description |
|------|-------------|
| `make_folder` | Create a project folder |
| `clean_directory` | Bulk delete documents by pattern (with dry-run support) |

### Export
| Tool | Description |
|------|-------------|
| `export_part_studio` | Export to STL, STEP, PARASOLID, GLTF, OBJ |
| `export_assembly` | Export to STL, STEP, GLTF |
| `import_file` | Import STEP, IGES, SolidWorks, CATIA, NX, etc. |
| `get_translation_status` | Check import/export translation job status |

### Drawing Intelligence
| Tool | Description |
|------|-------------|
| `list_drawings` | List all drawing elements in a workspace |
| `get_drawing_views` | Get all views from a drawing with types and scales |
| `drawing_health_check` | Analyze drawings for missing views, scale issues, sheet coverage |
| `compare_drawings` | Diff two drawings to find added/removed/modified views |
| `extract_drawing_dimensions` | Geometry analysis with suggested dimension counts |

### Version & Audit
| Tool | Description |
|------|-------------|
| `list_versions` | List all versions of a document |
| `create_version` | Create a new named version |
| `get_audit_log` | View audit trail of all MCP tool calls |
| `clear_audit_log` | Clear the local audit log |

### Macro & Recording
| Tool | Description |
|------|-------------|
| `start_recording` | Start capturing tool calls into a macro |
| `stop_recording` | Stop recording and preview captured steps |
| `save_macro` | Save a recorded macro to disk for replay |
| `list_macros` | List all saved macros |
| `run_macro` | Replay a saved macro step by step |
| `delete_macro` | Delete a saved macro |

## Example Prompts

These prompts work with any MCP-compatible LLM client:

> **"Rename all features in this Part Studio with descriptive names."**
> LLM calls: `get_feature_tree` → `rename_feature` (for each generic name)

> **"Increase wall thickness from 2 mm to 3 mm."**
> LLM calls: `get_feature_details` → `update_feature_parameters` (or `extract_variable`)

> **"Add four mounting holes with a 5 mm diameter on this face."**
> LLM calls: `get_body_details` → `create_sketch_circle` → `create_extrude` (remove) → `create_linear_pattern`

> **"Clean up this messy feature tree."**
> LLM calls: `cleanup_feature_tree`

> **"Parametrize this design so I can change the overall height from one variable."**
> LLM calls: `get_feature_tree` → `get_feature_details` → `extract_variable` → `update_feature_parameters`

> **"Round all sharp internal edges with a 2 mm fillet."**
> LLM calls: `find_circular_edges` (or `get_edges`) → `create_fillet`

> **"Record a macro that cleans up the feature tree and then run it on all my Part Studios."**
> LLM calls: `start_recording` → `cleanup_feature_tree` → `stop_recording` → `save_macro` → `run_macro`

> **"Analyze this assembly for constraint issues."**
> LLM calls: `analyze_assembly`

> **"List all drawings in this document and show me their views."**
> LLM calls: `list_drawings` → `get_drawing_views`

> **"Import this SolidWorks assembly into Onshape."**
> LLM calls: `import_file` → `get_translation_status`

> **"Run a health check on this Part Studio and tell me what needs fixing."**
> LLM calls: `analyze_feature_tree`

## Documentation

| Doc | What It Covers |
|-----|---------------|
| [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) | Getting an API key, connecting Claude/Cursor, example prompts, team workspaces |
| [`docs/DEPLOYMENT_GUIDE.md`](docs/DEPLOYMENT_GUIDE.md) | Docker, Fly.io, AWS, GCP, bare metal — step-by-step |
| [`docs/BILLING_SETUP.md`](docs/BILLING_SETUP.md) | Stripe products, webhooks, checkout flow, rate limits |
| [`docs/API_REFERENCE.md`](docs/API_REFERENCE.md) | All HTTP endpoints: health, billing, workspaces, dashboard, SSE |
| [`docs/MARKET_RESEARCH_2026.md`](docs/MARKET_RESEARCH_2026.md) | Competitive landscape, pricing strategy, go-to-market plan |

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov

# Run specific module
pytest tests/api/test_partstudio.py -v
```

### Code Formatting

```bash
ruff format .
ruff check .
```

## Design Principles

1. **Provider Agnostic via MCP**: No LLM API keys in the server. Reasoning happens in the user's chosen MCP client.
2. **Fail-Safe by Default**: Destructive operations return clear success/failure messages.
3. **FeatureScript as Escape Hatch**: REST API covers 80% of edits; FeatureScript covers the remaining 20%.
4. **Stateless Server**: Each tool call is independent; no session state besides Onshape OAuth credentials.

## Success Criteria

- [x] MCP server installs with `pip install -e .`
- [x] Works out-of-the-box with Claude Desktop, Cursor, and Gemini CLI
- [x] Can replicate Adam's demo prompts
- [x] All changes are parametric (live in the feature tree)
- [x] Open-source license (MIT)
- [x] Hosted SaaS with Stripe billing (Pro / Team / Enterprise)
- [x] API-key auth and usage metering
- [x] Team workspaces with shared quotas
- [x] User dashboard for usage and subscription management
- [x] Docker + Fly.io + AWS deployment ready

## License

MIT License

## Acknowledgments

- Built on top of [hedless/onshape-mcp](https://github.com/hedless/onshape-mcp) — the original Onshape MCP server with 45+ tools
- Edge query tools inspired by [clarsbyte/onshape-mcp](https://github.com/clarsbyte/onshape-mcp)
- [Model Context Protocol](https://modelcontextprotocol.io/)
- Onshape API documentation: https://onshape-public.github.io/docs/
# bob_onshape_assistant
