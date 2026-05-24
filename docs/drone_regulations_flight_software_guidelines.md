# Drone Regulations & Flight Software Guidelines

> **Research Date**: 2026-05-21
> **Scope**: UAS/drone regulations (FAA, EASA), flight software certification standards, cybersecurity, and software architecture best practices
> **Sources**: FAA, EASA, RTCA, ASTM, ANSI UASSC, Wind River, LDRA, academic research

---

## Table of Contents

1. [FAA UAS Regulations (United States)](#1-faa-uas-regulations-united-states)
2. [EASA UAS Regulations (European Union)](#2-easa-uas-regulations-european-union)
3. [Flight Software Certification Standards](#3-flight-software-certification-standards)
4. [UAS Software Architecture Patterns](#4-uas-software-architecture-patterns)
5. [Cybersecurity & Data Protection](#5-cybersecurity--data-protection)
6. [UTM & Remote ID Standards](#6-utm--remote-id-standards)
7. [Software Development Best Practices for Drones](#7-software-development-best-practices-for-drones)
8. [Compliance Checklists](#8-compliance-checklists)
9. [Key References](#9-key-references)

---

## 1. FAA UAS Regulations (United States)

### Current Regulatory Framework

| Regulation | Scope | Status |
|-----------|-------|--------|
| **14 CFR Part 89** | Remote ID requirements | Active — enforced since March 2024 |
| **14 CFR Part 107** | Small UAS (under 55 lbs) commercial operations | Active — includes night flight and operations over people (2021 amendments) |
| **14 CFR Part 108** | BVLOS operations, highly automated UAS | Proposed — NPRM published August 2025; final rule expected spring 2026 |
| **14 CFR Part 146** | Automated Data Service Providers (ADSPs) for UTM | Proposed — alongside Part 108 |

### Part 107 — Current Commercial Rules (2026)

**Registration Requirements:**
- Drones over 0.55 lbs (250g) must be registered via FAADroneZone
- Registration fee: $5 per drone, valid for 3 years
- Registration number must be visibly displayed on the aircraft

**Operational Limitations:**
| Parameter | Limit | Waiver Required? |
|-----------|-------|-----------------|
| Altitude | 400 ft AGL | Yes, for higher altitudes |
| Speed | 100 mph (87 knots) | No |
| Visual Line of Sight (VLOS) | Required at all times | Yes — BVLOS waiver |
| Operations over people | Allowed with Category 1–4 drones | No, if compliant |
| Night operations | Allowed with anti-collision lighting | No |
| Airspace | Class G allowed; Class B/C/D/E via LAANC | Yes, for controlled airspace |

**Remote Pilot Requirements:**
- Must hold FAA Remote Pilot Certificate (pass aeronautical knowledge test)
- Must complete recurrent training (now includes emergency procedures, maintenance, Remote ID)
- Must be at least 16 years old

**Remote ID Compliance (14 CFR Part 89):**

All drones over 0.55 lbs must comply with Remote ID:

| Method | Description | Limitations |
|--------|-------------|-------------|
| **Standard Remote ID** | Built-in broadcast capability | None |
| **Broadcast Module** | External module attached to drone | VLOS only |
| **FRIA** | Fly in FAA-Recognized Identification Area | Must be community-based or educational |

Remote ID broadcasts: aircraft ID, location, altitude, control station location, timestamp.

> **Note**: Only FAA and law enforcement can correlate Remote ID with registration details. Personal information is not broadcast.

### Part 108 — BVLOS Framework (Proposed, Expected 2026)

Part 108 represents the most significant regulatory change for drones in the US:

**Key Features:**
- **Risk-based framework** for UAS up to 1,320 lbs (including payload)
- Replaces individual BVLOS waivers with **operational permits/certificates**
- New operator roles: **Operations Supervisor** and **Flight Coordinator**
- Manufacturer declarations of compliance (similar to Remote ID)
- Detect-and-avoid (DAA) performance standards
- Pre-designated launch sites and physical security requirements

**Timeline:**
- August 2025: NPRM published
- EO 14307 (June 2025): Mandated finalization within 240 days
- January 2026: Comment period reopened
- **Expected final rule**: Spring 2026
- **Implementation**: 6–12 months after finalization

### Part 107 Waivers

Common waiver types (until Part 108 replaces BVLOS waivers):
- BVLOS operations
- Operations over people (for non-compliant drones)
- Operations in restricted airspace
- Visual observer deviations

Successful waiver applications require: safety case, SOPs, risk assessment, training documentation, technical mitigations.

---

## 2. EASA UAS Regulations (European Union)

### Three-Category Risk-Based Framework

EASA regulations (EU 2019/947 and 2019/945) classify operations by risk:

| Category | Risk Level | Authorization Required | Typical Use Cases |
|----------|-----------|----------------------|-------------------|
| **Open** | Low | None (self-declared) | Recreation, basic commercial photography |
| **Specific** | Medium | Operational authorization | BVLOS, urban ops, heavy drones |
| **Certified** | High | Full type certification | Passenger transport, air taxis, heavy cargo |

### Open Category Subcategories

| Subcategory | Drone Class | Distance from People | Max Weight | Pilot Certificate |
|-------------|-------------|---------------------|------------|-------------------|
| **A1** | C0, C1 | Can fly over | < 250g or C0/C1 | A1/A3 online |
| **A2** | C2 | Near (5–30m) | < 4kg | A2 (theory + practical) |
| **A3** | C3, C4, privately built | Far (>150m from residential) | < 25kg | A1/A3 online |

**Open Category Universal Rules:**
- Maximum altitude: 120m AGL
- VLOS required
- No flying over crowds
- No dropping dangerous materials
- No autonomous operations (pilot must be in control)

### Specific Category Pathways

| Pathway | Process | Best For |
|---------|---------|----------|
| **STS (Standard Scenario)** | Submit declaration | Common ops (STS-01: VLOS urban; STS-02: BVLOS rural) |
| **PDRA** | Use pre-defined risk assessment | Slightly complex ops with known risk profiles |
| **SORA (full)** | Full risk assessment + authorization | Complex/commercial BVLOS, urban, heavy missions |

**SORA (Specific Operations Risk Assessment):**
- Evaluates: air risk, ground risk, operational environment, human factors
- Assigns SAIL (Specific Assurance and Integrity Level) score
- Higher SAIL = more rigorous safety requirements
- Links to pilot competency requirements

### Certified Category

Requires:
- **Type certificate** for the UAS (like manned aircraft)
- **Operator certification** (air operator approval)
- **Pilot license** (remote or onboard)
- Full airworthiness compliance

Applies to: passenger transport, dangerous goods, operations over crowds with large aircraft.

### U-Space (Urban Air Mobility)

U-Space is Europe's managed low-altitude airspace system:

**Requirements in U-Space airspace:**
- Network Remote ID capability
- Continuous connectivity to U-space service providers
- Strategic deconfliction with other aircraft
- Integration with UTM/ATM systems

**Phased implementation:**
- U-space Regulation (EU) 2021/664 in effect since January 2023
- Geographical zones designated by member states
- Mandatory for scalable urban and BVLOS operations

### Remote ID in Europe

| Category | Remote ID Requirement |
|----------|----------------------|
| Open (C1–C4) | Direct Remote ID mandatory from Jan 2023 |
| Open (legacy) | Network Remote ID optional |
| Specific (<120m) | One type of Remote ID mandatory since Dec 2021 |
| Specific (>120m) | Network Remote ID required |

**Standards**: EU ASD-STAN DIN EN 4709-002, ASTM F3411-22a

---

## 3. Flight Software Certification Standards

### DO-178C — Software Considerations in Airborne Systems

DO-178C (with ED-12C) is the primary standard for certifying airborne software, used by FAA, EASA, and Transport Canada.

**Development Assurance Levels (DALs):**

| DAL | Failure Condition | Impact | Example Systems |
|-----|------------------|--------|----------------|
| **A** | Catastrophic | Loss of aircraft, fatalities | Flight control, autoland |
| **B** | Hazardous | Serious injury, major damage | Auto-throttle, TCAS |
| **C** | Major | Injury, aircraft damage | Fuel management, cabin pressurization |
| **D** | Minor | Minor injuries, minor damage | Entertainment, non-essential displays |
| **E** | No effect | No safety impact | Passenger convenience apps |

**Key DO-178C Processes:**

1. **Planning**: PSAC, SDP, SVP, SCMP, SQAP
2. **Development**: Requirements → Design → Code → Integration
3. **Verification**: Reviews, testing, analysis, structural coverage
4. **Configuration Management**: Change control, baselines
5. **Quality Assurance**: Process audits, conformity reviews
6. **Certification Liaison**: SOI audits with FAA DERs / EASA SMEs

**Stages of Involvement (SOI) Reviews:**

| SOI | Timing | Focus |
|-----|--------|-------|
| **SOI #1** | Planning complete | Review plans and standards |
| **SOI #2** | Development complete | Review requirements, design, code |
| **SOI #3** | Verification complete | Review test procedures, results, coverage |
| **SOI #4** | Final submission | Review SAS, all evidence |

### DO-178C Supplementary Standards

| Standard | Purpose | When to Use |
|----------|---------|-------------|
| **DO-330** | Tool qualification | When using automated tools for verification |
| **DO-331** | Model-Based Development (MBD) | When using Simulink, SCADE, or similar |
| **DO-332** | Object-Oriented Technology | When using C++, Java, or OO methods |
| **DO-333** | Formal Methods | When using theorem proving, model checking |
| **DO-278A** | Ground-based CNS/ATM software | For air traffic management systems |
| **DO-200B** | Aeronautical data processing | For navigation databases |

### DO-178C for Drones / UAS

While DO-178C was designed for manned aviation, it is increasingly applied to:
- Type-certified drones (Certified category under EASA)
- Safety-critical drone subsystems (flight control, detect-and-avoid)
- Ground control station software

**Key challenges for UAS:**
- Rapid iteration cycles conflict with DO-178C's formal process
- Cost of certification may exceed cost of small drone
- Many drone operations (Open/Specific) don't require full certification
- **Mitigation**: Use DAL E or D for non-critical functions; apply DO-178C only to flight-critical components

### Related Standards

| Standard | Focus |
|----------|-------|
| **DO-254** | Complex electronic hardware certification |
| **ARP4754A** | Development of civil aircraft and systems |
| **ARP4761** | Safety assessment process |
| **A(M)C 20-193** | Multi-core processor usage in safety-critical software |
| **CAST-32A** | Position paper on multi-core processors (deprecated; use A(M)C 20-193) |

---

## 4. UAS Software Architecture Patterns

### The Dual-Computer Architecture

Modern autonomous drones typically use two computing tiers:

```
┌─────────────────────────────────────────────────────────┐
│  COMPANION COMPUTER (Linux, ROS 2, AI/ML)               │
│  - Perception (vision, LiDAR, SLAM)                      │
│  - Mission planning, path planning                       │
│  - High-level autonomy, object detection                 │
│  - UTM/Remote ID, telemetry streaming                    │
│  - Non-deterministic, ~10–30 Hz control loop             │
└──────────────┬──────────────────────────────────────────┘
               │ MAVLink / MicroXRCE-DDS / Protocol Buffers
               ▼
┌─────────────────────────────────────────────────────────┐
│  FLIGHT CONTROLLER (Pixhawk, real-time OS, PX4/ArduPilot)│
│  - Attitude/rate control (inner loop)                    │
│  - Position/velocity control (outer loop)                │
│  - Safety-critical: failsafe, geofence, DAA              │
│  - Deterministic, 400–1000 Hz control loop               │
│  - Hard real-time constraints                            │
└─────────────────────────────────────────────────────────┘
```

**Key Principle**: The flight controller is the "safety envelope guardian." Companion computer provides intelligence; flight controller ensures safety.

### PX4 vs ArduPilot

| Feature | PX4 | ArduPilot |
|---------|-----|-----------|
| **Architecture** | Modular, publish-subscribe | Monolithic, traditional loop |
| **RTOS** | NuttX (POSIX-compliant) | ChibiOS/RTOS |
| **ROS 2 Integration** | Native via MicroXRCE-DDS | Via MAVROS |
| **SITL Simulation** | Gazebo, jMAVSim, AirSim | SITL, RealFlight |
| **Strengths** | Research, advanced autonomy, multi-platform | Mature, extensive vehicle support, large community |
| **Typical Use** | Research, commercial autonomy, complex missions | Mapping, agriculture, traditional applications |

### Hybrid Safety-Critical Architecture (F' + ROS 2)

For aerospace-grade UAS applications, a hybrid approach separates certified and non-certified components:

```
┌─────────────────────────────────────────┐
│  ROS 2 Domain (Non-Certified)           │
│  - Perception nodes                      │
│  - AI/ML inference                       │
│  - Mission planning                      │
│  - DDS-based pub/sub                     │
└────────────┬────────────────────────────┘
             │ Protocol Buffers Bridge
             ▼
┌─────────────────────────────────────────┐
│  F' Domain (Certifiable)                │
│  - Deterministic task scheduling         │
│  - Static memory allocation              │
│  - Health monitoring                     │
│  - Flight-critical control               │
└────────────┬────────────────────────────┘
             │ MAVLink
             ▼
┌─────────────────────────────────────────┐
│  PX4/ArduPilot Flight Controller        │
│  - Low-level control                     │
│  - Failsafe execution                    │
└─────────────────────────────────────────┘
```

> **Benefit**: Enables independent V&V of safety-critical components while maintaining system integration flexibility.

### Flight Mode Hierarchy

| Mode | Control Variable | Autonomy Level | Safety Priority |
|------|-----------------|----------------|-----------------|
| **Manual/Acro** | Rate (ω) | Lowest | Pilot has full control |
| **Stabilized/Attitude** | Attitude (θ) | Low | Auto-leveling |
| **Position/Hold** | Position (x) | Medium | GPS/vision-based hold |
| **Mission/Auto** | Waypoints ({x}) | High | Pre-programmed trajectory |
| **Offboard** | External setpoints | Highest | Companion computer control |
| **RTL (Return to Launch)** | Emergency | — | Autonomous return |
| **Land** | Emergency | — | Controlled descent |

### Offboard Control Safety Pattern

```python
# Pseudocode: Safe offboard velocity control
arm(); set_mode("OFFBOARD")
rate = 30  # Hz heartbeat

while mission_active:
    v = planner.velocity()          # AI-generated velocity
    v = limit(v, vmax_xy, vmax_z)   # Policy caps
    send_setpoint(v)                # NED velocity + yaw
    send_heartbeat()                # Proves liveness
    
    if health.link_margin < L or health.ekf_conf < C:
        send_setpoint(0)
        request_hover()             # Graceful degrade
    
    if health.critical:
        request_rtl()               # Return to launch
```

**Safety Rules:**
1. **Heartbeat mandatory**: Flight controller reverts to safe mode if companion heartbeat stops
2. **Setpoint limits**: Clamp all commands to physically safe ranges
3. **EKF confidence gating**: Don't accept offboard commands if state estimator is uncertain
4. **Geofence hierarchy**: Flight controller enforces; companion suggests
5. **Failsafe cascade**: Hold → RTL → Land → Parachute (if equipped)

---

## 5. Cybersecurity & Data Protection

### UAS Cybersecurity Threats

| Threat Vector | Description | Mitigation |
|--------------|-------------|------------|
| **C2 link interception** | Hijacking command/control channel | Encrypted links, frequency hopping |
| **GPS spoofing** | False position signals | Multi-GNSS, IMU backup, anti-spoofing |
| **Remote ID forgery** | Fake identification broadcasts | Digital signatures (ASTM F3411 optional auth) |
| **DoS attacks** | Jamming or flooding | Redundant links, resilient protocols |
| **Software injection** | Malicious firmware/software updates | Signed updates, secure boot |
| **Data exfiltration** | Unauthorized access to sensor data | End-to-end encryption, access controls |

### Key Cybersecurity Standards

| Standard | Scope |
|----------|-------|
| **FAA PS-AIR-21.16.02 Rev.2** | Special conditions for cybersecurity |
| **ISO/IEC 27001** | Information security management |
| **FIPS 140-2 / 140-3** | Cryptographic module validation |
| **ANSI/CTA-2088.1** | Small UAS cybersecurity standard |
| **ICAO Global Aviation Trust Framework** | PKI-based global aviation security |
| **IEEE 1609.2** | Cryptographic credential and security services |

### Encryption Requirements

| Data Type | Minimum Standard |
|-----------|-----------------|
| C2 link (command/control) | AES-256, end-to-end encrypted |
| Telemetry | AES-256 or equivalent |
| Remote ID broadcast | Optional digital signature (ASTM F3411) |
| Firmware updates | Signed with hardware-backed keys |
| Video stream | Encrypted, separate QoS from C2 |

### Remote ID Authentication

ASTM F3411-22a defines an optional authentication mechanism:
- Digital signatures on broadcast messages
- Observer verification via Broadcast Authentication Verifier Service
- Requires internet connectivity for verification
- **Limitation**: Current regulations don't mandate authentication
- **Emerging**: IETF DRIP (RFC 9434, RFC 9575) for secure, stateless Remote ID

### Privacy Considerations

| Data Element | Privacy Risk | Mitigation |
|-------------|-------------|------------|
| Operator location | PII exposure | Encrypt operator location in System Message (IETF draft) |
| UAS serial number | Tracking | USS-mediated lookup; not broadcast directly |
| Flight paths | Pattern of life | Data retention limits; authorized access only |
| Sensor imagery | Unauthorized surveillance | Geofence restrictions; operational protocols |

---

## 6. UTM & Remote ID Standards

### ASTM UAS Standards

| Standard | Title | Purpose |
|----------|-------|---------|
| **F3411-22a** | Remote ID and Tracking | Broadcast/network Remote ID messages |
| **F3586-22** | Remote ID Means of Compliance | FAA-accepted compliance to Part 89 |
| **F3548** | UTM USS Interoperability | Communication between UTM service providers |
| **F3623** | Surveillance Supplemental Data Service Providers | Aircraft track info for DAA |
| **F3673** | Weather Information Providers | Weather data for xTM/UTM |

### Remote ID Message Types (ASTM F3411)

| Message | Content |
|---------|---------|
| **Basic ID (0x0/0x1)** | UAS ID, type, UA type |
| **Location (0x2)** | Latitude, longitude, altitude, speed, heading |
| **Auth (0x5)** | Authentication data (optional digital signature) |
| **Self-ID (0x3)** | Free-text description (e.g., "Emergency") |
| **System (0x4)** | Operator location, timestamp |
| **Message Pack** | Packed multiple messages |

### UAS Traffic Management (UTM) Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   UAS #1    │◄───►│     USS     │◄───►│   Other     │
│  (Operator) │     │  (Provider) │     │    USS      │
└─────────────┘     └──────┬──────┘     └─────────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
         ┌────────┐  ┌────────┐  ┌────────┐
         │ Remote │  │   SDSP │  │ Weather│
         │   ID   │  │(Surv.) │  │   WIP  │
         └────────┘  └────────┘  └────────┘
```

**UTM Services:**
- **Strategic deconfliction**: Pre-flight route coordination
- **Conformance monitoring**: Real-time adherence check
- **Remote ID**: Broadcast and network identification
- **Geofencing**: Dynamic airspace restrictions
- **Weather**: Micro-weather for low altitude

---

## 7. Software Development Best Practices for Drones

### Development Lifecycle

```
Requirements → Architecture → Design → Code → Test → Integrate → Validate → Deploy
     ▲                                                                                │
     └──────────────────────────── Feedback Loop ─────────────────────────────────────┘
```

### Safety-Critical Coding Practices

1. **Static analysis**: Use tools like LDRA, Polyspace, or SonarQube
2. **Coding standards**: MISRA C/C++, JSF AV C++, CERT C
3. **Structural coverage**: Achieve required MC/DC coverage per DAL
   - DAL A: MC/DC (Modified Condition/Decision Coverage)
   - DAL B: Decision coverage
   - DAL C: Statement coverage
4. **Defensive programming**: Bounds checking, null checks, timeout handling
5. **Deterministic behavior**: Avoid dynamic memory allocation in real-time loops
6. **Version control**: All artifacts under CM; traceability from req to test

### Testing Strategy

| Test Level | Purpose | Tools |
|-----------|---------|-------|
| **Unit test** | Function-level correctness | Google Test, Unity, CppUTest |
| **HIL (Hardware-in-Loop)** | Test flight controller with simulated sensors | SITL, HILT, Gazebo |
| **SIL (Software-in-Loop)** | Test software without hardware | PX4 SITL, jMAVSim |
| **Integration test** | Component interactions | ROS 2 launch tests |
| **Flight test** | Real-world validation | Instrumented test flights |

### Simulation Best Practices

1. **Realistic sensor models**: Match camera FOV, distortion, rolling shutter, IMU noise
2. **Replay field logs**: Feed real flight data into simulation for regression testing
3. **CI integration**: Run SITL + ROS 2 graph in continuous integration
4. **Fail injection**: Test GPS loss, communication failure, low battery in simulation

### Real-Time Performance

| Metric | Typical Requirement | Measurement |
|--------|---------------------|-------------|
| **Control loop rate** | 400–1000 Hz (inner loop) | Flight controller loop time |
| **Position control** | 20–50 Hz | Offboard setpoint update |
| **Vision pipeline** | 20–30 Hz | Camera → inference → command |
| **Latency budget** | < 50 ms (control), < 150 ms (planning) | End-to-end timing |
| **Jitter** | < 5% of period | Standard deviation of loop times |

### Time Synchronization

- Use hardware timestamps on camera frames
- Compensate for rolling shutter
- Synchronize all clocks via PPS, PTP, or flight-controller time sync
- Log synchronized data (vision, IMU, estimator, setpoints) for replay

---

## 8. Compliance Checklists

### FAA Part 107 Commercial Operation

- [ ] Aircraft registered (if > 0.55 lbs)
- [ ] Remote ID compliant (standard, module, or FRIA)
- [ ] Pilot holds Remote Pilot Certificate
- [ ] Current recurrent training completed
- [ ] Pre-flight inspection conducted
- [ ] Airspace authorization via LAANC (if controlled)
- [ ] Weather checked
- [ ] NOTAMs reviewed
- [ ] Insurance in place (recommended)

### EASA Open Category Operation

- [ ] Operator registered with national authority
- [ ] Drone has correct C-class marking or is legacy/privately built
- [ ] Pilot holds appropriate competency certificate (A1/A3 or A2)
- [ ] Remote ID active (where mandated)
- [ ] Flight within 120m AGL
- [ ] VLOS maintained
- [ ] Geographical zones checked
- [ ] Insurance in place (required for commercial in most EU states)

### EASA Specific Category Operation

- [ ] Operational authorization obtained (or STS declaration filed)
- [ ] SORA completed (if full assessment route)
- [ ] Operations manual documented
- [ ] Risk mitigation measures in place
- [ ] Pilot competency aligned with SAIL level
- [ ] LUC obtained (if applicable)
- [ ] Maintenance procedures defined
- [ ] Incident reporting procedures established

### Flight Software Certification (DO-178C)

- [ ] DAL determined for each software component
- [ ] PSAC, SDP, SVP, SCMP, SQAP plans written and approved
- [ ] Requirements traceable to system requirements (ARP4754A)
- [ ] Design reviews completed with documented action items
- [ ] Code reviews and static analysis passed
- [ ] Test cases cover all requirements
- [ ] Structural coverage achieved per DAL
- [ ] Tool qualification (DO-330) if applicable
- [ ] Software Accomplishment Summary (SAS) completed
- [ ] SOI #1–#4 audits passed

---

## 9. Key References

### Regulations
- FAA: 14 CFR Part 89 (Remote ID), Part 107 (Small UAS), Part 108 (BVLOS — proposed)
- EASA: EU 2019/947 (UAS operations), EU 2019/945 (UAS design), EU 2021/664 (U-space)
- FAA Reauthorization Act of 2024 (mandated BVLOS rulemaking)
- EO 14307: Unleashing Drone Dominance (June 2025)

### Standards
- RTCA DO-178C / EUROCAE ED-12C: Airborne software certification
- RTCA DO-330: Tool qualification
- RTCA DO-331: Model-Based Development supplement
- SAE ARP4754A: Development of civil aircraft and systems
- ASTM F3411-22a: Remote ID and Tracking
- ASTM F3548: UTM USS Interoperability
- ISO/IEC 27001: Information security management
- FIPS 140-2/140-3: Cryptographic module validation

### Software Frameworks
- PX4 Autopilot: https://px4.io
- ArduPilot: https://ardupilot.org
- ROS 2: https://docs.ros.org
- NASA F': https://nasa.github.io/fprime
- MAVLink: https://mavlink.io

### Research & Reports
- FAA UAS BVLOS ARC Final Report (March 2022)
- ANSI UASSC Roadmap v2 (May 2025)
- WEF Global Aviation Sustainability Outlook 2026
- NASA AACES 2050 Initiative
- IETF DRIP (RFC 9434, RFC 9575)

---

> **Document Maintainer Note**: This is a living document. Drone regulations are evolving rapidly. Part 108 (FAA) and U-space expansion (EASA) are expected to bring significant changes in 2026–2027. Review and update this document quarterly.
