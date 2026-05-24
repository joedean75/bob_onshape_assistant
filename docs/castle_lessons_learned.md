# Modular Castle Design: Lessons Learned & Future Reference

> **Project**: Modular Castle (public Onshape document)
> **Document ID**: `ff2a5a5a9c99b41d36018a26`
> **Workspace ID**: `9a92b8437a7d8f6ba3434134`
> **Last Updated**: 2026-05-21

---

## Quick Reference

### Document Structure
| Element | Type | ID |
|---------|------|-----|
| Wall_Straight | Part Studio | `7d59bfad438d6e0efd50e571` |
| Tower_Corner | Part Studio | `611208a10f9ea6572910d14f` |
| Gatehouse | Part Studio | `115cb57f0a9b20f745e73b98` |
| Keep | Part Studio | `405894c70bba55117b3c26ec` |
| Castle_Assembly | Assembly | `0ac6e5debb6484beb4c340e6` |

### Standard Plane IDs
| Plane | Deterministic ID | Coordinates | Extrude Direction |
|-------|-----------------|-------------|-------------------|
| Front | `JCC` | X-Z at Y=0 | ±Y |
| Top | `JDC` | X-Y at Z=0 | ±Z |
| Right | `JEC` | Y-Z at X=0 | ±X |

> **Key**: `oppositeDirection=true` reverses the default extrude direction. Use this to etch faces on the opposite side of the sketch plane.

### Design Parameters (All in Inches)
| Module | W×D×H | Groove Depth | Groove Width | Notes |
|--------|-------|-------------|-------------|-------|
| Wall | 2.4 × 0.16 × 1.2 | 0.02" | H:0.01", V:0.02" | 7H+7V grooves, 2 windows |
| Tower | Ø1.0 × 2.0 | 0.02" | 0.02" | 4H grooves/front+right |
| Gatehouse | 2.0 × 0.32 × 1.4 | 0.02" | 0.02" | 6H+6V front+back, gate+window |
| Keep | 1.8 × 1.8 × 2.8 | 0.02" | 0.02" | 13H+5V front+back, 3H+3V left+right, door |

---

## Phase 1: Account & Document Setup

### What Worked
- `create_document(name="...", isPublic=true)` succeeds immediately.
- New documents come with **one default Part Studio + one default Assembly** automatically.
- `create_part_studio` and `create_assembly` work for adding more elements.

### What Failed
| Issue | Error | Fix |
|-------|-------|-----|
| `make_folder` | 404 — `/api/v6/projects` unavailable | Don't use on free accounts |
| `create_document` without `isPublic` | 409 — "Free accounts only allow public docs" | Always pass `isPublic=true` |
| `set_variable` | 404 — variable table POST unavailable | Hardcode dimensions in inches |

### Free Account Limitations (Checklist)
- [ ] Documents **must** be public (`isPublic=true`)
- [ ] Variable table writes fail (`set_variable` → 404)
- [ ] Project/folder creation fails (`make_folder` → 404)
- [ ] `get_variables` (GET) works, but useless if you can't write

---

## Phase 2: Sketch & Extrude Patterns

### Pattern A: Shallow Surface Etch (Brick Groove)
Use this for brick lines, mortar grooves, and any surface detail that should **not** cut through the part.

```python
# 1. Sketch thin rectangle on the face plane
create_sketch_rectangle(
    documentId=doc_id,
    workspaceId=ws_id,
    elementId=elem_id,
    corner1=[-0.8, 0.39],   # x, z on Front plane
    corner2=[0.8, 0.41],    # x, z on Front plane
    name="KH1",
    plane="Front"
)

# 2. Extrude-remove with SHALLOW depth (0.02" = ~0.5mm)
create_extrude(
    documentId=doc_id,
    workspaceId=ws_id,
    elementId=elem_id,
    sketchFeatureId="<FEATURE_ID_FROM_STEP_1>",
    depth=0.02,               # SHALLOW — surface etch only
    operationType="REMOVE",
    name="KH1cut"
)
```

**Result**: A 0.02" deep indentation on the surface. Does not compromise wall integrity.

### Pattern B: Opposite-Face Etching
When you need grooves on the face **opposite** to the sketch plane's default direction.

```python
# Etch BACK face using Front plane sketch
create_extrude(
    sketchFeatureId="KBH1",
    depth=0.02,
    operationType="REMOVE",
    oppositeDirection=True,   # ← FLIPS direction to etch back face
    name="KBH1cut"
)
```

| Sketch Plane | Default Etches | `oppositeDirection=true` Etches |
|-------------|---------------|--------------------------------|
| Front (JCC) | Front face (Y+) | Back face (Y−) |
| Right (JEC) | Right face (X+) | Left face (X−) |
| Top (JDC) | Top face (Z+) | Bottom face (Z−) |

### Pattern C: Through-Cut (Window, Door Opening)
Use this for openings that must pass completely through the body.

```python
create_extrude(
    sketchFeatureId="WindowSketch",
    depth=2.0,                # > part thickness to ensure through-cut
    operationType="REMOVE",
    name="WindowCut"
)
```

### Pattern D: Cylinder from Circle Sketch
```python
create_sketch_circle(
    documentId=doc_id,
    workspaceId=ws_id,
    elementId=elem_id,
    radius=0.5,               # radius in inches
    plane="Top"
)

create_extrude(
    sketchFeatureId="<circle_sketch_id>",
    depth=2.0,                # height in Z
    operationType="NEW",
    name="TowerExtrude"
)
```

---

## Phase 3: Feature Patterns & Workarounds

### ❌ `create_linear_pattern` — Unreliable
**Problem**: Frequently enters ERROR state when patterning extrude-remove features.

**Workaround**: Create individual sketch+extrude pairs for each repetition.

```python
# Instead of patterning 13 horizontal grooves:
# Create 13 sketches + 13 extrudes individually
# Yes, it's verbose. Yes, it's more reliable.
```

### ❌ `get_edges` / `find_edges_by_feature` — Broken
**Problem**: Registered in `list_tools` but have **no handlers** in `_handle_tool_call`. Return "Unknown tool".

**Impact**: Cannot query edge IDs → cannot use `create_fillet` or `create_chamfer`.

**Workaround**: None programmatically. Add fillets/chamfers manually in Onshape UI after export, or implement the missing handlers in `server.py`.

### ❌ Edge Query Tool Implementation Gap
To fix this in the codebase, add handlers in `onshape_mcp/server.py` around line ~2252:

```python
elif name == "get_edges":
    result = await edge_manager.get_edges(...)
elif name == "find_edges_by_feature":
    result = await edge_manager.find_edges_by_feature(...)
```

### ⚠️ Batch Assembly Instance Creation — Unreliable
**Problem**: Adding multiple `add_assembly_instance` calls in parallel often silently fails (only 5/10 succeed).

**Workaround**: Add instances **one at a time** in a loop.

```python
# Good — sequential
for part in parts:
    await add_assembly_instance(...)

# Bad — parallel batch
await asyncio.gather(*[add_assembly_instance(...) for part in parts])
```

### ⚠️ Cylindrical Parts — Hard to Mate
**Problem**: Cylinders have no planar side faces for `create_fastened_mate`.

**Solutions**:
1. Redesign as square/hexagonal prisms
2. Use `create_mate_connector` on curved faces (complex)
3. Position with `transform_instance` / `set_instance_position` instead of mating

---

## Phase 4: Assembly Positioning

### Coordinate System Reminders
- **Z is UP** in Onshape
- `rotateZ` rotates around vertical axis (perfect for orienting walls)
- `transform_instance` is **relative** to current position
- All instances initially share the same origin as the first (grounded) instance

### Courtyard Layout (Our Design)
```
        Back Wall (rotateZ=180°)
    Tower BL -------- -------- Tower BR
      |                           |
Left Wall   |       KEEP        |  Right Wall
(rotateZ=90°)|    (center)      | (rotateZ=270°)
      |                           |
    Tower FL -- Gatehouse -- Tower FR
        Front Wall (rotateZ=0°)
```

### Positioning Formula
For a square courtyard with outer dimension `D` and module dimensions:
- **Towers**: at corners `(±D/2, ±D/2, 0)`
- **Walls**: at midpoints, rotated 90° intervals
- **Gatehouse**: at front midpoint, offset outward by its depth
- **Keep**: at center `(0, 0, 0)`

### Same-Direction Face Mating Rule
When creating `create_fastened_mate`, use faces with **same outward normal** + `offsetZ` to bridge gaps. Anti-parallel face normals cause 180° solver flips.

---

## Phase 5: Export & Validation

### STL Export Workflow
```python
# 1. Initiate export
result = export_part_studio(
    documentId=doc_id,
    workspaceId=ws_id,
    elementId=elem_id,
    format="STL"
)
# Returns: translationId

# 2. Poll until done
translation_id = result["translationId"]
status = get_translation_status(translationId=translation_id)
# State: ACTIVE → DONE (or FAILED)
```

### Validation Checklist
- [ ] `check_assembly_interference` returns "No overlaps"
- [ ] `get_assembly_positions` shows expected bounds for all instances
- [ ] All Part Studio feature trees show **zero ERROR features**
- [ ] STL exports complete successfully for all modules + assembly
- [ ] Bounding boxes fit within print bed (verify `get_bounding_box`)

### Broken Analysis Tools
| Tool | Error | Workaround |
|------|-------|-----------|
| `dfm_check` | `'NoneType' object has no attribute 'get'` | Manual DFM review |
| `get_bom` | `'str' object has no attribute 'get'` | Manual BOM |
| `get_part_metadata` | Same attribute errors | Use `get_bounding_box` instead |

---

## Phase 6: Code Changes Made During This Project

### 1. Added `oppositeDirection` to `create_extrude`
**Files modified**:
- `onshape_mcp/builders/extrude.py` — added `opposite_direction` parameter to `ExtrudeBuilder`
- `onshape_mcp/server.py` — added `oppositeDirection` to tool schema and handler

**Usage**:
```python
create_extrude(
    sketchFeatureId="...",
    depth=0.02,
    operationType="REMOVE",
    oppositeDirection=True   # new parameter
)
```

### 2. Verified Test Suite
All 571 tests pass after changes.

```bash
.venv/bin/python -m pytest tests/ -x -q --tb=short
```

---

## Troubleshooting Guide

### "ERROR state on extrude"
**Causes**:
1. Sketch profile extends outside the target body bounds
2. `operationType="REMOVE"` but sketch doesn't intersect any body
3. Depth is too shallow to register as a cut

**Fixes**:
- Verify sketch coordinates are within body bounds
- For surface etches, ensure `depth > 0` and sketch overlaps body
- Try `operationType="NEW"` first to see if sketch is valid

### "Unknown tool" error
**Cause**: Tool is registered in `list_tools` but missing handler in `_handle_tool_call`.

**Fix**: Add `elif name == "tool_name":` branch in `server.py` around line 2252.

### "409 Conflict" on document creation
**Cause**: `isPublic=false` on free account.

**Fix**: Always pass `isPublic=true`.

### "404 Not Found" on variable table
**Cause**: Free/public accounts don't have variable table write access.

**Fix**: Hardcode dimensions. Use consistent values and document them.

### Assembly instances missing after batch creation
**Cause**: Race condition in parallel `add_assembly_instance` calls.

**Fix**: Create instances sequentially, one at a time.

---

## Design Decisions Log

### Why Shallow Etch (0.02") Instead of Through-Cut?
- **Structural integrity**: Through-cuts weaken walls, especially on thin modules (Wall = 4mm thick)
- **Printability**: Shallow grooves print reliably; through-slots on thin walls may deform
- **Aesthetics**: 0.5mm deep grooves are visible and cast shadows without being holes
- **Scalability**: Pattern works on all face thicknesses without recalculating depth

### Why Sparse Grooves on Side Faces (3H+3V vs 13H+5V)?
- **Visual balance**: Front/back faces are the primary viewing angles; side faces are secondary
- **Feature count**: More features = slower regeneration in Onshape
- **Pattern rhythm**: 3 horizontal lines at ~0.8" spacing creates visual subdivision without clutter

### Why Cylindrical Towers?
- **Authenticity**: Round towers are historically accurate for medieval castles
- **Trade-off**: Harder to mate in assembly, but visually distinctive
- **Future improvement**: Could add square mating blocks as hidden internal geometry

---

## Recommended Next Steps for Future Projects

### Immediate Improvements
1. **Implement missing edge query handlers** in `server.py` to enable `create_fillet`/`create_chamfer`
2. **Fix `dfm_check` and `get_bom`** attribute errors (likely `.get()` called on wrong type)
3. **Add `oppositeDirection` support** to `create_thicken` and `create_revolve` for consistency

### Feature Additions
4. **Add crenellations** to Wall and Keep tops using `execute_featurescript`
5. **Add stepped roofs** to towers (requires offset plane or FeatureScript)
6. **Add base plates** to all modules for print bed adhesion
7. **Apply 4-face brick pattern to Gatehouse** for consistency with Keep

### Code Improvements
8. **Add `create_sketch_on_face` tool** for geometry-referenced sketch planes (see `SKETCH_PLANE_REFERENCE_GUIDE.md`)
9. **Implement `create_linear_pattern` reliability fix** or add `create_array` alternative
10. **Add batch retry logic** for `add_assembly_instance`

---

## Appendix: Full Keep Feature Inventory

| # | Feature | Type | State | Notes |
|---|---------|------|-------|-------|
| 1 | Keep Base | newSketch | OK | 1.8"×1.8" rectangle on Top plane |
| 2 | Keep Extrude | extrude | OK | Base block, 2.8" tall |
| 3 | KeepDoor | newSketch | OK | Door outline on Front plane |
| 4-21 | KH1-KH13, KV1-KV5 | newSketch | OK | Front face groove sketches |
| 22 | KeepDoorCut | extrude | OK | Through-door opening |
| 23-40 | KH1cut-KV5cut | extrude | OK | **Front face shallow etches** |
| 41-46 | KRH1-KRH3, KRV1-KRV3 | newSketch | OK | Right face groove sketches |
| 47-52 | KRH1cut-KRV3cut | extrude | OK | **Right face shallow etches** |
| 53-71 | KBH1-KBH13, KBV1-KBV5 | newSketch | OK | Back face groove sketches |
| 72-88 | KBH1cut-KBV5cut | extrude | OK | **Back face shallow etches** (oppositeDirection) |
| 89-94 | KLH1-KLH3, KLV1-KLV3 | newSketch | OK | Left face groove sketches |
| 95-100 | KLH1cut-KLV3cut | extrude | OK | **Left face shallow etches** (oppositeDirection) |

**Total**: 100 features, 0 errors, 0 suppressed.
