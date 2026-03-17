"""
Tests for ShadowCommand CLI mixin.

Tests the 'shadow status' command functionality for shadow mode monitoring.
"""
from test.isolated_asyncio_wrapper_test_case import IsolatedAsyncioWrapperTestCase
from test.mock.mock_cli import CLIMockingAssistant
from unittest.mock import MagicMock, patch

from hummingbot.client.config.client_config_map import ClientConfigMap
from hummingbot.client.config.config_helpers import ClientConfigAdapter, read_system_configs_from_yml
from hummingbot.client.hummingbot_application import HummingbotApplication


class MockShadowSignal:
    """Mock ShadowSignal for testing."""

    def __init__(self, signal_type: str, timestamp: int):
        self.signal_type = signal_type
        self.timestamp = timestamp


class MockShadowRecorder:
    """Mock ShadowSignalRecorder for testing."""

    def __init__(self, signals=None):
        self._signals = signals or []
        self._signal_count = len(self._signals)

    def get_signal_count(self, controller_id: str) -> int:
        return self._signal_count

    def get_recent_signals(self, controller_id: str, limit: int = 100):
        return self._signals[:limit]


class TestShadowCommand(IsolatedAsyncioWrapperTestCase):
    """Test cases for ShadowCommand mixin."""

    @patch("hummingbot.core.utils.trading_pair_fetcher.TradingPairFetcher")
    @patch("hummingbot.core.gateway.gateway_http_client.GatewayHttpClient.start_monitor")
    @patch("hummingbot.client.hummingbot_application.HummingbotApplication.mqtt_start")
    async def asyncSetUp(self, mock_mqtt_start, mock_gateway_start, mock_trading_pair_fetcher):
        await read_system_configs_from_yml()
        self.client_config_map = ClientConfigAdapter(ClientConfigMap())
        self.app = HummingbotApplication(client_config_map=self.client_config_map)
        self.cli_mock_assistant = CLIMockingAssistant(self.app.app)
        self.cli_mock_assistant.start()

    def tearDown(self) -> None:
        self.cli_mock_assistant.stop()
        super().tearDown()

    def check_substring_in_logs(self, substring: str) -> bool:
        """Check if substring appears in any log entry."""
        for log in self.cli_mock_assistant._log_calls:
            if substring in log:
                return True
        return False

    async def test_shadow_status_no_strategy_running(self):
        """Test shadow_status outputs 'No strategy running' when no strategy active."""
        # Ensure no strategy is running
        self.app.trading_core.strategy = None

        # Call shadow_status
        self.app.shadow_status()

        # Verify output
        self.assertTrue(
            self.cli_mock_assistant.check_log_called_with("No strategy running.")
        )

    async def test_shadow_status_no_shadow_recorder(self):
        """Test shadow_status outputs 'Shadow mode not available' when strategy lacks _shadow_recorder."""
        # Create mock strategy without shadow recorder
        mock_strategy = MagicMock()
        mock_strategy._executor_orchestrator = MagicMock()
        del mock_strategy._executor_orchestrator._shadow_recorder  # Ensure no shadow recorder
        mock_strategy.controllers = {"test_controller": MagicMock()}
        # Remove _shadow_recorder from controller too
        del mock_strategy.controllers["test_controller"]._shadow_recorder
        self.app.trading_core.strategy = mock_strategy

        # Call shadow_status
        self.app.shadow_status()

        # Verify output
        self.assertTrue(
            self.cli_mock_assistant.check_log_called_with("Shadow mode not available for current strategy.")
        )

    async def test_shadow_status_shows_total_count(self):
        """Test shadow_status shows total signals count when recorder available."""
        # Create mock strategy with shadow recorder
        mock_recorder = MockShadowRecorder()
        mock_recorder._signal_count = 42

        mock_controller = MagicMock()
        mock_controller._shadow_recorder = mock_recorder

        mock_strategy = MagicMock()
        mock_strategy._executor_orchestrator = MagicMock()
        mock_strategy._executor_orchestrator._shadow_recorder = mock_recorder
        mock_strategy.controllers = {"test_controller": mock_controller}
        self.app.trading_core.strategy = mock_strategy

        # Call shadow_status
        self.app.shadow_status()

        # Verify total count is displayed
        self.assertTrue(
            self.check_substring_in_logs("Total Signals Logged: 42"),
            "Total signals count should be displayed"
        )

    async def test_shadow_status_shows_long_short_breakdown(self):
        """Test shadow_status shows recent long/short breakdown."""
        # Create signals with mixed types
        signals = [
            MockShadowSignal("long", 1710590400000),
            MockShadowSignal("short", 1710590300000),
            MockShadowSignal("long", 1710590200000),
            MockShadowSignal("long", 1710590100000),
            MockShadowSignal("short", 1710590000000),
        ]
        mock_recorder = MockShadowRecorder(signals)
        mock_recorder._signal_count = 5

        mock_controller = MagicMock()
        mock_controller._shadow_recorder = mock_recorder

        mock_strategy = MagicMock()
        mock_strategy._executor_orchestrator = MagicMock()
        mock_strategy._executor_orchestrator._shadow_recorder = mock_recorder
        mock_strategy.controllers = {"test_controller": mock_controller}
        self.app.trading_core.strategy = mock_strategy

        # Call shadow_status
        self.app.shadow_status()

        # Verify long/short breakdown is displayed
        # 3 longs, 2 shorts
        self.assertTrue(
            self.check_substring_in_logs("Long:  3"),
            "Long count should be displayed"
        )
        self.assertTrue(
            self.check_substring_in_logs("Short: 2"),
            "Short count should be displayed"
        )

    async def test_shadow_status_shows_last_signal_timestamp(self):
        """Test shadow_status shows last signal timestamp in human-readable format."""
        # Create signal with known timestamp
        # 2024-03-16 12:00:00 UTC = 1710590400000 milliseconds
        signals = [MockShadowSignal("long", 1710590400000)]
        mock_recorder = MockShadowRecorder(signals)
        mock_recorder._signal_count = 1

        mock_controller = MagicMock()
        mock_controller._shadow_recorder = mock_recorder

        mock_strategy = MagicMock()
        mock_strategy._executor_orchestrator = MagicMock()
        mock_strategy._executor_orchestrator._shadow_recorder = mock_recorder
        mock_strategy.controllers = {"test_controller": mock_controller}
        self.app.trading_core.strategy = mock_strategy

        # Call shadow_status
        self.app.shadow_status()

        # Check that "Last Signal:" is present in logs (format depends on timezone)
        self.assertTrue(
            self.check_substring_in_logs("Last Signal: 2024-03-16"),
            "Last signal timestamp should be displayed"
        )

    async def test_shadow_status_includes_header(self):
        """Test shadow_status includes '[SHADOW MODE]' header."""
        # Create empty recorder
        mock_recorder = MockShadowRecorder()
        mock_recorder._signal_count = 0

        mock_controller = MagicMock()
        mock_controller._shadow_recorder = mock_recorder

        mock_strategy = MagicMock()
        mock_strategy._executor_orchestrator = MagicMock()
        mock_strategy._executor_orchestrator._shadow_recorder = mock_recorder
        mock_strategy.controllers = {"test_controller": mock_controller}
        self.app.trading_core.strategy = mock_strategy

        # Call shadow_status
        self.app.shadow_status()

        # Check header is present
        self.assertTrue(
            self.check_substring_in_logs("[SHADOW MODE]"),
            "[SHADOW MODE] header should be displayed"
        )

    async def test_shadow_status_suggests_pandas_analysis(self):
        """Test shadow_status suggests pandas.read_sql for full analysis."""
        # Create empty recorder
        mock_recorder = MockShadowRecorder()
        mock_recorder._signal_count = 0

        mock_controller = MagicMock()
        mock_controller._shadow_recorder = mock_recorder

        mock_strategy = MagicMock()
        mock_strategy._executor_orchestrator = MagicMock()
        mock_strategy._executor_orchestrator._shadow_recorder = mock_recorder
        mock_strategy.controllers = {"test_controller": mock_controller}
        self.app.trading_core.strategy = mock_strategy

        # Call shadow_status
        self.app.shadow_status()

        # Check pandas suggestion is present
        self.assertTrue(
            self.check_substring_in_logs("pandas.read_sql"),
            "pandas.read_sql suggestion should be displayed"
        )

    async def test_shadow_status_no_signals_yet(self):
        """Test shadow_status shows 'No signals yet' when no signals recorded."""
        # Create empty recorder
        mock_recorder = MockShadowRecorder([])
        mock_recorder._signal_count = 0

        mock_controller = MagicMock()
        mock_controller._shadow_recorder = mock_recorder

        mock_strategy = MagicMock()
        mock_strategy._executor_orchestrator = MagicMock()
        mock_strategy._executor_orchestrator._shadow_recorder = mock_recorder
        mock_strategy.controllers = {"test_controller": mock_controller}
        self.app.trading_core.strategy = mock_strategy

        # Call shadow_status
        self.app.shadow_status()

        # Check "No signals yet" message
        self.assertTrue(
            self.check_substring_in_logs("No signals yet"),
            "'No signals yet' should be displayed"
        )
