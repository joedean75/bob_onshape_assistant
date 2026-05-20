# User Guide

Get started with the Onshape AI Agent in 5 minutes.

---

## What Is This?

The **Onshape AI Agent** is an MCP server that lets any LLM (Claude, GPT-4, Gemini, etc.) control Onshape CAD directly through natural language.

**What you can do:**
- Rename features, suppress broken ones, clean up messy trees
- Extract hardcoded dimensions into variables
- Add holes, fillets, chamfers from text descriptions
- Build assemblies with mates and interference checks
- Export to STL, STEP, GLTF
- Record macros and replay them

**How it works:**
1. You type a request in natural language (e.g., "round all sharp edges with 2mm fillet")
2. Your LLM translates that into a sequence of tool calls
3. The agent executes them via the Onshape REST API
4. Changes are parametric — they live in the feature tree

---

## Getting an API Key

### Self-Hosted (Free)

If you run the server yourself, no API key is needed. Skip to [Connecting Your Client](#connecting-your-client).

### Hosted (Pro / Team)

1. Go to your hosted endpoint (e.g., `https://onshape-ai-agent.fly.dev`)
2. Click **Get Started** and choose a plan
3. Enter your email and complete Stripe checkout
4. Your API key is displayed on the confirmation page
5. Save it somewhere safe — it won't be shown again

**Dashboard:** Visit `/dashboard` on your hosted endpoint to see usage stats, manage your subscription, and invite team members.

---

## Connecting Your Client

### Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

**Self-hosted (stdio):**
```json
{
  "mcpServers": {
    "onshape": {
      "command": "/path/to/.venv/bin/python",
      "args": ["-m", "onshape_mcp.server"],
      "env": {
        "ONSHAPE_ACCESS_KEY": "your_access_key",
        "ONSHAPE_SECRET_KEY": "your_secret_key"
      }
    }
  }
}
```

**Hosted (SSE):**
```json
{
  "mcpServers": {
    "onshape": {
      "url": "https://your-domain.com/sse",
      "headers": {
        "X-API-Key": "osa_your_api_key_here"
      }
    }
  }
}
```

Restart Claude Desktop after editing.

### Cursor

Edit `~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "onshape": {
      "url": "https://your-domain.com/sse",
      "headers": {
        "X-API-Key": "osa_your_api_key_here"
      }
    }
  }
}
```

### Windsurf / VS Code

Add to your MCP settings with the same SSE URL and `X-API-Key` header.

---

## Example Prompts

These work with any MCP-compatible LLM client:

### Feature Tree Cleanup
> "Clean up this messy feature tree. Rename all generic features and suppress anything that's broken."

**What happens:**
- `get_feature_tree` → analyze
- `rename_feature` (for each generic name)
- `suppress_feature` (for each broken feature)

### Parametrize a Design
> "Make the overall height of this bracket adjustable from one variable."

**What happens:**
- `get_feature_tree` → find height dimension
- `extract_variable` → create `#height` variable
- `update_feature_parameters` → link features to variable

### Add Mounting Holes
> "Add four M5 mounting holes on this face, 20mm from each corner."

**What happens:**
- `get_body_details` → identify face
- `create_sketch_circle` → draw circles
- `create_extrude` → cut holes
- `create_linear_pattern` → repeat 4×

### Assembly Mating
> "Mate the lid to the base so it can rotate open."

**What happens:**
- `get_assembly` → list instances
- `get_body_details` → find hinge faces
- `create_mate_connector` → place connectors
- `create_revolute_mate` → add rotational mate

### Record a Macro
> "Record a macro that cleans up the feature tree, then run it on all my Part Studios."

**What happens:**
- `start_recording`
- `cleanup_feature_tree`
- `stop_recording`
- `save_macro`
- `run_macro` (for each Part Studio)

---

## Team Workspaces (Team Tier)

Share API access and quotas with your team:

### Create a Workspace

```bash
curl -X POST https://your-domain.com/v1/workspaces \
  -H "X-API-Key: $OWNER_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Mechanical Team"}'
```

### Invite Members

```bash
curl -X POST https://your-domain.com/v1/workspaces/ws_xxx/members \
  -H "X-API-Key: $OWNER_KEY" \
  -H "Content-Type: application/json" \
  -d '{"key_id": "member_key_id", "role": "member"}'
```

Members inherit the workspace's tier and quota. Their personal key can be free-tier — the workspace elevates them.

### Roles

| Role | Permissions |
|------|-------------|
| **Owner** | Full control, can delete workspace |
| **Admin** | Invite/remove members, cannot remove owner |
| **Member** | Use shared quota, no admin access |

---

## Tips for Best Results

1. **Start with inspection** — Ask the LLM to "show me the feature tree" or "list all parts" before making changes
2. **Verify IDs** — Face IDs and edge IDs are deterministic but opaque. Ask the LLM to confirm which face it's using
3. **Save versions** — Use `create_version` before major edits so you can roll back
4. **Dry runs first** — For `merge_redundant_features`, let the LLM run it in dry-run mode first
5. **Ground references** — In assemblies, always ground a reference part first

---

## Troubleshooting

### "Missing X-API-Key header"
You're hitting the hosted SSE endpoint without an API key. Either:
- Add your API key to the client config, or
- Run the server locally in stdio mode

### "Rate limit exceeded"
You've hit your daily call limit. Upgrade your plan or wait until tomorrow.

### "Invalid API key"
The key was revoked or never existed. Generate a new one from the dashboard.

### Onshape API errors
- Check that `ONSHAPE_ACCESS_KEY` and `ONSHAPE_SECRET_KEY` are correct
- Verify the document/workspace/element IDs exist
- Free Onshape accounts have very low API limits (2,500/year)

---

## Next Steps

- Read the [API Reference](API_REFERENCE.md) for all HTTP endpoints
- Read the [Deployment Guide](DEPLOYMENT_GUIDE.md) to self-host
- Check the [Billing Setup](BILLING_SETUP.md) for Stripe configuration
