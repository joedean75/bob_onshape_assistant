# Quadcopter Frame Design

> **Document**: Quadcopter Frame v1
> **Document ID**: `a0d56f78dce9c8857ad39ef6`
> **Workspace ID**: `535b0d505bd3c9ed210c19c4`
> **Part Studio ID**: `40ec79a721b53b6045ec318c`
> **Assembly ID**: `7a1ff260f75849cf8f19154e`
> **Created**: 2026-05-21

---

## Design Overview

A lightweight quadcopter frame designed with aerospace best practices:
- **Integrated X-frame** design for structural efficiency
- **Lightening holes** in each arm for weight reduction
- **Motor mount holes** at arm ends for standard brushless motors
- **Single-piece body** minimizes joints and failure points

## Dimensions

| Parameter | Value | Notes |
|-----------|-------|-------|
| **Hub size** | 2" × 2" (50.8 mm) | Central mounting area for flight controller, battery |
| **Arm length** | 5" (127 mm) from hub edge | Effective motor-to-center distance |
| **Motor-to-motor (diagonal)** | 12" (305 mm) | 305 mm class quadcopter |
| **Arm width** | 0.5" (12.7 mm) | Balances stiffness and weight |
| **Thickness** | 0.125" (3.175 mm) | Standard plate thickness for FDM printing |
| **Motor mount hole** | Ø0.5" (12.7 mm) | Fits common 22xx motor mounts |
| **Lightening hole** | Ø0.3" (7.6 mm) | Weight reduction per arm |

## Feature Tree (26 features, all OK)

| # | Feature | Type | Purpose |
|---|---------|------|---------|
| 1 | Hub | newSketch | 2"×2" central square |
| 2 | HubExtrude | extrude (NEW) | Base body, 0.125" thick |
| 3–6 | ArmFront/Right/Back/Left | newSketch | Four arm rectangles |
| 7–10 | Arm*Extrude | extrude (ADD) | Merge arms to hub |
| 11–14 | MotorMount* | newSketch (circle) | Motor mount hole sketches |
| 15–18 | MotorHole* | extrude (REMOVE) | Through-holes for motors |
| 19–22 | Lighten* | newSketch (circle) | Lightening hole sketches |
| 23–26 | LightenHole* | extrude (REMOVE) | Weight reduction holes |

## Design Principles Applied

From aerospace best practices research:

1. **Part consolidation**: Single integrated frame eliminates fasteners and joints at arm-hub connections
2. **Weight optimization**: Lightening holes reduce mass while maintaining structural integrity
3. **Stress concentration avoidance**: Circular holes (not sharp corners) for motor and lightening holes
4. **Standard dimensions**: 0.125" thickness is a common FDM print layer multiple

## Print Recommendations

- **Material**: PETG or ABS for impact resistance; Carbon fiber nylon for maximum stiffness
- **Infill**: 100% (solid) — the frame is already optimized with holes
- **Layer height**: 0.2 mm (6 layers for 1.2 mm features)
- **Orientation**: Print flat on bed (Top plane down) for maximum interlayer strength in bending
- **Perimeters**: 3+ walls for arm stiffness

## Assembly

The frame is placed in Assembly 1 as the base component. Future additions:
- Motor mounts/motors
- Flight controller stack
- Battery tray
- Landing gear
- Propeller guards

## Files Exported

- `Quadcopter_Frame_v1.stl` — Ready for 3D printing

## Future Improvements

- [ ] Add mounting holes for flight controller (30.5×30.5 mm and 20×20 mm patterns)
- [ ] Add battery strap slots
- [ ] Add wire routing channels along arms
- [ ] Add grommet holes for ESC wiring
- [ ] Design landing gear attachments
- [ ] Create separate top and bottom plates for sandwich construction
- [ ] Add fillets at arm-hub junctions for stress relief (when edge tools are available)
