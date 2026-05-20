"""User-facing usage dashboard for the Onshape AI Agent.

Serves an HTML page at /dashboard showing usage stats, tier info,
workspace members, and subscription management links.

License: Commercial use requires a valid subscription.
"""

from __future__ import annotations

from .auth import get_key_by_hash, get_usage_today, TIER_LIMITS
from .workspaces import get_workspaces_for_key, get_workspace_members


def render_dashboard(api_key: str) -> str:
    """Render the HTML dashboard for the given API key."""
    key_obj = get_key_by_hash(api_key)
    if key_obj is None:
        return "<h1>Invalid API Key</h1>"

    tier = key_obj.tier
    limit = TIER_LIMITS.get(tier, TIER_LIMITS["free"])
    used = get_usage_today(key_obj.key_id)
    pct = min(100, int((used / limit) * 100)) if limit > 0 else 0

    workspaces = get_workspaces_for_key(api_key)
    workspace_html = ""
    for ws in workspaces:
        members = get_workspace_members(ws["workspace_id"])
        member_list = "".join(
            f'<li>{m["email"]} ({m["role"]})</li>' for m in members
        )
        workspace_html += f"""
        <div class="card">
          <h3>📁 {ws["name"]}</h3>
          <p>Role: <strong>{ws["my_role"]}</strong> | Tier: {ws["tier"]}</p>
          <ul>{member_list}</ul>
        </div>
        """

    if not workspace_html:
        workspace_html = '<p style="color:#8b92a8">No workspaces yet. Team tier includes shared workspaces.</p>'

    bar_color = "#22c55e" if pct < 70 else "#f59e0b" if pct < 90 else "#ef4444"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Onshape AI Agent — Dashboard</title>
  <style>
    :root {{
      --bg: #0b0d10; --card: #11141a; --text: #e6e8ec; --muted: #8b92a8;
      --accent: #3b82f6; --border: #1f2330;
    }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
           background: var(--bg); color: var(--text); margin: 0; padding: 2rem 1rem; }}
    .container {{ max-width: 720px; margin: 0 auto; }}
    h1 {{ font-size: 1.5rem; margin-bottom: 0.25rem; }}
    .subtitle {{ color: var(--muted); font-size: 0.9rem; margin-bottom: 1.5rem; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px;
             padding: 1.25rem; margin-bottom: 1rem; }}
    .card h3 {{ margin-top: 0; font-size: 1rem; }}
    .bar-bg {{ background: var(--border); border-radius: 8px; height: 24px; overflow: hidden; }}
    .bar-fill {{ height: 100%; border-radius: 8px; transition: width 0.5s ease; }}
    .stats {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin: 1rem 0; }}
    .stat {{ text-align: center; }}
    .stat-value {{ font-size: 1.5rem; font-weight: 700; }}
    .stat-label {{ font-size: 0.8rem; color: var(--muted); }}
    .btn {{ display: inline-block; padding: 0.6rem 1.2rem; border-radius: 8px;
            font-weight: 600; text-decoration: none; font-size: 0.9rem; margin-top: 0.5rem; }}
    .btn-primary {{ background: var(--accent); color: #fff; }}
    .btn-secondary {{ background: transparent; color: var(--text); border: 1px solid var(--border); }}
    ul {{ padding-left: 1.2rem; color: var(--muted); font-size: 0.9rem; }}
    li {{ margin: 0.3rem 0; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>📊 Usage Dashboard</h1>
    <p class="subtitle">{key_obj.owner_email} · Tier: <strong>{tier.upper()}</strong></p>

    <div class="card">
      <h3>Daily Usage</h3>
      <div class="stats">
        <div class="stat">
          <div class="stat-value">{used}</div>
          <div class="stat-label">Used Today</div>
        </div>
        <div class="stat">
          <div class="stat-value">{limit}</div>
          <div class="stat-label">Daily Limit</div>
        </div>
        <div class="stat">
          <div class="stat-value">{limit - used}</div>
          <div class="stat-label">Remaining</div>
        </div>
      </div>
      <div class="bar-bg">
        <div class="bar-fill" style="width: {pct}%; background: {bar_color};"></div>
      </div>
      <p style="color: var(--muted); font-size: 0.85rem; margin-top: 0.5rem;">
        {pct}% of daily limit used
      </p>
    </div>

    <div class="card">
      <h3>💳 Subscription</h3>
      <p>Current plan: <strong>{tier.upper()}</strong></p>
      <a class="btn btn-primary" href="/v1/billing/portal" target="_blank">Manage Subscription</a>
      <a class="btn btn-secondary" href="/landing/index.html" target="_blank">Upgrade Plan</a>
    </div>

    <div class="card">
      <h3>👥 Workspaces</h3>
      {workspace_html}
    </div>

    <div class="card">
      <h3>🔑 API Key</h3>
      <p style="font-family: monospace; font-size: 0.85rem; color: var(--muted);">
        {api_key[:12]}...{api_key[-4:]}
      </p>
      <p style="font-size: 0.8rem; color: var(--muted);">
        Use this key in your MCP client configuration.
      </p>
    </div>
  </div>
</body>
</html>
"""
