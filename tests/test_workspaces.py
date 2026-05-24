"""Tests for onshape_mcp.workspaces module."""

from __future__ import annotations

import pytest

from onshape_mcp import auth
from onshape_mcp import workspaces as ws


@pytest.fixture(autouse=True)
def temp_auth_db(tmp_path, monkeypatch):
    """Use a temporary SQLite DB for each test."""
    db_path = tmp_path / "test_workspaces.db"
    monkeypatch.setenv("OSA_AUTH_DB", str(db_path))
    auth.DB_PATH = db_path
    auth.init_db()
    yield
    if db_path.exists():
        db_path.unlink()


@pytest.fixture
def owner_key():
    """Generate an owner API key."""
    return auth.generate_api_key("owner@example.com", tier="team")


@pytest.fixture
def member_key():
    """Generate a member API key."""
    return auth.generate_api_key("member@example.com", tier="free")


@pytest.fixture
def admin_key():
    """Generate an admin API key."""
    return auth.generate_api_key("admin@example.com", tier="pro")


class TestCreateWorkspace:
    def test_create_workspace_success(self, owner_key):
        workspace = ws.create_workspace("Engineering Team", owner_key, tier="team")
        assert workspace.name == "Engineering Team"
        assert workspace.tier == "team"
        assert workspace.workspace_id.startswith("ws_")
        assert workspace.created_at > 0

    def test_create_workspace_invalid_key(self):
        with pytest.raises(PermissionError, match="Invalid owner API key"):
            ws.create_workspace("Test", "osa_invalid_key")


class TestGetWorkspacesForKey:
    def test_get_workspaces_returns_created(self, owner_key):
        ws.create_workspace("Team A", owner_key)
        result = ws.get_workspaces_for_key(owner_key)
        assert len(result) == 1
        assert result[0]["name"] == "Team A"
        assert result[0]["my_role"] == "owner"

    def test_get_workspaces_invalid_key_returns_empty(self):
        assert ws.get_workspaces_for_key("osa_invalid") == []

    def test_get_workspaces_multiple(self, owner_key, member_key):
        # Owner creates two workspaces
        ws1 = ws.create_workspace("W1", owner_key)
        ws.create_workspace("W2", owner_key)

        # Member is added to one
        ws.add_member(ws1.workspace_id, owner_key, auth.get_key_by_hash(member_key).key_id)

        owner_workspaces = ws.get_workspaces_for_key(owner_key)
        assert len(owner_workspaces) == 2

        member_workspaces = ws.get_workspaces_for_key(member_key)
        assert len(member_workspaces) == 1
        assert member_workspaces[0]["name"] == "W1"


class TestAddMember:
    def test_owner_can_add_member(self, owner_key, member_key):
        workspace = ws.create_workspace("Test", owner_key)
        member_obj = auth.get_key_by_hash(member_key)
        result = ws.add_member(workspace.workspace_id, owner_key, member_obj.key_id)
        assert result.workspace_id == workspace.workspace_id
        assert result.key_id == member_obj.key_id
        assert result.role == "member"

    def test_invalid_inviter_fails(self, owner_key, member_key):
        workspace = ws.create_workspace("Test", owner_key)
        with pytest.raises(PermissionError, match="Invalid inviter"):
            ws.add_member(workspace.workspace_id, "osa_invalid", auth.get_key_by_hash(member_key).key_id)

    def test_member_cannot_invite(self, owner_key, member_key, admin_key):
        workspace = ws.create_workspace("Test", owner_key)
        member_obj = auth.get_key_by_hash(member_key)
        admin_obj = auth.get_key_by_hash(admin_key)

        # Add member
        ws.add_member(workspace.workspace_id, owner_key, member_obj.key_id)

        # Member tries to add admin
        with pytest.raises(PermissionError, match="Only workspace owners and admins can invite"):
            ws.add_member(workspace.workspace_id, member_key, admin_obj.key_id)

    def test_admin_can_invite(self, owner_key, member_key, admin_key):
        workspace = ws.create_workspace("Test", owner_key)
        admin_obj = auth.get_key_by_hash(admin_key)
        member_obj = auth.get_key_by_hash(member_key)

        # Add admin first
        ws.add_member(workspace.workspace_id, owner_key, admin_obj.key_id, role=ws.Role.ADMIN.value)

        # Admin adds member
        result = ws.add_member(workspace.workspace_id, admin_key, member_obj.key_id)
        assert result.role == "member"


class TestRemoveMember:
    def test_owner_can_remove_member(self, owner_key, member_key):
        workspace = ws.create_workspace("Test", owner_key)
        member_obj = auth.get_key_by_hash(member_key)
        ws.add_member(workspace.workspace_id, owner_key, member_obj.key_id)

        ws.remove_member(workspace.workspace_id, owner_key, member_obj.key_id)
        members = ws.get_workspace_members(workspace.workspace_id)
        assert not any(m["key_id"] == member_obj.key_id for m in members)

    def test_admin_cannot_remove_owner(self, owner_key, admin_key):
        workspace = ws.create_workspace("Test", owner_key)
        admin_obj = auth.get_key_by_hash(admin_key)
        ws.add_member(workspace.workspace_id, owner_key, admin_obj.key_id, role=ws.Role.ADMIN.value)

        owner_obj = auth.get_key_by_hash(owner_key)
        with pytest.raises(PermissionError, match="Admins cannot remove the workspace owner"):
            ws.remove_member(workspace.workspace_id, admin_key, owner_obj.key_id)

    def test_admin_can_remove_member(self, owner_key, admin_key, member_key):
        workspace = ws.create_workspace("Test", owner_key)
        admin_obj = auth.get_key_by_hash(admin_key)
        member_obj = auth.get_key_by_hash(member_key)
        ws.add_member(workspace.workspace_id, owner_key, admin_obj.key_id, role=ws.Role.ADMIN.value)
        ws.add_member(workspace.workspace_id, owner_key, member_obj.key_id)

        # Admin should be able to remove a regular member
        ws.remove_member(workspace.workspace_id, admin_key, member_obj.key_id)
        members = ws.get_workspace_members(workspace.workspace_id)
        assert not any(m["key_id"] == member_obj.key_id for m in members)

    def test_member_cannot_remove(self, owner_key, member_key):
        workspace = ws.create_workspace("Test", owner_key)
        member_obj = auth.get_key_by_hash(member_key)
        ws.add_member(workspace.workspace_id, owner_key, member_obj.key_id)

        with pytest.raises(PermissionError, match="Only owners and admins can remove members"):
            ws.remove_member(workspace.workspace_id, member_key, member_obj.key_id)

    def test_invalid_remover_key(self, owner_key, member_key):
        workspace = ws.create_workspace("Test", owner_key)
        member_obj = auth.get_key_by_hash(member_key)
        ws.add_member(workspace.workspace_id, owner_key, member_obj.key_id)

        with pytest.raises(PermissionError, match="Invalid remover API key"):
            ws.remove_member(workspace.workspace_id, "osa_invalid_key", member_obj.key_id)

    def test_remover_not_a_member(self, owner_key, member_key, admin_key):
        workspace = ws.create_workspace("Test", owner_key)
        member_obj = auth.get_key_by_hash(member_key)
        ws.add_member(workspace.workspace_id, owner_key, member_obj.key_id)

        # Admin key exists but is not a member of this workspace
        with pytest.raises(PermissionError, match="You are not a member of this workspace"):
            ws.remove_member(workspace.workspace_id, admin_key, member_obj.key_id)


class TestGetWorkspaceMembers:
    def test_lists_all_members(self, owner_key, member_key):
        workspace = ws.create_workspace("Test", owner_key)
        member_obj = auth.get_key_by_hash(member_key)
        ws.add_member(workspace.workspace_id, owner_key, member_obj.key_id)

        members = ws.get_workspace_members(workspace.workspace_id)
        assert len(members) == 2
        roles = {m["role"] for m in members}
        assert roles == {"owner", "member"}

    def test_empty_workspace(self, owner_key):
        workspace = ws.create_workspace("Test", owner_key)
        # Remove owner to test empty (not realistic but tests query)
        conn = auth._get_db()
        conn.execute("DELETE FROM workspace_members WHERE workspace_id = ?", (workspace.workspace_id,))
        conn.commit()
        conn.close()

        members = ws.get_workspace_members(workspace.workspace_id)
        assert members == []


class TestGetEffectiveTier:
    def test_personal_tier(self, owner_key):
        # Owner has team tier from fixture
        assert ws.get_effective_tier(owner_key) == "team"

    def test_free_tier(self, member_key):
        assert ws.get_effective_tier(member_key) == "free"

    def test_workspace_boosts_tier(self, owner_key, member_key):
        workspace = ws.create_workspace("Test", owner_key, tier="team")
        member_obj = auth.get_key_by_hash(member_key)
        ws.add_member(workspace.workspace_id, owner_key, member_obj.key_id)

        # Member has free personal tier but team via workspace
        assert ws.get_effective_tier(member_key) == "team"

    def test_invalid_key_returns_free(self):
        assert ws.get_effective_tier("osa_invalid") == "free"

    def test_highest_workspace_tier_wins(self, owner_key, member_key):
        # Create two workspaces with different tiers
        ws1 = ws.create_workspace("W1", owner_key, tier="pro")
        ws2 = ws.create_workspace("W2", owner_key, tier="team")
        member_obj = auth.get_key_by_hash(member_key)
        ws.add_member(ws1.workspace_id, owner_key, member_obj.key_id)
        ws.add_member(ws2.workspace_id, owner_key, member_obj.key_id)

        # team is higher than pro
        assert ws.get_effective_tier(member_key) == "team"

    def test_same_tier_workspace_skipped(self, owner_key, member_key):
        # Create two workspaces with the SAME tier
        ws1 = ws.create_workspace("W1", owner_key, tier="pro")
        ws2 = ws.create_workspace("W2", owner_key, tier="pro")
        member_obj = auth.get_key_by_hash(member_key)
        ws.add_member(ws1.workspace_id, owner_key, member_obj.key_id)
        ws.add_member(ws2.workspace_id, owner_key, member_obj.key_id)

        # Should still return pro, but the second workspace doesn't change best_rank
        assert ws.get_effective_tier(member_key) == "pro"
