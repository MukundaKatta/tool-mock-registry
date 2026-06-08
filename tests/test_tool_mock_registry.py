"""Tests for tool-mock-registry.

These tests use only the Python standard library (``unittest``) so they run
with no third-party dependencies. Run them with::

    python3 -m unittest discover -s tests
"""
import unittest

from tool_mock_registry import (
    AssertionFailed,
    CallRecord,
    MockTool,
    MockToolRegistry,
    ToolNotRegistered,
)


class RegisterAndCallTests(unittest.TestCase):
    def test_register_and_call(self):
        reg = MockToolRegistry()
        reg.register("search", return_value=["result"])
        result = reg.call("search", query="python")
        self.assertEqual(result, ["result"])

    def test_register_returns_mock_tool(self):
        reg = MockToolRegistry()
        tool = reg.register("search", return_value=1)
        self.assertIsInstance(tool, MockTool)
        self.assertEqual(tool.name, "search")

    def test_register_replaces_existing(self):
        reg = MockToolRegistry()
        reg.register("t", return_value=1)
        reg.register("t", return_value=2)
        self.assertEqual(reg.call("t"), 2)
        self.assertEqual(len(reg), 1)

    def test_call_unregistered(self):
        reg = MockToolRegistry()
        with self.assertRaises(ToolNotRegistered):
            reg.call("missing_tool")

    def test_get_unregistered(self):
        reg = MockToolRegistry()
        with self.assertRaises(ToolNotRegistered):
            reg.get("missing_tool")

    def test_default_return_value_is_none(self):
        reg = MockToolRegistry()
        reg.register("t")
        self.assertIsNone(reg.call("t"))


class BehaviourTests(unittest.TestCase):
    def test_side_effect(self):
        reg = MockToolRegistry()
        reg.register("add", side_effect=lambda x, y: x + y)
        self.assertEqual(reg.call("add", x=2, y=3), 5)

    def test_side_effect_takes_precedence_over_return_value(self):
        reg = MockToolRegistry()
        reg.register("t", return_value="fixed", side_effect=lambda: "dynamic")
        self.assertEqual(reg.call("t"), "dynamic")

    def test_raise_on_call(self):
        reg = MockToolRegistry()
        reg.register("bad_tool", raise_on_call=ValueError("oops"))
        with self.assertRaises(ValueError) as ctx:
            reg.call("bad_tool")
        self.assertIn("oops", str(ctx.exception))

    def test_raise_on_call_records_the_call(self):
        reg = MockToolRegistry()
        reg.register("bad_tool", raise_on_call=ValueError("oops"))
        with self.assertRaises(ValueError):
            reg.call("bad_tool", x=1)
        tool = reg.get("bad_tool")
        self.assertEqual(tool.call_count, 1)
        record = tool.last_call
        self.assertIsNotNone(record)
        self.assertIsInstance(record.raised, ValueError)
        self.assertIsNone(record.result)
        self.assertEqual(record.args, {"x": 1})

    def test_raise_takes_precedence_over_side_effect(self):
        reg = MockToolRegistry()
        reg.register(
            "t",
            side_effect=lambda: "never",
            raise_on_call=RuntimeError("boom"),
        )
        with self.assertRaises(RuntimeError):
            reg.call("t")


class CallRecordingTests(unittest.TestCase):
    def test_call_count(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        reg.call("tool")
        reg.call("tool")
        self.assertEqual(reg.get("tool").call_count, 2)

    def test_called_property(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        self.assertFalse(reg.get("tool").called)
        reg.call("tool")
        self.assertTrue(reg.get("tool").called)

    def test_calls_returns_copy(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        reg.call("tool")
        calls = reg.get("tool").calls
        calls.clear()
        # Mutating the returned list must not affect the tool's history.
        self.assertEqual(reg.get("tool").call_count, 1)

    def test_call_record_contents(self):
        reg = MockToolRegistry()
        reg.register("t", return_value="r")
        reg.call("t", a=1, b=2)
        record = reg.get("t").last_call
        self.assertIsInstance(record, CallRecord)
        self.assertEqual(record.tool_name, "t")
        self.assertEqual(record.args, {"a": 1, "b": 2})
        self.assertEqual(record.result, "r")
        self.assertIsNone(record.raised)

    def test_last_call(self):
        reg = MockToolRegistry()
        reg.register("t", return_value="ok")
        reg.call("t", x=1)
        reg.call("t", x=2)
        self.assertEqual(reg.get("t").last_call.args, {"x": 2})

    def test_last_call_none_when_uncalled(self):
        reg = MockToolRegistry()
        reg.register("t")
        self.assertIsNone(reg.get("t").last_call)

    def test_all_calls(self):
        reg = MockToolRegistry()
        reg.register("a", return_value=1)
        reg.register("b", return_value=2)
        reg.call("a")
        reg.call("b")
        calls = reg.all_calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual({c.tool_name for c in calls}, {"a", "b"})


class AssertionTests(unittest.TestCase):
    def test_assert_called(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        reg.call("tool")
        reg.assert_tool_called("tool")  # should not raise

    def test_assert_called_fails_when_not_called(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        with self.assertRaises(AssertionFailed):
            reg.assert_tool_called("tool")

    def test_assert_not_called(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        reg.assert_tool_not_called("tool")

    def test_assert_not_called_fails(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        reg.call("tool")
        with self.assertRaises(AssertionFailed):
            reg.assert_tool_not_called("tool")

    def test_assert_called_once(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        reg.call("tool")
        reg.get("tool").assert_called_once()

    def test_assert_called_once_fails_zero(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        with self.assertRaises(AssertionFailed):
            reg.get("tool").assert_called_once()

    def test_assert_called_once_fails_multiple(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        reg.call("tool")
        reg.call("tool")
        with self.assertRaises(AssertionFailed):
            reg.get("tool").assert_called_once()

    def test_assert_called_with(self):
        reg = MockToolRegistry()
        reg.register("search", return_value=[])
        reg.call("search", query="python")
        reg.get("search").assert_called_with(query="python")

    def test_assert_called_with_ignores_extra_args(self):
        reg = MockToolRegistry()
        reg.register("search", return_value=[])
        reg.call("search", query="python", limit=10)
        reg.get("search").assert_called_with(query="python")

    def test_assert_called_with_wrong_arg(self):
        reg = MockToolRegistry()
        reg.register("search", return_value=[])
        reg.call("search", query="python")
        with self.assertRaises(AssertionFailed):
            reg.get("search").assert_called_with(query="java")

    def test_assert_called_with_never_called(self):
        reg = MockToolRegistry()
        reg.register("search", return_value=[])
        with self.assertRaises(AssertionFailed):
            reg.get("search").assert_called_with(query="python")

    def test_assertion_failed_is_assertion_error(self):
        # AssertionFailed should behave like a normal assertion error so it
        # integrates with test runners that special-case AssertionError.
        self.assertTrue(issubclass(AssertionFailed, AssertionError))

    def test_tool_not_registered_is_key_error(self):
        self.assertTrue(issubclass(ToolNotRegistered, KeyError))


class RegistryManagementTests(unittest.TestCase):
    def test_reset_all(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        reg.call("tool")
        reg.reset_all()
        self.assertEqual(reg.get("tool").call_count, 0)

    def test_reset_keeps_registration(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        reg.call("tool")
        reg.reset_all()
        self.assertTrue(reg.has("tool"))

    def test_unregister(self):
        reg = MockToolRegistry()
        reg.register("tool")
        reg.unregister("tool")
        self.assertFalse(reg.has("tool"))
        self.assertEqual(len(reg), 0)

    def test_unregister_missing(self):
        reg = MockToolRegistry()
        with self.assertRaises(ToolNotRegistered):
            reg.unregister("missing")

    def test_has(self):
        reg = MockToolRegistry()
        reg.register("tool")
        self.assertTrue(reg.has("tool"))
        self.assertFalse(reg.has("missing"))

    def test_tool_names_in_registration_order(self):
        reg = MockToolRegistry()
        reg.register("first")
        reg.register("second")
        self.assertEqual(reg.tool_names(), ["first", "second"])


class DunderTests(unittest.TestCase):
    def test_len(self):
        reg = MockToolRegistry()
        reg.register("a")
        reg.register("b")
        self.assertEqual(len(reg), 2)

    def test_contains(self):
        reg = MockToolRegistry()
        reg.register("tool")
        self.assertIn("tool", reg)
        self.assertNotIn("other", reg)

    def test_context_manager_resets(self):
        reg = MockToolRegistry()
        reg.register("tool", return_value="ok")
        with reg as ctx:
            self.assertIs(ctx, reg)
            reg.call("tool")
        self.assertEqual(reg.get("tool").call_count, 0)


if __name__ == "__main__":
    unittest.main()
