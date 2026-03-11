# Testing Patterns

**Analysis Date:** 2026-03-11

## Test Framework

**Runner:**
- pytest
- Configuration: `pyproject.toml` with `[tool.pytest.ini_options]`
- AsyncIO fixture scope: "function" (each async test gets isolated event loop)

**Assertion Library:**
- Python's built-in `unittest.TestCase` assertions (inherited from test base classes)
- Methods: `assertEqual()`, `assertIn()`, `assertNotEqual()`, `assertTrue()`, `assertFalse()`, `assertRaises()`, etc.

**Run Commands:**
```bash
# Run all tests with coverage
make test
# Equivalent to:
coverage run -m pytest --ignore="test/mock" --ignore="test/hummingbot/connector/exchange/ndax/" ...

# Run coverage report
make run_coverage

# View coverage report
make report_coverage

# Run specific test file
pytest test/hummingbot/core/test_pubsub.py

# Run with verbose output
pytest -v test/hummingbot/core/
```

## Test File Organization

**Location:**
- Co-located with source code under `test/` directory
- Test directory mirrors source structure exactly
- Example: source `hummingbot/core/trading_core.py` → test `test/hummingbot/core/test_trading_core.py`

**Naming:**
- Test files: `test_<module_name>.py`
- Test classes: `<ClassName>Test` (e.g., `PubSubTest`, `ConnectorManagerTest`)
- Test methods: `test_<what_is_being_tested>()` (e.g., `test_create_paper_trade_connector()`, `test_add_listeners()`)

**Structure:**
```
test/
├── hummingbot/
│   ├── core/
│   │   ├── __init__.py
│   │   ├── test_pubsub.py
│   │   ├── test_network_base.py
│   │   ├── test_trading_core.py
│   │   ├── web_assistant/
│   │   │   ├── test_ws_assistant.py
│   │   │   └── test_rest_assistant.py
│   │   └── ...
│   └── ...
├── mock/
│   ├── __init__.py
│   ├── mock_events.py
│   ├── mock_connector.py
│   └── ...
├── isolated_asyncio_wrapper_test_case.py
└── logger_mixin_for_test.py
```

## Test Structure

**Base Classes:**
All tests inherit from one of three base classes in `test/isolated_asyncio_wrapper_test_case.py`:

1. **IsolatedAsyncioWrapperTestCase** (primary for async code):
   - Extends `unittest.IsolatedAsyncioTestCase`
   - Each test method gets an isolated asyncio event loop
   - Provides helper methods for async operations

2. **LocalClassEventLoopWrapperTestCase**:
   - For tests that manage event loop at class level
   - Single event loop for all test methods in class

3. **LocalTestEventLoopWrapperTestCase**:
   - For tests that manage event loop at method level
   - New event loop created for each test method

**Suite Organization:**
```python
# From test/hummingbot/core/test_pubsub.py
class PubSubTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pubsub = PubSub()
        self.listener_zero = EventLogger()
        self.event_tag_zero = MockEventType.EVENT_ZERO
        self.event = MockEvent(payload=1)

    def test_get_listeners_no_listeners(self):
        listeners_count = len(self.pubsub.get_listeners(self.event_tag_zero))
        self.assertEqual(0, listeners_count)

    def test_add_listeners(self):
        self.pubsub.add_listener(self.event_tag_zero, self.listener_zero)
        listeners = self.pubsub.get_listeners(self.event_tag_zero)
        self.assertEqual(1, len(listeners))
        self.assertIn(self.listener_zero, listeners)
```

**Async Test Pattern:**
```python
# From test/hummingbot/core/web_assistant/test_ws_assistant.py
class WSAssistantTest(IsolatedAsyncioWrapperTestCase):

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()

    def setUp(self) -> None:
        super().setUp()

    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.aiohttp_client_session = aiohttp.ClientSession()
        self.ws_assistant = WSAssistant(...)

    async def asyncTearDown(self) -> None:
        await self.aiohttp_client_session.close()
        await super().asyncTearDown()

    async def test_connect(self):
        # Test async code here
        await self.ws_assistant.connect(ws_url, ping_timeout=10)
        # Assert results
```

**Setup/Teardown Patterns:**
- `setUpClass()` / `tearDownClass()`: Class-level setup (happens once per test class)
- `setUp()` / `tearDown()`: Method-level setup (happens before/after each test method)
- `asyncSetUp()` / `asyncTearDown()`: Async setup/teardown (for IsolatedAsyncioWrapperTestCase)

**Example Setup with mocking:**
```python
# From test/hummingbot/core/test_connector_manager.py
def setUp(self):
    """Set up test fixtures"""
    super().setUp()

    # Create mock client config
    self.client_config = ClientConfigMap()
    self.client_config_adapter = ClientConfigAdapter(self.client_config)

    # Create connector manager instance
    self.connector_manager = ConnectorManager(self.client_config_adapter)

    # Create mock connector
    self.mock_connector = Mock(spec=ExchangeBase)
    self.mock_connector.ready = True
    self.mock_connector.get_balance.return_value = Decimal("1.0")
    self.mock_connector.cancel_all = AsyncMock(return_value=None)
```

## Mocking

**Framework:** `unittest.mock` module

**Key Classes:**
- `Mock`: Basic mock object
- `MagicMock`: Mock with magic methods
- `AsyncMock`: Mock for async functions
- `patch`: Context manager or decorator to replace objects during tests
- `PropertyMock`: Mock object properties

**Patterns:**

**Using Mock spec:**
```python
self.mock_connector = Mock(spec=ExchangeBase)
self.mock_connector.ready = True
self.mock_connector.get_balance.return_value = Decimal("1.0")
```

**Using AsyncMock:**
```python
self.mock_connector.cancel_all = AsyncMock(return_value=None)
# Or in async test:
await self.mock_connector.cancel_all()
```

**Using @patch decorator:**
```python
@patch("hummingbot.core.connector_manager.create_paper_trade_market")
def test_create_paper_trade_connector(self, mock_create_paper_trade):
    mock_create_paper_trade.return_value = self.mock_connector
    connector = self.connector_manager.create_connector(...)
    mock_create_paper_trade.assert_called_once_with(...)
```

**Patch with multiple mocks:**
```python
@patch("hummingbot.core.connector_manager.get_connector_class")
@patch("hummingbot.core.connector_manager.Security")
@patch("hummingbot.core.connector_manager.AllConnectorSettings")
def test_create_live_connector(self, mock_settings, mock_security, mock_get_class):
    # Mocks are passed in reverse order of @patch decorators
    mock_security.api_keys.return_value = {"api_key": "test"}
    # ... test code
```

**What to Mock:**
- External service calls (API, network, databases)
- Heavy computation or slow operations
- Third-party dependencies
- File system operations
- Objects with complex dependencies

**What NOT to Mock:**
- Objects you're directly testing
- Simple business logic that's quick to execute
- The actual method being tested (only mock its dependencies)

## Fixtures and Factories

**Test Data:**
- Create simple test objects directly in `setUp()`
- Use Mock objects for external dependencies
- Example fixture objects in `test/mock/`:

**From test/mock/mock_events.py:**
```python
class MockEventType(Enum):
    EVENT_ZERO = 0
    EVENT_ONE = 1

class MockEvent(NamedTuple):
    payload: int
```

**Custom Mock Factory (from test setup):**
```python
# In setUp, create reusable mocks:
self.mock_connector = Mock(spec=ExchangeBase)
self.mock_connector.ready = True
self.mock_connector.trading_pairs = ["BTC-USDT"]
self.mock_connector.get_balance.return_value = Decimal("1.0")
```

**Location:**
- Simple fixtures: inline in `setUp()`
- Reusable mocks: `test/mock/mock_*.py`
- Each mock file is self-contained module (e.g., `mock_events.py`, `mock_connector.py`)

## Coverage

**Requirements:**
- Target: 80% coverage minimum for new code
- Configured via: coverage (Python package)
- Measurement: `coverage run -m pytest ...`

**View Coverage:**
```bash
# Generate coverage report
coverage run -m pytest test/hummingbot/core/test_trading_core.py
coverage report

# Generate HTML coverage report
coverage html
# Open htmlcov/index.html in browser
```

**Coverage Configuration:**
```bash
# From Makefile
make run_coverage          # Run tests and generate coverage report
make report_coverage       # View existing coverage report
```

## Test Types

**Unit Tests:**
- Scope: Single function/method in isolation
- Mock all external dependencies
- Fast execution (milliseconds)
- Example: `test/hummingbot/core/test_pubsub.py` tests PubSub listener management in isolation

**Integration Tests:**
- Scope: Multiple components working together
- May use real databases, file systems, or network mocks (via aioresponses)
- Moderate execution time (seconds)
- Example: `test/hummingbot/core/test_trading_core.py` tests TradingCore with multiple connectors

**E2E Tests:**
- Not used in current test suite
- Would test complete trading workflows
- Typically run separately against live or sandbox environments

## Common Patterns

**Async Testing:**
```python
# Using async test method
async def test_update_network_status(self):
    """Test that network status updates correctly"""
    sample = SampleNetwork()
    sample.check_network_interval = 0.1
    sample.start()

    await asyncio.sleep(0.2)
    self.assertEqual(sample.network_status, NetworkStatus.CONNECTED)
```

**Using run_async_with_timeout helper:**
```python
# In sync test method, run async code with timeout
def test_something(self):
    result = self.run_async_with_timeout(
        coroutine=some_async_function(),
        timeout=1.0
    )
    self.assertEqual(result, expected_value)
```

**Error Testing:**
```python
# Test exception is raised
def test_invalid_connector_raises(self):
    with self.assertRaises(ValueError) as context:
        self.connector_manager.get_connector("nonexistent")
    self.assertIn("not found", str(context.exception))

# Test in async context
async def test_error_handling(self):
    with self.assertRaises(asyncio.TimeoutError):
        await self.ws_assistant.wait_for_response(timeout=0.01)
```

**Weak Reference Testing (from test_pubsub.py):**
```python
# Test garbage collection of listeners
import gc
import weakref

def test_lapsed_listener_remove_on_get_listeners(self):
    self.pubsub.add_listener(self.event_tag_zero, self.listener_zero)
    self.listener_zero = None  # remove strong reference
    gc.collect()
    listeners = self.pubsub.get_listeners(self.event_tag_zero)
    self.assertEqual(0, len(listeners))  # Weak reference cleaned up
```

**Mock Assertions:**
```python
# Verify mock was called correctly
mock_create_paper_trade.assert_called_once_with(
    "binance",
    ["BTC-USDT", "ETH-USDT"]
)

# Verify mock was called multiple times
self.mock_connector.set_balance.assert_any_call("BTC", Decimal("1.0"))
self.mock_connector.set_balance.assert_any_call("USDT", Decimal("10000.0"))

# Verify mock was called
mock_disconnect.assert_called()
```

**Logger Testing (using LoggerMixinForTest):**
```python
# From test/test_logger_mixin_for_test.py
from test.logger_mixin_for_test import LoggerMixinForTest, LogLevel

class MyTestCase(unittest.TestCase):
    def setUp(self):
        self.logger = LoggerMixinForTest()

    def test_logging(self):
        self.logger.log_records = []
        record = LogRecord(name="test", level=LogLevel.INFO, pathname="",
                          lineno=0, msg="test message", args=None, exc_info=None)
        self.logger.handle(record)

        # Check if message was logged
        self.assertTrue(self.logger.is_logged(LogLevel.INFO, "test message"))
        # Check partial match
        self.assertTrue(self.logger.is_partially_logged(LogLevel.INFO, "test"))
```

## Special Utilities

**IsolatedAsyncioWrapperTestCase Helpers:**
- `run_async_with_timeout(coroutine, timeout=1.0)`: Run async code in sync test
- `await_task_completion(task_name)`: Wait for named background task to complete
- Automatic event loop isolation between tests

**LoggerMixinForTest:**
- Set up in `test/logger_mixin_for_test.py`
- Provides: `is_logged()`, `is_partially_logged()`, `wait_for_logged()` for logger assertion
- Used to verify logging output in tests

**NetworkMockingAssistant:**
- From `hummingbot/connector/test_support/network_mocking_assistant.py`
- Used with aiohttp mocking for REST/WebSocket tests
- Example: `test/hummingbot/core/web_assistant/test_ws_assistant.py`

---

*Testing analysis: 2026-03-11*
