# Stallion-Inspired Airframe Design

> **Document**: Stallion-Inspired Airframe
> **Document ID**: `d3fcfb4fb6f282026b47dd92`
> **Workspace ID**: `978e11f74b1a7c5d56423d23`
> **Part Studio ID**: `22f4379ecbac33752ed13f15`
> **Created**: 2026-05-21

---

## Design Overview

A 3D printable fixed-wing UAV airframe inspired by the **Flightory Stallion** configuration:
- Twin tractor motors
- High wing layout
- Conventional tail (stabilizer + fin)
- Flat-plate construction optimized for FDM printing

> **Note**: This is a simplified interpretation designed within Onshape MCP tool constraints. The original Stallion uses tapered wings with Eppler E205 airfoil, carbon fiber spars, and LW-PLA construction. This version uses flat plates for ease of modeling and printing.

## Design Decisions

| Simplification | Rationale |
|---------------|-----------|
| **Flat-plate wing** (no airfoil) | MCP tools don't support loft/sweep for airfoil shapes |
| **Rectangular wing** (no taper) | Trapezoids require multi-line sketches; rectangles are reliable |
| **Conventional tail** (vs V-tail) | Angled planes not available; vertical/horizontal plates print flat |
| **0.125" (3.2mm) thickness** | Standard plate thickness, 8× 0.4mm nozzle layers |
| **Kit-sheet layout** | All parts flat on build plate for one-piece printing |

## Dimensions

| Parameter | Value | Notes |
|-----------|-------|-------|
| **Wingspan** | 28" (711 mm) | 13" each wing + 2" fuselage |
| **Fuselage length** | 10" (254 mm) | Body + rounded nose |
| **Fuselage width** | 2" (51 mm) | Box section |
| **Wing chord** | 5" (127 mm) | Constant chord, flat plate |
| **Stabilizer span** | 6" (152 mm) | Horizontal tail |
| **Fin height** | 3" (76 mm) | Vertical tail |
| **Thickness (all parts)** | 0.125" (3.2 mm) | Solid print recommended |
| **Spar hole diameter** | 0.4" (10 mm) | Fits 10mm carbon tube |
| **Motor mount hole** | 0.3" (7.6 mm) | Motor shaft clearance |

## Parts (7 Bodies)

| # | Part | Dimensions | Features |
|---|------|-----------|----------|
| 1 | **Fuselage** | 2"×10" body + 1" radius nose | Rounded nose, wire routing channel |
| 2 | **Left Wing** | 13"×5" | 0.4" spar hole at 30% chord |
| 3 | **Right Wing** | 13"×5" | 0.4" spar hole at 30% chord |
| 4 | **Stabilizer** | 6"×2" | Flat plate horizontal tail |
| 5 | **Fin** | 2"×3" | Flat plate vertical tail |
| 6 | **Motor Mount Left** | 1"×1" | 0.3" motor hole |
| 7 | **Motor Mount Right** | 1"×1" | 0.3" motor hole |

## Feature Tree (25 Features)

All features OK:
- 11 sketches (rectangles + circles)
- 9 extrudes (NEW/ADD)
- 4 extrude-removes (holes)
- 1 bridge extrude (fuselage merge)

## Print Settings

**Recommended for all parts:**
- **Material**: PETG or LW-PLA
- **Layer height**: 0.2 mm
- **Wall count**: 3+ (≥1.2 mm walls)
- **Infill**: 100% solid (parts are thin; infill not needed)
- **Orientation**: Flat on bed (as designed)
- **Supports**: None needed

**Original Stallion specs for reference:**
- LW-PLA for wing and tail (lightweight)
- PETG for motor mounts and fuselage (strong)
- 3% cubic subdivision infill for wings
- 20% cubic infill for fuselage and booms
- 100% infill for motor mounts

## Assembly

1. **Install spars**: Insert 10mm carbon tubes through wing spar holes
2. **Glue wings**: CA glue wing roots to fuselage sides
3. **Attach tail**: Glue stabilizer to fuselage rear (bottom), fin on top
4. **Mount motors**: Bolt motors to motor mount plates, glue mounts to wing leading edge
5. **Install servos**: Cut servo pockets in wing trailing edge (post-print)
6. **Wire routing**: Run servo and motor wires through fuselage center channel

## Electronics (Original Stallion Reference)

| Component | Recommendation |
|-----------|---------------|
| Motors | T-Motor F60 1750KV or F90 1300KV |
| Props | 7×4 / 7×5 / 7×6 (one CW, one CCW) |
| ESCs | 2× 30-40A BLHeli_S |
| Flight Controller | SpeedyBee F405 Wing or ArduPilot-compatible |
| Servos | 2× 9g metal gear (for ailerons/elevator) |
| Battery | 4S LiPo or Li-Ion |
| Receiver | ELRS or similar |

## Future Improvements

- [ ] Add aileron hinge lines to wing trailing edge
- [ ] Add elevator hinge line to stabilizer
- [ ] Add rudder hinge line to fin
- [ ] Design a detachable nose module (payload bay)
- [ ] Add landing gear mounts
- [ ] Design winglets for tip sections
- [ ] Add navigation light mounts
- [ ] Create true airfoil wing (requires loft/sweep capabilities)
- [ ] Add carbon spar channels to fuselage
- [ ] Design motor cowlings / fairings

## Comparison to Flightory Stallion

| Parameter | Original Stallion | This Design |
|-----------|------------------|-------------|
| Wingspan | 1340 mm | 711 mm (scaled) |
| Airfoil | Eppler E205 | Flat plate |
| Wing shape | Tapered | Rectangular |
| Tail | V-tail | Conventional |
| Construction | Carbon spar + LW-PLA skin | Flat plate + spar holes |
| Motors | Twin tractor | Twin tractor |
| AUW | 1500–3000g | Estimated 800–1500g |

## Files Exported

- `Stallion-Inspired_Airframe.stl` — All 7 parts in one file (kit sheet layout)

> **Note**: Some slicers (Cura, PrusaSlicer, Bambu Studio) can separate connected bodies in a single STL into individual parts for printing. If your slicer doesn't support this, you may need to export each body individually from Onshape.
