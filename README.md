# tool-mock-registry

[![CI](https://github.com/MukundaKatta/tool-mock-registry/actions/workflows/ci.yml/badge.svg)](https://github.com/MukundaKatta/tool-mock-registry/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Mock tool registry for testing agent tool-calling flows. **Zero dependencies. Python 3.10+.**

When you build an LLM agent, your code typically dispatches "tool calls" (web
search, sending email, running a query, ...) by name. In tests you usually do
not want those tools to actually run. `tool-mock-registry` lets you register
lightweight, recording stand-ins for those tools, drive your code under test,
and then assert on exactly how each tool was called — much like
`unittest.mock`, but organized around a named registry of tools.

## Why

- **No real side effects** in tests — register fakes that return canned values
  or run a small `side_effect`.
- **Built-in call recording** — every invocation is logged with its arguments
  and result.
- **Readable assertions** — `assert_called`, `assert_called_once`,
  `assert_called_with`, `assert_not_called`.
- **Zero runtime dependencies** and a `py.typed` marker so type checkers see
  the annotations.

## Install

From source (until published to PyPI):

```bash
pip install git+https://github.com/MukundaKatta/tool-mock-registry.git
```

Or clone and install in editable mode:

```bash
git clone https://github.com/MukundaKatta/tool-mock-registry.git
cd tool-mock-registry
pip install -e .
```

## Quick start

```python
from tool_mock_registry import MockToolRegistry

# Register the tools your agent expects.
registry = MockToolRegistry()
registry.register("search_web", return_value=["python docs", "pep 8"])
registry.register("send_email", side_effect=lambda to, body: {"ok": True})

# --- inside the code under test, tools are dispatched by name ---
results = registry.call("search_web", query="python style guide")
assert results == ["python docs", "pep 8"]

registry.call("send_email", to="dev@example.com", body="See attached.")

# --- assertions ---
registry.assert_tool_called("search_web")
registry.get("search_web").assert_called_once()
registry.get("search_web").assert_called_with(query="python style guide")
registry.get("send_email").assert_called_with(to="dev@example.com")
```

### Simulating failures

```python
registry.register("flaky_api", raise_on_call=TimeoutError("upstream timeout"))

try:
    registry.call("flaky_api")
except TimeoutError:
    pass

# The failed call is still recorded.
record = registry.get("flaky_api").last_call
assert isinstance(record.raised, TimeoutError)
```

### Resetting between phases

`MockToolRegistry` is a context manager. On exit it clears every tool's call
history (registrations are kept), which is convenient for isolating steps:

```python
with registry:
    run_agent_step_one()
    registry.assert_tool_called("search_web")
# call history cleared here; tools stay registered

run_agent_step_two()
```

## API

### `MockToolRegistry`

| Member | Description |
| --- | --- |
| `register(name, return_value=None, side_effect=None, raise_on_call=None)` | Register (or replace) a mock tool. Returns the `MockTool`. |
| `get(name)` | Return the registered `MockTool`. Raises `ToolNotRegistered` if absent. |
| `call(name, **kwargs)` | Call a registered tool and return its result. |
| `unregister(name)` | Remove a registered tool. Raises `ToolNotRegistered` if absent. |
| `has(name)` / `name in registry` | Whether a tool is registered. |
| `tool_names()` | List of registered names, in registration order. |
| `len(registry)` | Number of registered tools. |
| `reset_all()` | Clear every tool's call history. |
| `all_calls()` | All recorded `CallRecord`s across tools. |
| `assert_tool_called(name)` / `assert_tool_not_called(name)` | Registry-level call assertions. |
| `with registry: ...` | On exit, calls `reset_all()`. |

### `MockTool`

Behaviour precedence on call: `raise_on_call` → `side_effect` → `return_value`.

| Member | Description |
| --- | --- |
| `tool(**kwargs)` | Invoke the tool; records the call. |
| `call_count` | Number of times called. |
| `called` | Whether it was called at least once. |
| `calls` | Copy of the list of `CallRecord`s (oldest first). |
| `last_call` | Most recent `CallRecord`, or `None`. |
| `assert_called()` | Assert called at least once. |
| `assert_called_once()` | Assert called exactly once. |
| `assert_called_with(**kwargs)` | Assert the last call matched the given kwargs (extra args ignored). |
| `assert_not_called()` | Assert never called. |
| `reset()` | Clear this tool's call history. |

### `CallRecord`

A dataclass with `tool_name`, `args` (the call kwargs), `result`, and `raised`
(the exception instance, or `None`).

### Exceptions

- `ToolNotRegistered` — a `KeyError` raised for unknown tool names.
- `AssertionFailed` — an `AssertionError` raised when an assertion does not hold.

## Development

The package and its tests have **no third-party dependencies**. Run the test
suite with the standard library:

```bash
python -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
