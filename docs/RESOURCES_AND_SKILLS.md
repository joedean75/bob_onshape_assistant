# Resources & Skills Reference

A curated list of tools, protocols, competitors, and learning resources relevant to building and scaling the Onshape AI Agent.

---

## MCP Ecosystem

### Official Resources
- **MCP Specification** — https://modelcontextprotocol.io/
- **MCP SDK (Python)** — https://github.com/modelcontextprotocol/python-sdk
- **Official MCP Registry** — Discovery platform for MCP servers
- **MCP 2026 Roadmap** — Enterprise readiness (OAuth, async tasks, extensions)

### MCP Security (Critical for Production)
- **OWASP MCP Security Cheat Sheet** — Auth & authorization, sandboxing, input validation, tool poisoning protection, TLS/mTLS
- **Best practices:**
  - OAuth 2.0 + PKCE mandatory for remote servers
  - Treat all tool inputs as untrusted (LLM-generated)
  - Hash tool definitions on first load, re-validate before every call
  - Require human-in-the-loop for destructive actions
  - Short-lived tokens with automatic rotation

### MCP Monetization Patterns
| Approach | Setup Time | Code | Best For |
|----------|-----------|------|----------|
| **Stripe Metered Billing** | 2+ hours | ~200 lines | Traditional SaaS, enterprise |
| **x402 Protocol (Coinbase)** | ~30 min | ~50 lines | Crypto-native, machine-to-machine |
| **xpay.sh (No-code)** | ~2 min | None | Quick launch, non-technical |
| **PayMCP SDK** | ~15 min | ~20 lines | Provider-agnostic (Stripe + x402) |
| **Agent Bazaar** | ~5 min | None | Marketplace listing, proxy layer |

### MCP Monetization Libraries
- **PayMCP** — https://github.com/PayMCP/paymcp (Python/TS, Stripe + x402)
- **paid-mcp-starter** — https://github.com/xpaysh/paid-mcp-starter (3 approaches compared)
- **awesome-mcp-monetization** — https://github.com/xpaysh/awesome-mcp-monetization (Curated list)
- **x402 (Python)** — https://github.com/coinbase/x402 (FastAPI middleware)
- **ag402** — https://github.com/ag402 (Solana USDC, non-custodial)
- **OpenAgentPay** — https://github.com/alokemajumder/OpenAgentPay (17 packages, 8 connectors)
- **Moesif** — https://www.moesif.com/ (API analytics + usage-based billing)

### MCP Server Registries
- **Smithery** — 7,300+ servers, includes hosting + managed proxy
- **mcp.so** — 17,700+ servers, community directory
- **Glama** — Registry with hosted proxy + usage analytics
- **Awesome MCP Servers** — https://github.com/punkpeye/awesome-mcp-servers

---

## CAD AI / Agent Landscape

### Direct Competitors

| Product | Funding | Pricing | Differentiator | Gap We Fill |
|---------|---------|---------|---------------|-------------|
| **Adam CAD** | $4.1M seed | $10-30/mo | Onshape-only feature-tree editing | Closed-source, no MCP |
| **Leo AI** | $9.7M seed | $1,800/yr | Multi-CAD, PLM, SOC 2 | Mesh-based, not parametric |
| **MecAgent** | Unknown | Custom | 8-CAD automation, SOC 2 | No feature-tree editing |
| **Onshape AI Advisor** | PTC internal | Free | Support chatbot | NOT design generation |

### Key Insight
> **Onshape is deliberately NOT building design-generation AI.** Their AI investments are in: AI Advisor (support), FeatureScript autocomplete, model search, Quick Render, Replicate Annotations. They are leaving the design-automation AI gap to third parties.

### CAD MCP Servers
- **onshape-mcp** (hedless) — Original 45+ tool server
- **onshape-mcp** (clarsbyte) — Edge query tools
- **freecad-mcp** — Open-source CAD automation
- **fusion360-mcp-server** — Autodesk Fusion 360 integration
- **autocad-mcp** — AutoCAD automation via COM
- **solidworks-mcp** — SolidWorks API integration
- **Kiln** — MCP server for 3D printer control

### CAD Automation Libraries
- **onshape-robotics-toolkit** — https://github.com/neurobionics/onshape-robotics-toolkit (URDF export, assembly manipulation)
- **onshape-to-robot** — URDF generation from Onshape assemblies
- **onshape-cad-parser** — DeepCAD dataset construction
- **Onshape Technical Package Extension** — Batch exports, BOMs, ERP integration

---

## Onshape API & FeatureScript

### Official Resources
- **Onshape API Docs** — https://onshape-public.github.io/docs/
- **Onshape Developer Portal** — https://dev-portal.onshape.com/
- **FeatureScript Docs** — https://cad.onshape.com/FsDoc/
- **Onshape App Store** — Distribution channel (exempt from API limits)

### API Limits (Critical Context)
| Tier | Price | API Allowance |
|------|-------|---------------|
| Free | $0 | 2,500/yr (~7/day) |
| Standard | $1,500/yr | 2,500/yr |
| Professional | $2,500/yr | 5,000/yr (~14/day) |
| Enterprise | Custom | 10,000/yr (~27/day) |

> **App Store integrations do NOT count against API limits.** This is a huge incentive to distribute via the Onshape App Store.

### FeatureScript Best Practices
- Use FeatureScript as "escape hatch" — REST API covers 80%, FeatureScript covers remaining 20%
- Template-based script generation is most reliable
- All Onshape standard features are written in FeatureScript
- LLM-powered FeatureScript autocomplete is coming to Onshape natively

---

## SaaS & Business Model Patterns

### Open-Core Licensing Examples
| Project | Model | Notes |
|---------|-------|-------|
| **GitLab** | MIT + EE | Community Edition free, Enterprise Edition paid |
| **PostHog** | MIT | Cloud hosted = paid, self-hosted = free |
| **Sentry** | BSL → Apache | Source available for 3 years, then open |
| **MySQL / Qt** | GPL + Commercial | Classic dual-license |
| **MineOS** | MIT + SaaS | Free for 2 rigs, Pro/Business/Enterprise tiers |
| **SynthStack** | MIT + Commercial | Can't resell as boilerplate |
| **Phantom** | MIT + Commercial | Free for non-commercial, paid for commercial |
| **Berthing Schedule** | MIT + Commercial | Contact for production use |

### SaaS Email Marketing (Zero to $1M ARR)
| Stage | Tool | Price |
|-------|------|-------|
| <$100K ARR | Sequenzy or Brevo | Free-$19/mo |
| $100K-$500K | Loops, ActiveCampaign | $29-49/mo |
| $500K-$1M | Customer.io, ActiveCampaign | $100+/mo |

> Key: Event-driven emails (behavioral triggers) outperform time-based emails by 2-3x.

### Solo Founder $1M ARR Playbooks
- **Vincent Jong** (Poolside Ventures) — Builds $1M+ SaaS solo for $100/month using AI tools
- **Low-CAC Marketing** — Influencer marketing, viral growth hacking, social trend alignment
- **Vertical SaaS Strategy** — "AI for Nurse Staffing Compliance in UK" beats "AI for HR"

### Essential SaaS Metrics
- **ARR/MRR** — North star fundraising metric ($1M ARR = Series A unlock)
- **NRR (Net Revenue Retention)** — >100% means customers grow revenue without new sales
- **Churn** — Best-in-class: <0.5% monthly revenue churn
- **LTV:CAC Ratio** — Most important unit economics indicator
- **Payback Period** — Months to recover customer acquisition cost (target <12)

---

## Deployment & Infrastructure

### Container & Cloud Platforms
| Platform | Best For | Notes |
|----------|----------|-------|
| **Fly.io** | Small teams, global edge | Free tier, auto-HTTPS, scales to zero |
| **Railway** | Quick deploys | Git-based, automatic env vars |
| **AWS ECS/Fargate** | Enterprise | EFS for persistent SQLite |
| **GCP Cloud Run** | Serverless | Ephemeral filesystem — needs Cloud SQL for persistence |
| **DigitalOcean / Hetzner** | Budget VPS | $5-10/mo droplets |

### Reverse Proxy / SSL
- **Caddy** — Automatic Let's Encrypt, easiest config
- **nginx + certbot** — Traditional, well-documented
- **Traefik** — Cloud-native, Docker-integrated

### Monitoring & Observability
- **Moesif** — API analytics + billing meters
- **Stripe Dashboard** — Subscription metrics, churn analysis
- **Health endpoint** — `/health` (already implemented)
- **Loguru** — Structured logging (already in use)

---

## Multi-CAD Expansion (Future Moat)

### Fusion 360
- **API:** Autodesk Platform Services (REST + OAuth)
- **Python SDK:** `adsk` module (desktop) or APS APIs (cloud)
- **MCP Server:** fusion360-mcp-server exists as reference

### SolidWorks
- **API:** COM automation via `pywin32`
- **Limitation:** Windows-only, requires SolidWorks installed
- **Pattern:** COM interface with careful error handling

### FreeCAD
- **API:** Python scripting built-in
- **Pattern:** XML-RPC or direct Python API calls
- **Advantage:** Fully open-source, cross-platform

### Key Insight for Multi-CAD
> The most successful multi-CAD servers use a **hybrid command processing** approach — template generation for complex workflows + direct API mapping for simple operations. This provides maximum flexibility at the cost of implementation complexity.

---

## PLM Integration (Enterprise Moat)

### Arena PLM (PTC)
- Natural fit — PTC owns both Onshape and Arena
- REST API available
- BOM management, change control, supplier collaboration

### Other PLM Systems
- **Windchill** (PTC) — Enterprise PLM
- **Siemens Teamcenter** — REST + OData APIs
- **Dassault ENOVIA** — 3DEXPERIENCE platform APIs
- **Propel** — Modern cloud PLM, Salesforce-native

### ERP Integration Patterns
- **NetSuite** — RESTlets + SuiteTalk SOAP
- **SAP** — OData + RFC/BAPI
- **Odoo** — Python API + XML-RPC

---

## Go-to-Market Resources

### Onshape Ecosystem Distribution
1. **Onshape App Store** — Highest leverage, no API limit impact, built-in trust
2. **MCP Server Registries** — 10,000+ servers, discovery by Claude/Cursor users
3. **GitHub / Open Source** — Developer adoption, contributions, visibility
4. **Value-Added Resellers** — How Leo AI distributes (US, UK, India, EU, Israel)

### Content Marketing for CAD AI
- **Demo videos** — Before/after feature tree cleanup (Adam's growth strategy)
- **LinkedIn/X** — Engineering audience, high engagement for CAD content
- **YouTube tutorials** — "How to clean up a messy feature tree in 30 seconds"
- **Building in public** — Share revenue, user counts, product decisions

### Sales-Led vs Product-Led
- **$0-$100K ARR** — Product-led, free tier drives adoption
- **$100K-$500K ARR** — Hybrid, add sales-assisted for Team tier
- **$500K-$1M ARR** — Sales-led for Enterprise, PLG for bottom-up

---

## Security & Compliance (Enterprise Table Stakes)

### SOC 2 Type II
- **Timeline:** 3-6 months
- **Cost:** $15K-30K for audit
- **Prerequisites:** Audit trails, access controls, incident response plan
- **Vanta / Drata / Secureframe** — Automation platforms ($10-20K/yr)

### GDPR / Data Privacy
- Data processing agreements with customers
- Right to deletion / export
- Cookie consent for landing page

### API Security
- Rate limiting (implemented)
- API key rotation
- Stripe webhook signature verification (implemented)
- Input sanitization against injection attacks

---

## Recommended Reading

### MCP-Specific
- "Everything your team needs to know about MCP in 2026" (WorkOS)
- "MCP Cheat Sheet: Complete Guide" (Webfuse)
- "10 Best MCP Servers for Developers in 2026" (Firecrawl)
- "Monetizing MCP Servers with Moesif" (Moesif Blog)

### CAD AI
- "AI in CAD: How 2025 is Reshaping Mechanical Design" (MecAgent)
- "9 MCP Servers for Computer-Aided Drafting" (Snyk)
- Onshape Blog — AI features roadmap

### SaaS Business
- "Zero to $1M ARR: The Low-CAC Marketing Strategy" (Stormy.ai)
- "The Solo-Founder Playbook: $1M ARR With One Person" (ProductLed)
- "From MVP to $1M ARR: What AI SaaS Founders Get Wrong" (OpenMalo)
- "Top Pitfalls From $1M to $10M ARR" (SaaStr)

---

*Last updated: 2026-05-19*
