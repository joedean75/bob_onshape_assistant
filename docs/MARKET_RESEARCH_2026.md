# Market Research: Productizing the Onshape AI Agent MCP Server

**Date:** 2026-05-15
**Scope:** Competitive landscape, monetization models, feature gaps, and strategic positioning

---

## Executive Summary

The CAD AI copilot market is fragmented into three tiers:
- **Consumer/Prosumer** ($10-30/mo): Adam — feature-tree editing for Onshape only
- **Enterprise** ($1,800+/yr): Leo AI — multi-CAD knowledge copilot with PLM integration
- **Free/Built-in**: Onshape AI Advisor — support chatbot, NOT design generation

**Our opportunity:** There is a clear gap for an open-source, MCP-native feature-tree editing agent that is CAD-agnostic at the protocol level. We can own the "open-source Adam" positioning while building toward multi-CAD support that competes with Leo's breadth — but at a fraction of the price and without vendor lock-in.

---

## 1. Competitive Landscape

### 1.1 Adam (adamcad.com) — Direct Competitor

| Attribute | Detail |
|-----------|--------|
| **Funding** | YC-backed, $4.1M seed |
| **Stack** | Onshape extension (iframe + OAuth app). REST API + FeatureScript |
| **Pricing** | Standard: $9.99/mo (100 generations/wk). Pro: $29.99/mo (unlimited) |
| **Focus** | Feature tree cleanup, rename, parametrize, merge redundant features, edit existing geometry |
| **Limitation** | Onshape ONLY. Closed source. Requires their UI. |

**What Adam does well:**
- Native feature-tree editing (not mesh export)
- Conversational parameter updates
- Automatic variable extraction
- Feature consolidation/merging

**What Adam lacks:**
- Multi-CAD support
- Open architecture / no vendor lock-in
- Enterprise security certifications (SOC 2)
- PLM/PDM integration

### 1.2 Leo AI (getleo.ai) — Aspirational Competitor

| Attribute | Detail |
|-----------|--------|
| **Funding** | $9.7M seed |
| **Stack** | Proprietary "Large Mechanical Model" (LMM) trained on 1M+ engineering docs. Heavy backend infrastructure. |
| **Pricing** | Business: $1,800/yr. Rebels against long-term contracts — offers monthly subs. |
| **Focus** | Part search, PLM/PDM integration, calculations, assembly generation, documentation |
| **Customers** | HP, Scania, Intel, Mobileye (60K+ engineers globally) |
| **Certifications** | SOC 2, GDPR compliant |

**What Leo does well:**
- Geometry-aware part search across 120M+ vendor parts
- Enterprise PLM/PDM connectors
- SOC 2 / GDPR — passes procurement
- Multi-CAD (SW, CATIA, NX, Creo, Onshape, Fusion)
- Measurable ROI: 34% design error reduction, 32% part reuse increase, 5-7 hrs saved/wk

**What Leo lacks:**
- Generates mesh concepts, NOT native parametric feature trees
- Does not overwrite or replace native CAD files
- Expensive for SMBs / individual engineers
- Closed source, vendor lock-in

### 1.3 MecAgent — Multi-CAD Automation

| Attribute | Detail |
|-----------|--------|
| **Focus** | Automate repetitive CAD tasks (insert components, constrain, clean STEP files, export DXFs) |
| **CADs** | SW, Inventor, CATIA, Fusion 360, NX, SolidEdge, Onshape, Creo |
| **Certifications** | SOC 2 examined |
| **Key insight** | Engineers value 1-click automation of repetitive sequences. "I turned a 20-click sequence into a single button." |

### 1.4 Onshape AI Advisor — Not a Competitor

- Free, built-in support chatbot
- RAG over Onshape learning materials
- Does NOT have access to your design data
- Cannot understand geometry, suggest improvements, or automate modeling
- **Key insight:** Onshape is NOT building design-generation AI. They are leaving this to third parties.

### 1.5 Other Players

| Player | Model | Relevance |
|--------|-------|-----------|
| **Zoo / Backflip** | Standalone text-to-CAD (mesh) | Different segment. Not native feature-tree. |
| **CADGPT** | Chat assistant for CAD commands | Thin wrapper, not design automation. |
| **DraftAid** | Drawing automation | Documentation, not modeling. |

---

## 2. Market Size & Trends

### 2.1 Top-Line Numbers

| Market Segment | 2024/2025 | 2026 | 2030/2034 |
|----------------|-----------|------|-----------|
| AI Agents (total) | — | $10.9-12B | $50B+ |
| Engineering Management AI Agents | $1.8B | — | $10.4B |
| CAGR | — | 44-46% | — |

### 2.2 Key Market Signals

- **80%** of enterprises embed at least one AI agent by 2026
- **Only 31%** of agent projects make it to production
- **40%+** of agentic AI projects risk cancellation by 2027 due to unclear ROI
- **Onshape + Arena PLM ARR growth:** ~22% in 2025, outpacing general CAD market
- **Onshape user base:** 2+ million (including education). Fastest-growing CAD system.
- **MCP ecosystem:** 10,000+ active public servers, 97M monthly SDK downloads. Donated to Linux Foundation Dec 2025.

### 2.3 What This Means for Us

The market is hungry but skeptical. Buyers need:
1. **Clear ROI** — measurable time savings (Adam/Leo both quote hours saved)
2. **Production-ready** — not demos, not beta (Leo's advantage)
3. **Security** — SOC 2 is table stakes for enterprise (Leo has it, Adam doesn't)
4. **No lock-in** — open source wins procurement discussions

---

## 3. Onshape Ecosystem Dynamics

### 3.1 Pricing Context

| Onshape Tier | Price | API Allowance |
|--------------|-------|---------------|
| Free | $0 | 2,500/yr (~7/day) |
| Standard | $1,500/yr/user | 2,500/yr |
| Professional | $2,500/yr/user | 5,000/yr (~14/day) |
| Enterprise | Custom | 10,000/yr (~27/day) |

**Critical insight:** App Store integrations do NOT count against API limits. This is a huge incentive to distribute via the Onshape App Store.

### 3.2 Distribution Channels

1. **Onshape App Store** — Built-in monetization, no API limit impact, trusted by users
2. **MCP server registries** — 10,000+ servers, discovery by Claude/Cursor/VS Code users
3. **GitHub / open source** — Developer adoption, contributions, visibility
4. **Value-added resellers** — How Leo distributes (US, UK, India, EU, Israel)

### 3.3 Onshape's AI Strategy

Onshape is deliberately NOT building design-generation AI. Their AI investments:
- AI Advisor (support chatbot)
- FeatureScript autocomplete
- AI-powered model search
- AI Quick Render
- Replicate Annotations

**They are leaving the design-automation AI gap to third parties.** This is our opening.

---

## 4. Monetization Models

### 4.1 MCP Server Monetization Landscape

MCP itself is free/open. Value capture happens at layers above:

| Model | Mechanism | Example |
|-------|-----------|---------|
| **Hosted SaaS** | Run server as a service, charge subscription | $20-50/mo per user |
| **Usage-based** | Per-tool billing via x402/Stripe | $0.08/task, $0.01/page |
| **Open Core** | Free OSS + paid enterprise features | Audit trails, SSO, on-prem |
| **Enterprise Consulting** | Custom MCP servers per engagement | $50K-200K per deployment |
| **App Store Revenue Share** | Onshape/Appify takes cut, you get rest | Platform-dependent |
| **Outcome-based** | Charge per successful design action | "$5 per optimized model" |

### 4.2 Recommended Pricing Tiers

| Tier | Price | Target | Features |
|------|-------|--------|----------|
| **Open Source** | Free | Developers, hobbyists, evaluators | Self-hosted, full feature set, community support |
| **Pro (Hosted)** | $29/mo | Individual engineers, small teams | Managed MCP endpoint, priority support, usage analytics |
| **Team** | $79/mo for 5 users | SMB engineering teams | Shared workspaces, team templates, audit logs |
| **Enterprise** | Custom | Large orgs, regulated industries | SOC 2, on-premise deployment, PLM integration, SLA, custom training |

**Rationale:**
- Undercuts Adam Pro at the same price point while offering MCP flexibility
- Massively undercuts Leo ($1,800/yr = $150/mo) for comparable feature-tree editing
- Free tier drives adoption and community contributions
- Enterprise tier captures the high-value customers Leo targets

---

## 5. Feature Gap Analysis

### 5.1 Current State (59 MCP tools)

We already have:
- Feature tree introspection (`get_feature_tree`, `get_feature_details`)
- Feature tree modification (`rename`, `suppress`, `reorder`, `update_parameters`)
- Variable extraction (`extract_variable`)
- FeatureScript execution (`execute_featurescript`)
- Edge queries (`get_edges`, `find_circular_edges`)
- Workflow automation (`cleanup_feature_tree`)

### 5.2 Gaps vs Adam

| Feature | Adam | Us | Priority |
|---------|------|-----|----------|
| Feature tree cleanup | ✅ | ✅ | — |
| Rename features | ✅ | ✅ | — |
| Parametrize (extract variables) | ✅ | ✅ | — |
| **Merge redundant features** | ✅ | ❌ | **HIGH** |
| Edit existing geometry (fillet radius, etc.) | ✅ | ✅ (via `update_feature_parameters`) | — |
| Conversational UI | ✅ (built-in) | ❌ (MCP client dependent) | — |

### 5.3 Gaps vs Leo

| Feature | Leo | Us | Priority |
|---------|-----|-----|----------|
| Part search across PLM/PDM | ✅ | ❌ | MEDIUM |
| Multi-CAD support | ✅ | ❌ (Onshape only) | **HIGH** |
| Engineering calculations | ✅ | ❌ | MEDIUM |
| BOM extraction | ✅ | ❌ | MEDIUM |
| DFM/DFMA suggestions | ✅ | ❌ | LOW |
| Documentation generation | ✅ | ❌ | LOW |
| SOC 2 certification | ✅ | ❌ | **HIGH** (for enterprise) |

### 5.4 Gaps vs MecAgent

| Feature | MecAgent | Us | Priority |
|---------|----------|-----|----------|
| 1-click automation macros | ✅ | ❌ | MEDIUM |
| Multi-CAD | ✅ | ❌ | **HIGH** |
| STEP file cleanup | ✅ | ❌ | MEDIUM |
| Batch export (DXF, STEP) | ✅ | ❌ | LOW |

### 5.5 Recommended Next Features (Prioritized)

#### P0 — Close the Adam Gap
1. **`merge_redundant_features`** — Identify adjacent identical extrudes/cuts, rewrite via FeatureScript
2. **`optimize_feature_tree`** — Run cleanup + parametrize + merge in one pass
3. **`add_feature_from_prompt`** — High-level NL → plan sketch+extrude+fillet sequence

#### P1 — Differentiate from Adam
4. **Multi-CAD support** — Fusion 360 API, SolidWorks API via add-in
5. **Macro/recording system** — Record sequences of MCP tool calls, replay as 1-click automation
6. **BOM extraction** — Parse assembly tree, generate structured BOM

#### P2 — Enterprise Readiness
7. **SOC 2 compliance** — Required for Leo-tier customers
8. **Audit logging** — Every tool call logged with user, timestamp, before/after state
9. **PLM connector framework** — Abstract interface for Arena, Windchill, etc.

#### P3 — Advanced Features
10. **Drawing automation** — Auto-dimension, tolerance transfer
11. **DFM analysis** — Basic manufacturability checks via FeatureScript
12. **Part similarity search** — Geometry hashing for internal design reuse

---

## 6. Strategic Positioning

### 6.1 Positioning Statement

> **The open-source AI agent for parametric CAD. Native feature-tree editing for Onshape (and soon other CADs), hookable into any LLM via MCP. No vendor lock-in. No black box.**

### 6.2 Key Differentiators

| Dimension | Adam | Leo | Us (Target) |
|-----------|------|-----|-------------|
| **Open Source** | ❌ | ❌ | ✅ |
| **Any LLM Provider** | ❌ (their UI) | ❌ (their backend) | ✅ (MCP-native) |
| **Native Feature Trees** | ✅ | ❌ (mesh) | ✅ |
| **Multi-CAD** | ❌ | ✅ | 🔄 (roadmap) |
| **Price** | $10-30/mo | $150/mo | Free / $29/mo / Custom |
| **SOC 2** | ❌ | ✅ | 🔄 (roadmap) |
| **PLM Integration** | ❌ | ✅ | 🔄 (roadmap) |

### 6.3 Target Personas

1. **The Solo Engineer** — Uses Onshape Professional ($2,500/yr). Wants Adam's features but balks at $30/mo on top. Uses Claude/Cursor already. Wants to self-host.
2. **The Startup CTO** — 5-20 person team. Evaluating CAD AI. Fears vendor lock-in. Loves open source. Needs team features.
3. **The Enterprise Engineering Manager** — 100+ engineers. Needs SOC 2, audit trails, on-premise option. Leo is too expensive at scale ($180K/yr for 100 seats). Wants to customize.

---

## 7. Go-to-Market Recommendations

### 7.1 Immediate (Next 30 Days)

1. **Ship `merge_redundant_features`** — Closes the last major Adam gap
2. **Publish to MCP server registries** — Get discovered by Claude/Cursor/VS Code users
3. **Create demo videos** — Show before/after feature tree cleanup. Post on X/LinkedIn/YouTube
4. **Onshape App Store application** — Start the OAuth app + dev portal process

### 7.2 Short-term (Next 90 Days)

1. **Hosted SaaS launch** — Cloud-hosted MCP endpoint for non-technical users
2. **Team pricing tier** — Shared workspaces, templates, admin controls
3. **Fusion 360 API research** — Assess feasibility of second CAD connector
4. **SOC 2 readiness assessment** — Start compliance journey if enterprise demand materializes

### 7.3 Medium-term (Next 6 Months)

1. **Multi-CAD beta** — Fusion 360 or SolidWorks support
2. **Enterprise pilot program** — 2-3 design partners for on-premise deployment
3. **PLM connector** — Arena PLM integration (natural fit since PTC owns both Onshape and Arena)
4. **Value-added reseller program** — Copy Leo's distribution model

---

## 8. Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Onshape builds feature-tree AI natively | LOW | HIGH | They have shown no intent. Their AI is support-focused. Keep building. |
| Adam raises Series A, accelerates | MEDIUM | MEDIUM | Our open-source + MCP moat is defensible. Speed matters. |
| Leo adds native feature-tree editing | LOW | HIGH | Their architecture is mesh-based. Hard pivot. Watch closely. |
| API limit changes hurt usability | LOW | MEDIUM | App Store integrations exempt. Push distribution there. |
| Open-source without monetization | MEDIUM | MEDIUM | Hosted SaaS + enterprise tiers. Don't rely on donations. |
| Enterprise buyers demand SOC 2 | HIGH | MEDIUM | Start compliance audit. Budget $15-30K. |

---

## 9. Key Takeaways

1. **The market gap is real.** Onshape AI Advisor is a chatbot. Adam is closed-source and Onshape-only. Leo is mesh-based and expensive. No one offers open-source, MCP-native, parametric feature-tree editing.

2. **MCP is the right bet.** 10,000+ servers, every major provider adopted, Linux Foundation governance. Being MCP-native is a distribution advantage, not just architecture.

3. **Speed to feature parity with Adam, then differentiation.** `merge_redundant_features` is the last major gap. After that, multi-CAD and enterprise features become the moat.

4. **Monetize via hosted SaaS, not the OSS itself.** The open-source MCP server is the funnel. The hosted endpoint and enterprise features are the revenue.

5. **Onshape App Store is the highest-leverage distribution channel.** No API limit impact, built-in trust, native UI integration.

6. **Enterprise readiness (SOC 2, audit trails, PLM) is the long-term moat.** Leo has this today. We need a roadmap to get there within 12 months.

---

*Research compiled from: Adam CAD pricing page, Leo AI website/blog, Onshape blog/pricing, MecAgent website, xpay.sh, Moesif blog, WorkOS MCP guide, Eco MCP payments guide, multiple industry analysis sites. Date: 2026-05-15.*
