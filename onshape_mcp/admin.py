#!/usr/bin/env python3
"""Admin CLI for managing API keys and subscribers.

Usage:
    python -m onshape_mcp.admin generate <email> [--tier free|pro|team|enterprise]
    python -m onshape_mcp.admin revoke <key_id>
    python -m onshape_mcp.admin list
    python -m onshape_mcp.admin usage <key_id>
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from .auth import (
    init_db,
    generate_api_key,
    revoke_key,
    get_usage_today,
    _get_db,
    TIER_LIMITS,
)


def cmd_generate(args: argparse.Namespace) -> int:
    init_db()
    key = generate_api_key(args.email, tier=args.tier)
    print(f"✅ Generated API key for {args.email} ({args.tier})")
    print(f"   Key: {key}")
    print(f"   Daily limit: {TIER_LIMITS.get(args.tier, 'unknown')} calls")
    return 0


def cmd_revoke(args: argparse.Namespace) -> int:
    init_db()
    revoke_key(args.key_id)
    print(f"🚫 Revoked key {args.key_id}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    init_db()
    conn = _get_db()
    rows = conn.execute(
        """
        SELECT key_id, tier, owner_email, created_at, revoked_at,
               stripe_customer_id, stripe_subscription_id
        FROM api_keys
        ORDER BY created_at DESC
        """
    ).fetchall()
    conn.close()

    if not rows:
        print("No API keys found.")
        return 0

    print(f"{'Key ID':<20} {'Tier':<10} {'Email':<25} {'Created':<20} {'Status':<10}")
    print("-" * 90)
    for row in rows:
        status = "REVOKED" if row["revoked_at"] else "ACTIVE"
        created = datetime.fromtimestamp(row["created_at"], tz=timezone.utc).strftime(
            "%Y-%m-%d %H:%M"
        )
        print(
            f"{row['key_id']:<20} {row['tier']:<10} {row['owner_email']:<25} "
            f"{created:<20} {status:<10}"
        )
    return 0


def cmd_usage(args: argparse.Namespace) -> int:
    init_db()
    used = get_usage_today(args.key_id)
    conn = _get_db()
    row = conn.execute("SELECT tier FROM api_keys WHERE key_id = ?", (args.key_id,)).fetchone()
    conn.close()
    if row is None:
        print(f"Key {args.key_id} not found.")
        return 1
    limit = TIER_LIMITS.get(row["tier"], 0)
    print(f"📊 Usage for {args.key_id} ({row['tier']}):")
    print(f"   Today: {used} / {limit} calls")
    if limit > 0:
        pct = (used / limit) * 100
        print(f"   {pct:.1f}% of daily limit used")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="onshape-mcp-admin",
        description="Manage Onshape AI Agent API keys and billing",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    gen = subparsers.add_parser("generate", help="Generate a new API key")
    gen.add_argument("email", help="Owner email address")
    gen.add_argument(
        "--tier",
        choices=["free", "pro", "team", "enterprise"],
        default="free",
        help="Subscription tier",
    )
    gen.set_defaults(func=cmd_generate)

    rev = subparsers.add_parser("revoke", help="Revoke an API key")
    rev.add_argument("key_id", help="Key ID to revoke")
    rev.set_defaults(func=cmd_revoke)

    lst = subparsers.add_parser("list", help="List all API keys")
    lst.set_defaults(func=cmd_list)

    usg = subparsers.add_parser("usage", help="Show usage for a key")
    usg.add_argument("key_id", help="Key ID to inspect")
    usg.set_defaults(func=cmd_usage)

    args = parser.parse_args(argv)
    return args.func(args)  # type: ignore[no-any-return]


if __name__ == "__main__":
    sys.exit(main())
