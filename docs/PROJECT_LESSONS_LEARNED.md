# Project Lessons Learned: Onshape MCP, CAD Design & Aerospace Research

> **Project**: onshape-ai-agent (Onshape MCP Server)
> **Last Updated**: 2026-05-21
> **Scope**: MCP server development, modular CAD design, aerospace research, UAS regulations

---

## Table of Contents

1. [Onshape MCP Tool Development](#1-onshape-mcp-tool-development)
2. [Castle Project: Modular CAD Design](#2-castle-project-modular-cad-design)
3. [Aerospace Design Research](#3-aerospace-design-research)
4. [Drone Regulations & Flight Software](#4-drone-regulations--flight-software)
5. [Quadcopter Frame Implementation](#5-quadcopter-frame-implementation)
6. [General CAD/CAM Workflow Patterns](#6-generalcadcam-workflow-patterns)
7. [Code Changes Log](#7-code-changes-log)

---

## 1. Onshape MCP Tool Development

### What Worked

| Tool/Feature | Result | Notes |
|-------------|--------|-------|
| `create_document(isPublic=true)` | ✅ Reliable | Must be public on free accounts |
| `create_part_studio` | ✅ Reliable | Creates elements without issues |
| `create_assembly` | ✅ Reliable | For multi-part assemblies |
| `create_sketch_rectangle/circle/line/arc` | ✅ Reliable | Standard plane sketches work well |
| `create_extrude` | ✅ Reliable | NEW/ADD/REMOVE all functional |
| `add_assembly_instance` | ⚠️ Sequential only | Parallel calls fail silently |
| `transform_instance` | ✅ Reliable | Relative transforms in inches/degrees |
| `get_feature_tree` | ✅ Reliable | Essential for debugging |
| `export_part_studio` / `export_assembly` | ✅ Reliable | STL export workflow stable |
| `get_translation_status` | ✅ Reliable | Poll until DONE |
| `check_assembly_interference` | ✅ Reliable | AABB-based detection |
| `get_document_summary` | ✅ Reliable | Quick ID lookup |
| `get_elements` | ✅ Reliable | Lists all workspace elements |

### What Failed / Required Workarounds

| Tool/Feature | Problem | Workaround |
|-------------|---------|------------|
| `make_folder` | 404 — `/api/v6/projects` unavailable | Don't use on free accounts |
| `set_variable` | 404 — variable table POST unavailable | Hardcode dimensions in inches |
| `get_edges` | "Unknown tool" — registered but no handler | Cannot use for fillets/chamfers |
| `find_edges_by_feature` | "Unknown tool" — registered but no handler | Cannot query edges |
| `create_linear_pattern` | ERROR state for feature-based patterns | Individual sketch+extrude per feature |
| `dfm_check` | `'NoneType' object has no attribute 'get'` | Manual DFM review |
| `get_bom` | `'str' object has no attribute 'get'` | Manual BOM generation |
| `get_part_metadata` | Attribute error | Use `get_bounding_box` instead |
| Batch `add_assembly_instance` | Only 5/10 calls succeed | Add instances one at a time |
| `add_feature_from_prompt` | Only supports hole/fillet/chamfer/extrude | Use explicit tools for complex features |

### Free Account Limitations

- [ ] Documents **must** be public (`isPublic=true`)
- [ ] No variable table writes (`set_variable` → 404)
- [ ] No project/folder creation (`make_folder` → 404)
- [ ] Some analysis tools broken (DFM, BOM)
- [ ] `get_variables` (GET) works but is useless without write access

### Key API Patterns

**Document + Workspace + Element IDs are the Holy Trinity.** Every operation requires all three. Cache them at the start of a session.

```
Document ID  → create_document
Workspace ID → get_document_summary (first workspace)
Element ID   → get_elements (filter by type)
```

**Standard Plane IDs (memorize these):**
| Plane | ID | Sketch Coordinates | Extrude Direction |
|-------|-----|-------------------|-------------------|
| Front | JCC | (X, Z) | ±Y |
| Top | JDC | (X, Y) | ±Z |
| Right | JEC | (Y, Z) | ±X |

---

## 2. Castle Project: Modular CAD Design

### Document
- **ID**: `ff2a5a5a9c99b41d36018a26`
- **Workspace**: `9a92b8437a7d8f6ba3434134`
- **Modules**: 4 Part Studios + 1 Assembly

### Module Summary

| Module | Dimensions | Features | Key Design Choices |
|--------|-----------|----------|-------------------|
| **Wall_Straight** | 2.4"×0.16"×1.2" | 34 | 7H+7V etched grooves, 2 windows |
| **Tower_Corner** | Ø1.0"×2.0" | 22 | Cylinder, window indents, 4H grooves |
| **Gatehouse** | 2.0"×0.32"×1.4" | 36 | Gate opening, 6H+6V grooves |
| **Keep** | 1.8"×1.8"×2.8" | 100 | 4-face brick pattern, door, 0 errors |
| **Assembly** | 10 instances | — | Square courtyard layout |

### Critical Design Pattern: Shallow Surface Etch

For brick grooves that are visible but don't compromise structural integrity:

```python
create_sketch_rectangle(..., plane="Front")
create_extrude(
    sketchFeatureId="...",
    depth=0.02,        # ~0.5mm shallow etch
    operationType="REMOVE"
)
```

### Critical Design Pattern: Opposite-Face Etching

Added `oppositeDirection` parameter to `create_extrude` to etch faces opposite to sketch plane default:

```python
create_extrude(
    sketchFeatureId="...",
    depth=0.02,
    operationType="REMOVE",
    oppositeDirection=True   # etches back/left face
)
```

**Mapping:**
| Sketch Plane | Default Etches | `oppositeDirection=true` Etches |
|-------------|---------------|--------------------------------|
| Front (JCC) | Front face (Y+) | Back face (Y−) |
| Right (JEC) | Right face (X+) | Left face (X−) |
| Top (JDC) | Top face (Z+) | Bottom face (Z−) |

### Assembly Positioning Formula

For a square courtyard with outer dimension `D`:
- **Towers**: at corners `(±D/2, ±D/2, 0)`
- **Walls**: at midpoints, rotated 90° intervals
- **Gatehouse**: at front midpoint, offset outward by its depth
- **Keep**: at center `(0, 0, 0)`

### Castle Feature Counts by Face

| Module | Face | Grooves |
|--------|------|---------|
| Keep | Front | 13H + 5V |
| Keep | Right | 3H + 3V |
| Keep | Back | 13H + 5V (oppositeDirection) |
| Keep | Left | 3H + 3V (oppositeDirection) |

---

## 3. Aerospace Design Research

### Key Insights Applied to CAD Work

1. **Material Selection Framework**: Use stiffness vs. density charts. For 3D-printed drone parts, PETG/ABS strike the best balance of strength, weight, and printability.

2. **Damage Tolerance Philosophy**: Assume cracks exist; design so they grow slowly. In CAD terms: avoid sharp internal corners, use generous fillets (when tools allow), and design inspection-accessible features.

3. **Composite Ply Design**: Align fibers with principal stress directions. For FDM prints, this translates to orienting layer lines perpendicular to expected load directions.

4. **Sandwich Construction**: `[Skin]—[Core]—[Skin]` pattern. For printable drone frames, hollow sections with internal ribs approximate this at lower complexity.

5. **Safety Factors**: Aerospace uses 1.5× for static, 4× for fatigue. For hobby drone frames, 2× is reasonable given less rigorous testing.

### Design for Additive Manufacturing (DfAM) Rules Applied

| Rule | Implementation |
|------|---------------|
| **Integrate DfAM early** | Designed frame as single integrated piece |
| **Part consolidation** | Hub + arms = one body (no fasteners) |
| **Overhang angles** | Kept all features ≤45° from vertical |
| **Wall thickness** | 0.125" = 3× typical 0.4mm nozzle perimeters |
| **Design for surface finish** | Shallow etches (0.02") instead of deep cuts |
| **Orientation matters** | Frame prints flat for maximum interlayer strength |

---

## 4. Drone Regulations & Flight Software

### Regulatory Landscape (2026)

**FAA (United States):**
| Rule | Status | Key Requirement |
|------|--------|----------------|
| Part 89 (Remote ID) | Active | All drones >0.55 lbs must broadcast ID |
| Part 107 (Commercial) | Active | VLOS, 400 ft, pilot certificate |
| Part 108 (BVLOS) | Proposed (Spring 2026) | Risk-based framework, replaces waivers |
| Part 146 (UTM) | Proposed | Automated Data Service Providers |

**EASA (European Union):**
| Category | Risk | Authorization |
|----------|------|--------------|
| Open (A1/A2/A3) | Low | Self-declared |
| Specific (STS/SORA) | Medium | Operational authorization |
| Certified | High | Full type certification |

### Flight Software Standards

| Standard | Purpose | DAL A Impact |
|----------|---------|-------------|
| **DO-178C** | Airborne software certification | Catastrophic failure = most stringent |
| **DO-330** | Tool qualification | Verify tools used for DAL A software |
| **DO-331** | Model-Based Development | Simulink/SCADE integration |
| **DO-254** | Complex electronic hardware | FPGA/ASIC certification |
| **ARP4754A** | System development | Framework for aircraft systems |

### UAS Software Architecture Pattern

```
COMPANION COMPUTER (Linux, ROS 2, AI)
  - Perception, planning, high-level autonomy
  - Non-deterministic, ~10-30 Hz
           |
           | MAVLink / MicroXRCE-DDS
           ▼
FLIGHT CONTROLLER (RTOS, PX4/ArduPilot)
  - Attitude/position control, failsafe
  - Deterministic, 400-1000 Hz
```

**Golden Rule**: Flight controller is the "safety envelope guardian." Companion computer provides intelligence; flight controller ensures safety.

---

## 5. Quadcopter Frame Implementation

### Document
- **ID**: `a0d56f78dce9c8857ad39ef6`
- **Workspace**: `535b0d505bd3c9ed210c19c4`
- **Part Studio**: `40ec79a721b53b6045ec318c`
- **Assembly**: `7a1ff260f75849cf8f19154e`

### Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Integrated X-frame** | Eliminates arm-hub fasteners (part consolidation) |
| **0.125" thickness** | Standard FDM-friendly dimension |
| **Ø0.5" motor holes** | Fits common 22xx brushless motor mounts |
| **Ø0.3" lightening holes** | Weight reduction without structural compromise |
| **305mm diagonal** | Standard small-to-medium quadcopter class |
| **No fillets** | Edge query tools unavailable; add in post-processing if needed |

### Feature Tree

26 features, all OK:
- 1 hub sketch + extrude (NEW)
- 4 arm sketches + extrudes (ADD)
- 4 motor mount circles + extrudes (REMOVE)
- 4 lightening circles + extrudes (REMOVE)

### Build Process

```
Hub (NEW) → Arms (ADD×4) → Motor Holes (REMOVE×4) → Lighten Holes (REMOVE×4)
```

### Export
- STL exported successfully
- Bounding box: 12"×12"×0.125" (305×305×3.2 mm)

---

## 6. General CAD/CAM Workflow Patterns

### The Onshape MCP Workflow

```
1. Create document (isPublic=true)
2. Get workspace ID from document summary
3. Get element IDs (Part Studio, Assembly)
4. Design in Part Studio:
   a. Sketch on standard plane
   b. Extrude (NEW/ADD/REMOVE)
   c. Repeat for all features
5. Verify: get_feature_tree (check for ERROR)
6. Export: export_part_studio → poll get_translation_status
7. Assembly: add_assembly_instance (one at a time!)
8. Position: transform_instance or set_instance_position
9. Validate: check_assembly_interference
```

### Sketch Plane Selection Guide

| Feature Type | Plane | Extrude Direction | Operation |
|-------------|-------|------------------|-----------|
| Base plate / hub | Top (JDC) | +Z | NEW |
| Vertical wall | Front (JCC) | +Y or −Y | NEW or REMOVE |
| Side feature | Right (JEC) | +X or −X | REMOVE (etch) |
| Through-hole | Any intersecting plane | Through body | REMOVE |
| Surface groove | Face plane | Shallow (0.02") | REMOVE |

### Troubleshooting Decision Tree

```
Extrude ERROR?
├── Sketch outside body bounds? → Adjust coordinates
├── Operation type wrong? → Try NEW first to validate sketch
├── Depth too shallow? → Increase to >0.01"
└── Feature intersects itself? → Simplify geometry

Instance missing after batch creation?
└── Add one at a time in loop (parallel calls fail)

"Unknown tool" error?
└── Tool registered in list_tools but missing handler in server.py
→ Add elif branch in _handle_tool_call()

Assembly overlap?
├── Check transform values
├── Verify rotation direction
└── Use check_assembly_interference
```

---

## 7. Code Changes Log

### Changes to `onshape_mcp/builders/extrude.py`

Added `opposite_direction` parameter to `ExtrudeBuilder`:
- Constructor now accepts `opposite_direction: bool = False`
- Build output sets `BTMParameterBoolean-144` value from `self.opposite_direction`

### Changes to `onshape_mcp/server.py`

1. **Tool schema updated**: Added `oppositeDirection` boolean to `create_extrude` input schema
2. **Handler updated**: Passes `arguments.get("oppositeDirection", False)` to `ExtrudeBuilder`

### Test Results

All 571 tests pass after changes:
```bash
.venv/bin/python -m pytest tests/ -x -q --tb=short
# Result: 571 passed in 8.62s
```

### Files Created

| File | Purpose |
|------|---------|
| `docs/castle_lessons_learned.md` | Castle project reference (384 lines) |
| `docs/aerospace_design_best_practices.md` | Aerospace research (392 lines) |
| `docs/drone_regulations_flight_software_guidelines.md` | Drone/UAS research (609 lines) |
| `docs/quadcopter_frame_design.md` | Quadcopter frame documentation |
| `docs/PROJECT_LESSONS_LEARNED.md` | This master document |

### Onshape Documents Created

| Document | ID | Elements |
|----------|-----|----------|
| Modular Castle | `ff2a5a5a9c99b41d36018a26` | 4 Part Studios + 1 Assembly |
| Quadcopter Frame v1 | `a0d56f78dce9c8857ad39ef6` | 1 Part Studio + 1 Assembly |

---

## Quick Reference: MCP Tool Calls That Work

```python
# Create document
create_document(name="Project", isPublic=true)

# Get IDs
get_document_summary(documentId=...)
get_elements(documentId=..., workspaceId=..., elementType="PARTSTUDIO")

# Sketch
create_sketch_rectangle(documentId=..., workspaceId=..., elementId=..., corner1=[x1,y1], corner2=[x2,y2], plane="Top")
create_sketch_circle(documentId=..., workspaceId=..., elementId=..., radius=r, centerX=x, centerY=y, plane="Top")

# Extrude
create_extrude(documentId=..., workspaceId=..., elementId=..., sketchFeatureId=..., depth=d, operationType="NEW|ADD|REMOVE", oppositeDirection=false)

# Assembly (ONE AT A TIME)
add_assembly_instance(documentId=..., workspaceId=..., elementId=..., partStudioElementId=...)
transform_instance(documentId=..., workspaceId=..., elementId=..., instanceId=..., translateX=..., translateY=..., translateZ=..., rotateZ=...)

# Verify
check_assembly_interference(documentId=..., workspaceId=..., elementId=...)
get_feature_tree(documentId=..., workspaceId=..., elementId=...)

# Export
export_part_studio(documentId=..., workspaceId=..., elementId=..., format="STL")
get_translation_status(translationId=...)
```

---

> **Document Maintainer Note**: This is a living document. Update after each major project phase. The Onshape API and regulations evolve—review quarterly.
