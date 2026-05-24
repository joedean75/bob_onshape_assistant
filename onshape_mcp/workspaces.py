"""Team workspace management for the Onshape AI Agent.

Workspaces allow Team-tier subscribers to share API access, templates,
and usage quotas among multiple members.

License: Commercial use requires a valid subscription.
"""

from __future__ import annotations

import time
import secrets
from dataclasses import dataclass
from enum import Enum

from .auth import _get_db, init_db, get_key_by_hash
from loguru import logger


class Role(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


@dataclass(frozen=True)
class Workspace:
    workspace_id: str
    name: str
    owner_key_id: str
    tier: str
    created_at: int


@dataclass(frozen=True)
class Membership:
    workspace_id: str
    key_id: str
    role: str
    joined_at: int


def _init_workspace_tables() -> None:
    init_db()
    conn = _get_db()
    with conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS workspaces (
                workspace_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                owner_key_id TEXT NOT NULL,
                tier TEXT NOT NULL DEFAULT 'team',
                created_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS workspace_members (
                workspace_id TEXT NOT NULL,
                key_id TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'member',
                joined_at INTEGER NOT NULL,
                PRIMARY KEY (workspace_id, key_id)
            );

            CREATE INDEX IF NOT EXISTS idx_members_key
                ON workspace_members(key_id);
            """
        )
    conn.close()


def create_workspace(name: str, owner_api_key: str, tier: str = "team") -> Workspace:
    """Create a new workspace owned by the given API key."""
    _init_workspace_tables()
    key_obj = get_key_by_hash(owner_api_key)
    if key_obj is None:
        raise PermissionError("Invalid owner API key.")

    ws_id = f"ws_{secrets.token_urlsafe(12)}"
    now = int(time.time())
    conn = _get_db()
    with conn:
        conn.execute(
            """
            INSERT INTO workspaces (workspace_id, name, owner_key_id, tier, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (ws_id, name, key_obj.key_id, tier, now),
        )
        # Owner is automatically a member with owner role
        conn.execute(
            """
            INSERT INTO workspace_members (workspace_id, key_id, role, joined_at)
            VALUES (?, ?, ?, ?)
            """,
            (ws_id, key_obj.key_id, Role.OWNER.value, now),
        )
    conn.close()
    logger.info(f"Created workspace {ws_id} '{name}' for key {key_obj.key_id}")
    return Workspace(
        workspace_id=ws_id,
        name=name,
        owner_key_id=key_obj.key_id,
        tier=tier,
        created_at=now,
    )


def get_workspaces_for_key(api_key: str) -> list[dict]:
    """Return all workspaces where this API key is a member."""
    _init_workspace_tables()
    key_obj = get_key_by_hash(api_key)
    if key_obj is None:
        return []

    conn = _get_db()
    rows = conn.execute(
        """
        SELECT w.workspace_id, w.name, w.owner_key_id, w.tier, w.created_at, m.role
        FROM workspaces w
        JOIN workspace_members m ON w.workspace_id = m.workspace_id
        WHERE m.key_id = ?
        ORDER BY w.created_at DESC
        """,
        (key_obj.key_id,),
    ).fetchall()
    conn.close()

    return [
        {
            "workspace_id": r["workspace_id"],
            "name": r["name"],
            "owner_key_id": r["owner_key_id"],
            "tier": r["tier"],
            "created_at": r["created_at"],
            "my_role": r["role"],
        }
        for r in rows
    ]


def add_member(workspace_id: str, inviter_api_key: str, member_key_id: str, role: str = Role.MEMBER.value) -> Membership:
    """Add a member to a workspace. Only owner/admin can invite."""
    _init_workspace_tables()
    inviter = get_key_by_hash(inviter_api_key)
    if inviter is None:
        raise PermissionError("Invalid inviter API key.")

    conn = _get_db()
    # Check inviter's role
    inviter_role = conn.execute(
        "SELECT role FROM workspace_members WHERE workspace_id = ? AND key_id = ?",
        (workspace_id, inviter.key_id),
    ).fetchone()
    if inviter_role is None or inviter_role["role"] not in (Role.OWNER.value, Role.ADMIN.value):
        conn.close()
        raise PermissionError("Only workspace owners and admins can invite members.")

    now = int(time.time())
    with conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO workspace_members (workspace_id, key_id, role, joined_at)
            VALUES (?, ?, ?, ?)
            """,
            (workspace_id, member_key_id, role, now),
        )
    conn.close()
    logger.info(f"Added member {member_key_id} to workspace {workspace_id} with role {role}")
    return Membership(workspace_id=workspace_id, key_id=member_key_id, role=role, joined_at=now)


def remove_member(workspace_id: str, remover_api_key: str, member_key_id: str) -> None:
    """Remove a member from a workspace. Owners can remove anyone; admins can remove members only."""
    _init_workspace_tables()
    remover = get_key_by_hash(remover_api_key)
    if remover is None:
        raise PermissionError("Invalid remover API key.")

    conn = _get_db()
    remover_role = conn.execute(
        "SELECT role FROM workspace_members WHERE workspace_id = ? AND key_id = ?",
        (workspace_id, remover.key_id),
    ).fetchone()
    if remover_role is None:
        conn.close()
        raise PermissionError("You are not a member of this workspace.")

    rrole = remover_role["role"]
    if rrole == Role.MEMBER.value:
        conn.close()
        raise PermissionError("Only owners and admins can remove members.")

    # Admin cannot remove owner
    if rrole == Role.ADMIN.value:
        target_role = conn.execute(
            "SELECT role FROM workspace_members WHERE workspace_id = ? AND key_id = ?",
            (workspace_id, member_key_id),
        ).fetchone()
        if target_role and target_role["role"] == Role.OWNER.value:
            conn.close()
            raise PermissionError("Admins cannot remove the workspace owner.")

    with conn:
        conn.execute(
            "DELETE FROM workspace_members WHERE workspace_id = ? AND key_id = ?",
            (workspace_id, member_key_id),
        )
    conn.close()
    logger.info(f"Removed member {member_key_id} from workspace {workspace_id}")


def get_workspace_members(workspace_id: str) -> list[dict]:
    """Return all members of a workspace."""
    _init_workspace_tables()
    conn = _get_db()
    rows = conn.execute(
        """
        SELECT m.key_id, m.role, m.joined_at, k.owner_email
        FROM workspace_members m
        LEFT JOIN api_keys k ON m.key_id = k.key_id
        WHERE m.workspace_id = ?
        ORDER BY m.joined_at
        """,
        (workspace_id,),
    ).fetchall()
    conn.close()
    return [
        {
            "key_id": r["key_id"],
            "role": r["role"],
            "joined_at": r["joined_at"],
            "email": r["owner_email"] or "unknown",
        }
        for r in rows
    ]


def get_effective_tier(api_key: str) -> str:
    """Return the highest tier available to this key (personal or via workspace)."""
    _init_workspace_tables()
    key_obj = get_key_by_hash(api_key)
    if key_obj is None:
        return "free"

    # Personal tier
    personal_tier = key_obj.tier
    tier_rank = {"free": 0, "pro": 1, "team": 2, "enterprise": 3}
    best_tier = personal_tier
    best_rank = tier_rank.get(personal_tier, 0)

    # Check workspace tiers
    conn = _get_db()
    rows = conn.execute(
        """
        SELECT w.tier FROM workspaces w
        JOIN workspace_members m ON w.workspace_id = m.workspace_id
        WHERE m.key_id = ?
        """,
        (key_obj.key_id,),
    ).fetchall()
    conn.close()

    for r in rows:
        rank = tier_rank.get(r["tier"], 0)
        if rank > best_rank:
            best_rank = rank
            best_tier = r["tier"]

    return best_tier
