"""tool-mock-registry: Mock tool registry for testing agent tool calls.

This package provides a small, dependency-free toolkit for writing tests
around agent "tool calling" flows. Instead of invoking real side-effecting
tools (web search, sending email, running shell commands, ...) during a test,
you register lightweight mock stand-ins, drive your code under test, and then
make assertions about how those tools were called.

The two public entry points are:

* :class:`MockToolRegistry` -- a named collection of mock tools.
* :class:`MockTool` -- a single mock tool that records every call.

Example::

    from tool_mock_registry import MockToolRegistry

    registry = MockToolRegistry()
    registry.register("search_web", return_value=["result1"])

    result = registry.call("search_web", query="python")
    assert result == ["result1"]

    registry.get("search_web").assert_called_once()
    registry.get("search_web").assert_called_with(query="python")
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

__version__ = "0.1.0"


class ToolNotRegistered(KeyError):
    """Raised when a tool is requested or called but was never registered."""


class AssertionFailed(AssertionError):
    """Raised when a mock-tool assertion (``assert_called*``) does not hold."""


@dataclass
class CallRecord:
    """An immutable record of a single invocation of a :class:`MockTool`.

    Attributes:
        tool_name: Name of the tool that was called.
        args: The keyword arguments the tool was called with.
        result: The value the tool returned, or ``None`` if it raised.
        raised: The exception instance the tool raised, or ``None`` if it
            returned normally.
    """

    tool_name: str
    args: dict[str, Any]
    result: Any
    raised: Optional[BaseException] = None


class MockTool:
    """A single registered mock tool that records every call made to it.

    A ``MockTool`` is callable. Each call is appended to an internal log so
    that you can later assert on the number of calls, the arguments passed,
    and the values returned.

    The behaviour of a call is determined by exactly one of three options,
    checked in this order of precedence:

    1. ``raise_on_call`` -- if set, the tool always raises this exception.
    2. ``side_effect`` -- if set, the tool calls it with the supplied keyword
       arguments and returns its result.
    3. ``return_value`` -- otherwise, the tool returns this fixed value
       (default ``None``).

    Args:
        name: The name the tool is registered under.
        return_value: The value returned when no ``side_effect`` or
            ``raise_on_call`` is configured.
        side_effect: A callable invoked with the call's keyword arguments;
            its return value becomes the tool's return value.
        raise_on_call: An exception instance raised on every call.
    """

    def __init__(
        self,
        name: str,
        return_value: Any = None,
        side_effect: Optional[Callable[..., Any]] = None,
        raise_on_call: Optional[BaseException] = None,
    ) -> None:
        self.name = name
        self._return_value = return_value
        self._side_effect = side_effect
        self._raise_on_call = raise_on_call
        self._calls: list[CallRecord] = []

    def __call__(self, **kwargs: Any) -> Any:
        """Invoke the mock tool, recording the call.

        Args:
            **kwargs: Keyword arguments forwarded to the configured
                ``side_effect`` (if any) and stored on the :class:`CallRecord`.

        Returns:
            The configured ``return_value`` or the ``side_effect`` result.

        Raises:
            BaseException: Whatever was passed as ``raise_on_call``, if set.
        """
        if self._raise_on_call is not None:
            self._calls.append(
                CallRecord(
                    tool_name=self.name,
                    args=kwargs,
                    result=None,
                    raised=self._raise_on_call,
                )
            )
            raise self._raise_on_call
        if self._side_effect is not None:
            result = self._side_effect(**kwargs)
        else:
            result = self._return_value
        self._calls.append(CallRecord(tool_name=self.name, args=kwargs, result=result))
        return result

    @property
    def call_count(self) -> int:
        """The number of times this tool has been called."""
        return len(self._calls)

    @property
    def called(self) -> bool:
        """Whether this tool has been called at least once."""
        return bool(self._calls)

    @property
    def calls(self) -> list[CallRecord]:
        """A copy of the list of recorded calls, oldest first."""
        return list(self._calls)

    @property
    def last_call(self) -> Optional[CallRecord]:
        """The most recent :class:`CallRecord`, or ``None`` if never called."""
        return self._calls[-1] if self._calls else None

    def assert_called(self) -> None:
        """Assert the tool was called at least once.

        Raises:
            AssertionFailed: If the tool was never called.
        """
        if not self._calls:
            raise AssertionFailed(
                f"Expected '{self.name}' to have been called, but it was not."
            )

    def assert_called_once(self) -> None:
        """Assert the tool was called exactly once.

        Raises:
            AssertionFailed: If the tool was called zero times or more than once.
        """
        if self.call_count != 1:
            raise AssertionFailed(
                f"Expected '{self.name}' to be called once, "
                f"but called {self.call_count} times."
            )

    def assert_called_with(self, **expected_kwargs: Any) -> None:
        """Assert the most recent call matched the given keyword arguments.

        Only the keys present in ``expected_kwargs`` are compared; extra
        arguments in the actual call are ignored.

        Args:
            **expected_kwargs: The expected keyword arguments of the last call.

        Raises:
            AssertionFailed: If the tool was never called, or the last call's
                arguments do not match ``expected_kwargs``.
        """
        if not self._calls:
            raise AssertionFailed(f"'{self.name}' was never called.")
        last = self._calls[-1].args
        for k, v in expected_kwargs.items():
            if last.get(k) != v:
                raise AssertionFailed(
                    f"'{self.name}' last called with {k}={last.get(k)!r}, "
                    f"expected {v!r}."
                )

    def assert_not_called(self) -> None:
        """Assert the tool was never called.

        Raises:
            AssertionFailed: If the tool was called at least once.
        """
        if self._calls:
            raise AssertionFailed(
                f"Expected '{self.name}' not to be called, "
                f"but called {self.call_count} times."
            )

    def reset(self) -> None:
        """Clear the recorded call history (configured behaviour is kept)."""
        self._calls.clear()


class MockToolRegistry:
    """Registry of mock tools for testing agent tool-calling flows.

    A registry maps tool names to :class:`MockTool` instances. Register the
    tools your code under test expects, run that code, then assert on how the
    tools were used.

    The registry supports the context-manager protocol; on exit it resets the
    call history of every registered tool (but keeps the tools registered),
    which is handy for isolating phases of a test::

        with registry:
            run_agent_step()
            registry.assert_tool_called("search_web")
        # call history is now cleared, registrations remain

    Example::

        registry = MockToolRegistry()
        registry.register("search_web", return_value=["result1"])
        registry.register("send_email", side_effect=lambda to, body: True)

        result = registry.call("search_web", query="python")
        assert result == ["result1"]

        registry.get("search_web").assert_called_once()
    """

    def __init__(self) -> None:
        self._tools: dict[str, MockTool] = {}

    def register(
        self,
        name: str,
        return_value: Any = None,
        side_effect: Optional[Callable[..., Any]] = None,
        raise_on_call: Optional[BaseException] = None,
    ) -> MockTool:
        """Register (or replace) a mock tool under ``name``.

        Args:
            name: The name to register the tool under. Registering an existing
                name replaces the previous tool.
            return_value: See :class:`MockTool`.
            side_effect: See :class:`MockTool`.
            raise_on_call: See :class:`MockTool`.

        Returns:
            The newly created :class:`MockTool`.
        """
        tool = MockTool(
            name=name,
            return_value=return_value,
            side_effect=side_effect,
            raise_on_call=raise_on_call,
        )
        self._tools[name] = tool
        return tool

    def get(self, name: str) -> MockTool:
        """Return the registered :class:`MockTool` named ``name``.

        Args:
            name: The tool name.

        Returns:
            The registered tool.

        Raises:
            ToolNotRegistered: If no tool is registered under ``name``.
        """
        if name not in self._tools:
            raise ToolNotRegistered(name)
        return self._tools[name]

    def call(self, name: str, **kwargs: Any) -> Any:
        """Call the registered tool ``name`` with ``kwargs`` and return its result.

        Args:
            name: The tool to call.
            **kwargs: Keyword arguments forwarded to the tool.

        Returns:
            The tool's return value.

        Raises:
            ToolNotRegistered: If no tool is registered under ``name``.
        """
        return self.get(name)(**kwargs)

    def unregister(self, name: str) -> None:
        """Remove the tool registered under ``name``.

        Args:
            name: The tool to remove.

        Raises:
            ToolNotRegistered: If no tool is registered under ``name``.
        """
        if name not in self._tools:
            raise ToolNotRegistered(name)
        del self._tools[name]

    def has(self, name: str) -> bool:
        """Return whether a tool is registered under ``name``."""
        return name in self._tools

    def tool_names(self) -> list[str]:
        """Return the list of registered tool names, in registration order."""
        return list(self._tools.keys())

    def reset_all(self) -> None:
        """Clear the call history of every registered tool."""
        for tool in self._tools.values():
            tool.reset()

    def all_calls(self) -> list[CallRecord]:
        """Return every recorded call across all tools.

        Note:
            Calls are grouped per tool (in registration order), not globally
            sorted by time.
        """
        result: list[CallRecord] = []
        for tool in self._tools.values():
            result.extend(tool.calls)
        return result

    def assert_tool_called(self, name: str) -> None:
        """Assert the named tool was called at least once.

        Raises:
            ToolNotRegistered: If no tool is registered under ``name``.
            AssertionFailed: If the tool was never called.
        """
        self.get(name).assert_called()

    def assert_tool_not_called(self, name: str) -> None:
        """Assert the named tool was never called.

        Raises:
            ToolNotRegistered: If no tool is registered under ``name``.
            AssertionFailed: If the tool was called at least once.
        """
        self.get(name).assert_not_called()

    def __enter__(self) -> "MockToolRegistry":
        return self

    def __exit__(self, *args: Any) -> None:
        self.reset_all()

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: object) -> bool:
        return name in self._tools


__all__ = [
    "MockToolRegistry",
    "MockTool",
    "CallRecord",
    "ToolNotRegistered",
    "AssertionFailed",
    "__version__",
]
