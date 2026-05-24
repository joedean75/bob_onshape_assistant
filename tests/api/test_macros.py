"""Unit tests for the macro recording and replay system."""

import pytest
import tempfile

from onshape_mcp.macros import MacroRecorder


class TestMacroRecorder:
    """Test MacroRecorder operations."""

    @pytest.fixture
    def recorder(self):
        """Provide a MacroRecorder with a temp directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield MacroRecorder(macros_dir=tmpdir)

    def test_start_stop_recording(self, recorder):
        """Test basic start/stop recording cycle."""
        assert not recorder.is_recording()

        recorder.start_recording("test_macro", "A test macro")
        assert recorder.is_recording()

        recorder.record_step("get_feature_tree", {"documentId": "d1"})
        recorder.record_step("rename_feature", {"documentId": "d1", "newName": "Base"})

        result = recorder.stop_recording()
        assert not recorder.is_recording()
        assert result["name"] == "test_macro"
        assert result["description"] == "A test macro"
        assert result["step_count"] == 2
        assert result["steps"][0]["tool_name"] == "get_feature_tree"
        assert result["steps"][1]["tool_name"] == "rename_feature"

    def test_double_start_raises(self, recorder):
        """Test that starting a recording while already recording raises."""
        recorder.start_recording("first")
        with pytest.raises(RuntimeError, match="Already recording"):
            recorder.start_recording("second")

    def test_stop_without_start_raises(self, recorder):
        """Test that stopping without starting raises."""
        with pytest.raises(RuntimeError, match="Not currently recording"):
            recorder.stop_recording()

    def test_skip_recursion_tools(self, recorder):
        """Test that macro/audit tools are not recorded."""
        recorder.start_recording("safe_macro")
        recorder.record_step("get_feature_tree", {"documentId": "d1"})
        recorder.record_step("start_recording", {"name": "bad"})
        recorder.record_step("run_macro", {"name": "bad"})
        recorder.record_step("get_audit_log", {})
        recorder.record_step("clear_audit_log", {})
        recorder.record_step("stop_recording", {})
        recorder.record_step("save_macro", {"name": "bad"})
        recorder.record_step("delete_macro", {"name": "bad"})
        recorder.record_step("list_macros", {})
        recorder.record_step("rename_feature", {"documentId": "d1", "newName": "Base"})

        result = recorder.stop_recording()
        tool_names = [s["tool_name"] for s in result["steps"]]
        assert tool_names == ["get_feature_tree", "rename_feature"]

    def test_save_and_load_macro(self, recorder):
        """Test persisting and loading a macro."""
        steps = [
            {"tool_name": "get_feature_tree", "arguments": {"documentId": "d1"}},
            {"tool_name": "cleanup_feature_tree", "arguments": {"documentId": "d1"}},
        ]
        path = recorder.save_macro("cleanup", steps, "Auto cleanup")
        assert path.exists()

        loaded = recorder.get_macro("cleanup")
        assert loaded is not None
        assert loaded["name"] == "cleanup"
        assert loaded["description"] == "Auto cleanup"
        assert loaded["step_count"] == 2
        assert len(loaded["steps"]) == 2

    def test_list_macros(self, recorder):
        """Test listing saved macros."""
        recorder.save_macro("alpha", [{"tool_name": "a", "arguments": {}}], "First")
        recorder.save_macro("beta", [{"tool_name": "b", "arguments": {}}, {"tool_name": "c", "arguments": {}}], "Second")

        macros = recorder.list_macros()
        assert len(macros) == 2
        names = {m["name"] for m in macros}
        assert names == {"alpha", "beta"}
        step_counts = {m["name"]: m["step_count"] for m in macros}
        assert step_counts["alpha"] == 1
        assert step_counts["beta"] == 2

    def test_list_macros_empty(self, recorder):
        """Test listing when no macros exist."""
        assert recorder.list_macros() == []

    def test_delete_macro(self, recorder):
        """Test deleting a macro."""
        recorder.save_macro("to_delete", [{"tool_name": "a", "arguments": {}}])
        assert recorder.get_macro("to_delete") is not None

        assert recorder.delete_macro("to_delete") is True
        assert recorder.get_macro("to_delete") is None
        assert recorder.delete_macro("to_delete") is False

    def test_get_macro_not_found(self, recorder):
        """Test loading a non-existent macro."""
        assert recorder.get_macro("missing") is None

    def test_list_macros_skips_corrupt_files(self, recorder):
        """Test that corrupt JSON files are skipped when listing."""
        recorder.save_macro("valid", [{"tool_name": "a", "arguments": {}}])
        # Write a corrupt JSON file
        corrupt_path = recorder.macros_dir / "corrupt.json"
        corrupt_path.write_text("not valid json")

        macros = recorder.list_macros()
        assert len(macros) == 1
        assert macros[0]["name"] == "valid"

    def test_get_macro_corrupt_file_returns_none(self, recorder):
        """Test that a corrupt macro file returns None."""
        corrupt_path = recorder.macros_dir / "bad.json"
        corrupt_path.write_text("not valid json")

        assert recorder.get_macro("bad") is None

    def test_sanitize_filename(self, recorder):
        """Test filename sanitization for macro names."""
        steps = [{"tool_name": "a", "arguments": {}}]
        path = recorder.save_macro("macro/with\\bad<chars>", steps)
        assert path.name == "macro_with_bad_chars_.json"
        assert recorder.get_macro("macro/with\\bad<chars>") is not None

    def test_save_macro_from_recording(self, recorder):
        """Test saving a macro after recording steps."""
        recorder.start_recording("workflow")
        recorder.record_step("get_feature_tree", {"documentId": "d1", "workspaceId": "w1", "elementId": "e1"})
        recorder.record_step("cleanup_feature_tree", {"documentId": "d1", "workspaceId": "w1", "elementId": "e1"})

        result = recorder.stop_recording()
        path = recorder.save_macro("workflow", result["steps"], result["description"])
        assert path.exists()

        loaded = recorder.get_macro("workflow")
        assert loaded["step_count"] == 2
