# Coding Conventions

**Analysis Date:** 2026-03-11

## Naming Patterns

**Files:**
- Pure Python: `snake_case.py` (e.g., `connector_manager.py`, `trading_core.py`)
- Cython implementation: `module_name.pyx` (e.g., `pubsub.pyx`, `limit_order.pyx`)
- Cython declarations: `module_name.pxd` (e.g., paired with .pyx files)
- Tests: `test_module_name.py` (e.g., `test_trading_core.py`, `test_pubsub.py`)
- Test mocks: `mock_resource_name.py` (e.g., `mock_events.py`, `mock_connector.py`)

**Functions/Methods:**
- Regular functions and methods: `snake_case()` (e.g., `create_connector()`, `get_balance()`)
- Private/internal methods: `_leading_underscore()` (e.g., `_update_balances()`, `_create_config_adapter_from_dict()`)
- Cython C-level methods: `c_method_name()` prefix (e.g., `c_add_listener()`, `c_get_listeners()`)
- Async functions: same `snake_case()` with `async` keyword (e.g., `async def update_connector_balances()`)

**Classes:**
- `PascalCase` (e.g., `ConnectorManager`, `TradingCore`, `IsolatedAsyncioWrapperTestCase`)
- Test classes: typically `<ComponentName>Test` (e.g., `PubSubTest`, `ConnectorManagerTest`)
- Exception classes: inherit from `Exception` (e.g., `InvalidScriptModule`)

**Variables/Constants:**
- Instance variables: `snake_case` (e.g., `self.connectors`, `self.client_config_map`)
- Module-level constants: `UPPER_CASE` (e.g., `KILL_TIMEOUT = 20.0`, `ADD_LISTENER_GC_PROBABILITY = 0.005`)
- Local constants/utilities: `s_lower_case` prefix (e.g., `s_decimal_0`, `s_logger`, `class_logger`)

## Code Style

**Formatting:**
- Tool: Black (configured in `pyproject.toml`)
- Line length: 120 characters (configured in `.flake8` and `pyproject.toml`)
- Include trailing commas in multi-line constructs

**Linting:**
- Tool: Flake8
- Configuration: `.flake8`
- Ignored rules: E251 (unexpected spaces around keyword/parameter equals), E501 (line too long), E702 (multiple statements on one line), W504/W503 (line break before/after binary operator)
- Cython files (.pyx, .pxd): Additional ignores for E225, E226, E251, E999

**Code Formatting in pyproject.toml:**
```
[tool.black]
line-length = 120
include = '\.pyi?$'

[tool.isort]
line_length = 120
multi_line_output = 3  # Vertical hanging indent
include_trailing_comma = true
use_parentheses = true
ensure_newline_before_comments = true
combine_as_imports = true
```

## Import Organization

**Order (enforced by isort):**
1. Standard library imports (e.g., `asyncio`, `logging`, `sys`)
2. Third-party imports (e.g., `sqlalchemy`, `aiohttp`, `pydantic`)
3. Local/relative imports (e.g., `from hummingbot...`)

**Pattern from `hummingbot/core/trading_core.py`:**
```python
import asyncio
import importlib
import inspect
import logging
import sys
import time
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Type, Union

from sqlalchemy.orm import Query, Session

from hummingbot.client.config.client_config_map import ClientConfigMap
from hummingbot.client.config.config_helpers import ClientConfigAdapter, get_strategy_starter_file
from hummingbot.connector.exchange_base import ExchangeBase
# ... more hummingbot imports
```

**Type Hints:**
- Required for all new code
- Use typing module: `from typing import Optional, Dict, List, Callable, etc.`
- Example from `hummingbot/core/connector_manager.py`:
```python
def create_connector(self,
                     connector_name: str,
                     trading_pairs: List[str],
                     trading_required: bool = True,
                     api_keys: Optional[Dict[str, str]] = None) -> ExchangeBase:
```

## Error Handling

**Patterns:**
- Catch specific exceptions when possible, fall back to `Exception` for broad error handling
- Log errors with context using the instance logger
- Raise custom exceptions when appropriate (e.g., `InvalidScriptModule`, `ValueError`)
- Always include descriptive error messages

**Example from `hummingbot/core/connector_manager.py`:**
```python
try:
    connector = connector_class(**init_params)
except Exception as e:
    self._logger.error(f"Failed to create connector {connector_name}: {e}")
    raise
```

**Logging Pattern:**
- Get logger as class method: `self._logger = logging.getLogger(__name__)`
- Or use module-level logger initialized once: `s_logger = logging.getLogger(__name__)`
- Log levels: `debug()`, `info()`, `warning()`, `error()`
- Include exception info when logging errors: `self._logger.error(msg, exc_info=True)`

## Logging

**Framework:** Python's standard `logging` module

**Patterns from codebase:**
- Module-level logger with caching:
```python
s_logger = None

class SomeClass:
    @classmethod
    def logger(cls) -> HummingbotLogger:
        global s_logger
        if s_logger is None:
            s_logger = logging.getLogger(__name__)
        return s_logger
```

- Instance logger:
```python
def __init__(self):
    self._logger = logging.getLogger(__name__)
```

- Log usage:
```python
self._logger.info(f"Created connector: {connector_name}")
self._logger.warning(f"Connector {connector_name} already exists")
self._logger.error(f"Failed to create connector {connector_name}: {e}")
```

## Comments

**When to Comment:**
- Explain non-obvious logic or design decisions
- Document complex algorithms or workarounds
- Mark TODO/FIXME items (e.g., `# TODO: implement this method correctly for the connector`)
- Avoid stating the obvious (code should be self-documenting)

**Patterns from codebase:**
```python
# TODO: Should we force hummingbot to be included?
# TODO: implement this method correctly for the connector

# Example from pubsub.pyx explaining design:
"""
PubSub with weak references. This avoids the lapsed listener problem by periodically
performing GC on dead event listener.
"""

# Example of design rationale comment:
# This assumes c_add_listener() is called frequently and so it doesn't
# make sense to do the GC every time.
```

**Docstrings:**
- Use triple-quoted strings for class and method docstrings
- Include `Args`, `Returns`, and optionally `Raises` sections
- Example from `hummingbot/core/connector_manager.py`:
```python
def create_connector(self,
                     connector_name: str,
                     trading_pairs: List[str],
                     trading_required: bool = True,
                     api_keys: Optional[Dict[str, str]] = None) -> ExchangeBase:
    """
    Create and initialize a connector.

    Args:
        connector_name: Name of the connector (e.g., 'binance', 'kucoin')
        trading_pairs: List of trading pairs to support
        trading_required: Whether this connector will be used for trading
        api_keys: Optional API keys dict

    Returns:
        ExchangeBase: Initialized connector instance
    """
```

## Function Design

**Size Guidelines:**
- Keep functions focused on single responsibility
- Aim for under 50 lines for most functions
- Complex logic broken into smaller helper functions

**Parameters:**
- Prefer named parameters for optional/configurable values
- Use type hints for all parameters
- Limit to 4-5 parameters; use objects for more complex data

**Return Values:**
- Always specify return type hint
- Return simple types (primitives, built-in collections, dataclasses)
- Use `Optional[Type]` for nullable returns
- Return empty collections (`[]`, `{}`) instead of `None` when semantically appropriate

**Example from `hummingbot/core/connector_manager.py`:**
```python
def get_connector(self, connector_name: str) -> Optional[ExchangeBase]:
    """Get a connector by name."""
    return self.connectors.get(connector_name)

def get_all_connectors(self) -> Dict[str, ExchangeBase]:
    """Get all active connectors."""
    return self.connectors.copy()
```

## Module Design

**Exports:**
- Use public method/class names without leading underscore for public API
- Use `_leading_underscore` for internal/private members
- Class variables that represent state: public without underscore (e.g., `self.connectors`, `self.client_config_map`)
- Class variables for caching/internal state: can use underscore (e.g., `self._logger`, `self._metrics_collectors`)

**Barrel Files:**
- Use `__init__.py` for module namespacing
- Can be empty (`__init__.py` with just `# noqa`) or import/export key classes
- Example: `hummingbot/core/__init__.py` is empty
- Subpackages have their own `__init__.py` for organization

## Async/Await Patterns

**Naming:**
- Async functions: use `async def` with normal `snake_case()` name
- No special naming prefix (e.g., not `async_function_name()`)

**Usage:**
- Use `await` when calling async functions
- Use `asyncio.run()`, `loop.run_until_complete()`, or `self.local_event_loop.run_until_complete()` in tests
- Heavy use of `asyncio.sleep()` for timing operations

**Example from async code:**
```python
async def update_connector_balances(self, connector_name: str):
    """Update balances for a specific connector."""
    connector = self.get_connector(connector_name)
    if connector:
        await connector._update_balances()
```

## Constants and Enumerations

**Enums:**
- Use `from enum import Enum`
- Inherit from `Enum` for type-safe constants
- Example from `hummingbot/core/trading_core.py`:
```python
class StrategyType(Enum):
    SCRIPT = "script"
    REGULAR = "regular"
    V2 = "v2"
```

**Decimal Numbers:**
- Use `Decimal` type for financial calculations
- Module-level constant: `s_decimal_0 = Decimal("0")`
- Example:
```python
from decimal import Decimal
self.balances = {
    "BTC": Decimal("1.0"),
    "USDT": Decimal("10000.0")
}
```

---

*Convention analysis: 2026-03-11*
