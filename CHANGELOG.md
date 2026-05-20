# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **Drawing Intelligence & DFM Analysis:**
  - `drawing_health_check` — Analyze drawings for missing views, scale issues, sheet coverage
  - `compare_drawings` — Diff two drawings to find added/removed/modified views
  - `extract_drawing_dimensions` — Geometry analysis with suggested dimension counts
  - `enhanced_bom` — BOM with part numbers, suppliers, material, mass, and cost fields
  - `bom_export_csv` — Export BOM to CSV for Excel/ERP import
  - `dfm_check` — Design for Manufacturing analysis via FeatureScript (wall thickness, draft angles, undercuts, hole accessibility)
  - New API modules: `DrawingManager` (`onshape_mcp/api/drawings.py`) and `DFMManager` (`onshape_mcp/api/dfm.py`)
- **Monetization foundation** for hosted SaaS:
  - API-key authentication and tier-based rate limiting (`onshape_mcp/auth.py`)
  - Stripe billing integration: Checkout, Customer Portal, webhooks (`onshape_mcp/billing.py`)
  - Admin CLI for key management (`onshape-mcp-admin`)
  - SSE endpoint now requires `X-API-Key` header; stdio mode remains free
  - Usage metering with daily limits: Free (100), Pro (10,000), Team (50,000), Enterprise (unlimited)
  - Commercial license (`LICENSE.commercial`) establishing open-core model
  - Landing page (`landing/index.html`) with pricing and Stripe checkout flow
  - Billing setup documentation (`docs/BILLING_SETUP.md`)
- **Team workspaces** — Shared quotas, role-based access (owner/admin/member)
- **Usage dashboard** — `/dashboard` endpoint with subscription management
- **Containerization** — Dockerfile, docker-compose.yml, Fly.io config, GitHub Actions
- Assembly management tools: `create_assembly`, `add_assembly_instance`, `transform_instance`, `create_fastened_mate`, `create_revolute_mate`
- Expanded sketch geometry tools: `create_sketch_circle`, `create_sketch_line`, `create_sketch_arc`
- Part Studio feature tools: `create_fillet`, `create_chamfer`, `create_revolve`, `create_linear_pattern`, `create_circular_pattern`, `create_boolean`
- FeatureScript tools: `eval_featurescript`, `get_bounding_box`
- Export tools: `export_part_studio`, `export_assembly`
- API modules: `AssemblyManager`, `ExportManager`, `FeatureScriptManager`
- Builders: `BooleanBuilder`, `ChamferBuilder`, `FilletBuilder`, `MateConnectorBuilder`, `MateBuilder`, `LinearPatternBuilder`, `CircularPatternBuilder`, `RevolveBuilder`
- Knowledge base example: parametric bracket walkthrough

## [0.1.0] - 2025-02-20

### Added
- Onshape API client with OAuth and API key authentication
- Document management tools: `list_documents`, `get_document`, `create_document`
- Part Studio tools: `list_part_studios`, `create_part_studio`, `get_features`, `add_feature`
- Assembly tools: `list_assemblies`, `get_assembly_definition`, `add_assembly_instance`, `add_mate_connector`, `add_assembly_mate`
- Auto-load `.env` from package directory
- CI pipeline with multi-OS/Python matrix testing
- 80%+ test coverage requirement

[Unreleased]: https://github.com/hedless/onshape-mcp/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/hedless/onshape-mcp/releases/tag/v0.1.0
