# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **Aerospace & DfAM Analysis:**
  - `analyze_overhangs` — Check overhang angles for additive manufacturing support requirements (default threshold 45°)
  - `dfm_check` — Full Design for Manufacturing report with overall score, errors, warnings, and recommendations
- **Geometry-Referenced Sketches:**
  - `create_sketch_on_geometry` — Create sketches on faces from existing features using FeatureScript face queries
  - Enables carpentry-correct parametric modeling where panels reference each other's geometry
- **Feature Tree Hygiene:**
  - `group_features` — Group features into named folders in the feature tree
- **Document Organization:**
  - `make_folder` — Create project folders (Onshape projects)
  - `clean_directory` — Bulk delete documents by pattern with dry-run support
- **Drawing Intelligence & DFM Analysis:**
  - `drawing_health_check` — Analyze drawings for missing views, scale issues, sheet coverage
  - `compare_drawings` — Diff two drawings to find added/removed/modified views
  - `extract_drawing_dimensions` — Geometry analysis with suggested dimension counts
  - `enhanced_bom` — BOM with part numbers, suppliers, material, mass, and cost fields
  - `bom_export_csv` — Export BOM to CSV for Excel/ERP import
  - New API modules: `DrawingManager` (`onshape_mcp/api/drawings.py`) and `DFMManager` (`onshape_mcp/api/dfm.py`)
- **Monetization foundation** for hosted SaaS:
  - API-key authentication and tier-based rate limiting (`onshape_mcp/auth.py`)
  - Stripe billing integration: Checkout, Customer Portal, webhooks (`onshape_mcp/billing.py`)
  - Admin CLI for key management (`onshape-mcp-admin`)
  - SSE endpoint now requires `X-API-Key` header; stdio mode remains free
  - Usage metering with daily limits: Free (100), Pro (10,000), Team (50,000), Enterprise (unlimited)
  - Commercial license (`LICENSE.commercial`) establishing open-core model
  - Landing page (`landing/index.html`) with pricing and Stripe checkout flow
  - Success/cancel/docs pages (`landing/success.html`, `landing/cancel.html`, `landing/docs.html`)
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

### Fixed

- **API Authentication** — Replaced broken Basic Auth with correct Onshape HMAC-SHA256 request signing
- **Crash Hardening** — `dfm_check`, `get_bom`, `analyze_assembly`, `get_parts` now defend against `None`/`str` responses from Onshape API
- **Missing Tool Handlers** — Added handlers for `create_sketch_rectangle`, `get_edges`, `find_circular_edges`, `find_edges_by_feature`
- **Test Collection Errors** — Fixed missing `Optional` import in `partstudio.py`
- **Workspace Bug** — `get_effective_tier()` now initializes workspace tables before querying

### Changed

- **Test Coverage** — 656 tests passing, coverage increased from ~55% to 64.4%
  - DFM tests: 16 new tests (dfm.py 10% → 100%)
  - Drawing tests: 12 new tests (drawings.py 9.6% → ~90%+)
  - Workspace tests: 19 new tests (workspaces.py 22% → 95%)
  - Admin CLI tests: 13 new tests (admin.py 0% → ~95%)
  - Dashboard tests: 7 new tests (dashboard.py 14.8% → 100%)
  - Billing tests: 18 new tests (billing.py 21% → 96.6%)
- **Code Quality** — All ruff lint checks pass; removed unused imports and variables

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
