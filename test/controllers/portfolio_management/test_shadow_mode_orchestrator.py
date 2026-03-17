"""Tests for ShadowModeOrchestrator and ShadowSignalRecorder (SHADOW-01, SHADOW-02).

Tests shadow mode functionality:
- ShadowSignalRecorder logs signals with slippage and fill probability
- ShadowModeOrchestrator intercepts CreateExecutorAction in shadow mode
- Passthrough behavior in testnet/live modes

Requirements covered:
- SHADOW-01: Generate signals without executing
- SHADOW-02: Log comprehensive signal data
"""
import uuid
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest


class MockShadowSignal:
    """Mock ShadowSignal for testing without SQLAlchemy mapper configuration."""

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)


# =============================================================================
# TestShadowSignalRecorder - Tests for signal recording
# =============================================================================

class TestShadowSignalRecorder:
    """Tests for ShadowSignalRecorder database persistence."""

    @pytest.fixture
    def mock_sql_manager(self):
        """Mock SQLConnectionManager with session context."""
        mock_manager = MagicMock()
        mock_session = MagicMock()
        mock_context = MagicMock()
        mock_context.__enter__ = MagicMock(return_value=mock_session)
        mock_context.__exit__ = MagicMock(return_value=False)
        mock_manager.get_new_session.return_value = mock_context
        return mock_manager

    @pytest.fixture
    def recorder(self, mock_sql_manager):
        """Create ShadowSignalRecorder with mock SQL manager and patched ShadowSignal."""
        with patch('controllers.portfolio_management.shadow_signal_recorder.ShadowSignal', MockShadowSignal):
            from controllers.portfolio_management.shadow_signal_recorder import ShadowSignalRecorder
            recorder = ShadowSignalRecorder(mock_sql_manager)
            # Store the patched module reference for consistent behavior
            recorder._ShadowSignal = MockShadowSignal
        return recorder

    @pytest.fixture
    def sample_signal_params(self):
        """Sample parameters for log_signal()."""
        return {
            "controller_id": "test_controller_001",
            "trading_pair": "LINK-USDT",
            "signal_type": "long",
            "signal_strength": 0.85,
            "entry_price": Decimal("15.50"),
            "stop_loss_price": Decimal("15.00"),
            "take_profit_price": Decimal("16.50"),
            "bid_price": Decimal("15.48"),
            "ask_price": Decimal("15.52"),
            "indicators_raw": {"rsi": 35.5, "macd_hist": 0.0023, "bbp": 0.25},
            "indicators_interpreted": {"rsi": "bullish", "macd": "neutral", "bb": "bullish"},
            "mtf_data": {"5m": {"trend": "up"}, "1h": {"trend": "up"}, "4h": {"trend": "neutral"}},
            "adx_value": 28.5,
            "atr_value": 0.35,
            "regime": "trending",
            "order_book_depth": {"bids": [[15.48, 1000]], "asks": [[15.52, 800]]},
            "position_size_quote": 500.0,
            "kelly_fraction": 0.25,
            "mtf_multiplier": 1.2,
        }

    def test_log_signal_creates_shadow_signal(self, recorder, mock_sql_manager, sample_signal_params):
        """log_signal() should create ShadowSignal ORM instance."""
        # When: logging a signal (with ShadowSignal patched)
        with patch('controllers.portfolio_management.shadow_signal_recorder.ShadowSignal', MockShadowSignal):
            signal = recorder.log_signal(**sample_signal_params)

        # Then: signal is created with correct data
        assert signal is not None
        assert signal.controller_id == sample_signal_params["controller_id"]
        assert signal.trading_pair == sample_signal_params["trading_pair"]
        assert signal.signal_type == sample_signal_params["signal_type"]

    def test_log_signal_generates_uuid(self, recorder, sample_signal_params):
        """log_signal() should generate UUID for signal id."""
        # When: logging a signal
        with patch('controllers.portfolio_management.shadow_signal_recorder.ShadowSignal', MockShadowSignal):
            signal = recorder.log_signal(**sample_signal_params)

        # Then: id is a valid UUID string
        try:
            uuid.UUID(signal.id)
            is_valid_uuid = True
        except ValueError:
            is_valid_uuid = False
        assert is_valid_uuid

    def test_log_signal_records_millisecond_timestamp(self, recorder, sample_signal_params):
        """log_signal() should record millisecond timestamp."""
        # When: logging a signal
        with patch('controllers.portfolio_management.shadow_signal_recorder.ShadowSignal', MockShadowSignal):
            signal = recorder.log_signal(**sample_signal_params)

        # Then: timestamp is in milliseconds (>= 1 trillion, 13+ digits)
        assert signal.timestamp >= 1_000_000_000_000

    def test_log_signal_calls_slippage_model(self, recorder, sample_signal_params):
        """log_signal() should call slippage model for calculations."""
        # When: logging a signal
        with patch('controllers.portfolio_management.shadow_signal_recorder.ShadowSignal', MockShadowSignal):
            with patch('controllers.portfolio_management.shadow_signal_recorder.get_slippage_for_symbol') as mock_slip:
                with patch('controllers.portfolio_management.shadow_signal_recorder.calculate_estimated_fill_price') as mock_fill:
                    with patch('controllers.portfolio_management.shadow_signal_recorder.calculate_fill_probability') as mock_prob:
                        mock_slip.return_value = Decimal("0.001")
                        mock_fill.return_value = Decimal("15.50")
                        mock_prob.return_value = 0.75
                        recorder.log_signal(**sample_signal_params)

        # Then: slippage model functions were called
        mock_slip.assert_called_once_with("LINK-USDT")
        mock_fill.assert_called_once()
        mock_prob.assert_called_once()

    def test_get_signal_count_returns_count(self, recorder, mock_sql_manager):
        """get_signal_count() should return correct count for controller_id."""
        # Given: mock query returning count
        mock_session = mock_sql_manager.get_new_session.return_value.__enter__.return_value
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.count.return_value = 42

        # When: getting signal count
        count = recorder.get_signal_count("test_controller_001")

        # Then: count is returned
        assert count == 42

    def test_get_recent_signals_returns_ordered(self, recorder, mock_sql_manager):
        """get_recent_signals() should return signals ordered by timestamp desc."""
        # Given: mock query returning signals
        mock_session = mock_sql_manager.get_new_session.return_value.__enter__.return_value
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_signals = [MagicMock(), MagicMock()]
        mock_query.limit.return_value.all.return_value = mock_signals

        # When: getting recent signals
        signals = recorder.get_recent_signals("test_controller_001")

        # Then: signals are returned
        assert len(signals) == 2
        mock_query.order_by.assert_called_once()

    def test_get_recent_signals_respects_limit(self, recorder, mock_sql_manager):
        """get_recent_signals(limit=N) should return at most N signals."""
        # Given: mock query
        mock_session = mock_sql_manager.get_new_session.return_value.__enter__.return_value
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value.all.return_value = []

        # When: getting recent signals with limit
        recorder.get_recent_signals("test_controller_001", limit=10)

        # Then: limit is applied
        mock_query.limit.assert_called_once_with(10)


# =============================================================================
# TestShadowModeOrchestrator - Tests for shadow mode interception
# =============================================================================

class TestShadowModeOrchestrator:
    """Tests for ShadowModeOrchestrator action interception."""

    @pytest.fixture
    def mock_orchestrator(self):
        """Mock ExecutorOrchestrator."""
        mock = MagicMock()
        mock.execute_action = MagicMock()
        return mock

    @pytest.fixture
    def mock_recorder(self):
        """Mock ShadowSignalRecorder."""
        mock = MagicMock()
        mock.log_signal = MagicMock(return_value=MockShadowSignal(id="test-signal-001"))
        return mock

    @pytest.fixture
    def mock_create_action(self):
        """Mock CreateExecutorAction with executor config."""
        # Create a mock action directly to avoid pydantic validation
        mock_action = MagicMock()
        mock_action.controller_id = "test_controller"

        mock_config = MagicMock()
        mock_config.trading_pair = "LINK-USDT"
        mock_config.side = MagicMock()
        mock_config.side.name = "BUY"
        mock_config.entry_price = Decimal("15.50")
        mock_config.stop_loss = Decimal("15.00")
        mock_config.take_profit = Decimal("16.50")
        mock_config.triple_barrier_config = None
        mock_config.amount = Decimal("100")
        mock_config.custom_info = {
            "indicators_raw": {"rsi": 35.5},
            "indicators_interpreted": {"rsi": "bullish"},
            "mtf_data": {},
            "order_book_depth": {"bids": [], "asks": []},
            "adx_value": 28.5,
            "atr_value": 0.35,
            "regime": "trending",
            "bid_price": Decimal("15.48"),
            "ask_price": Decimal("15.52"),
            "signal_strength": 0.85,
        }

        mock_action.executor_config = mock_config

        # Make isinstance() work for CreateExecutorAction check
        from hummingbot.strategy_v2.models.executor_actions import CreateExecutorAction
        mock_action.__class__ = CreateExecutorAction

        return mock_action

    @pytest.fixture
    def mock_stop_action(self):
        """Mock StopExecutorAction."""
        from hummingbot.strategy_v2.models.executor_actions import StopExecutorAction
        return StopExecutorAction(
            controller_id="test_controller",
            executor_id="executor_001"
        )

    def test_shadow_mode_intercepts_create_action(
        self, mock_orchestrator, mock_recorder, mock_create_action
    ):
        """In shadow mode, CreateExecutorAction should be intercepted and not passed to orchestrator."""
        from controllers.portfolio_management.shadow_mode_orchestrator import ShadowModeOrchestrator

        # Given: orchestrator in shadow mode
        shadow_orchestrator = ShadowModeOrchestrator(
            executor_orchestrator=mock_orchestrator,
            deployment_mode='shadow',
            shadow_recorder=mock_recorder,
        )

        # When: executing CreateExecutorAction
        shadow_orchestrator.execute_action(mock_create_action)

        # Then: action is NOT passed to real orchestrator
        mock_orchestrator.execute_action.assert_not_called()

    def test_shadow_mode_logs_signal_on_intercept(
        self, mock_orchestrator, mock_recorder, mock_create_action
    ):
        """In shadow mode, intercepted CreateExecutorAction should trigger log_signal()."""
        from controllers.portfolio_management.shadow_mode_orchestrator import ShadowModeOrchestrator

        # Given: orchestrator in shadow mode
        shadow_orchestrator = ShadowModeOrchestrator(
            executor_orchestrator=mock_orchestrator,
            deployment_mode='shadow',
            shadow_recorder=mock_recorder,
        )

        # When: executing CreateExecutorAction
        shadow_orchestrator.execute_action(mock_create_action)

        # Then: log_signal was called
        mock_recorder.log_signal.assert_called_once()

    def test_shadow_mode_passes_through_stop_action(
        self, mock_orchestrator, mock_recorder, mock_stop_action
    ):
        """In shadow mode, StopExecutorAction should pass through to real orchestrator."""
        from controllers.portfolio_management.shadow_mode_orchestrator import ShadowModeOrchestrator

        # Given: orchestrator in shadow mode
        shadow_orchestrator = ShadowModeOrchestrator(
            executor_orchestrator=mock_orchestrator,
            deployment_mode='shadow',
            shadow_recorder=mock_recorder,
        )

        # When: executing StopExecutorAction
        shadow_orchestrator.execute_action(mock_stop_action)

        # Then: action IS passed to real orchestrator
        mock_orchestrator.execute_action.assert_called_once_with(mock_stop_action)

    def test_testnet_mode_passes_through_create_action(
        self, mock_orchestrator, mock_recorder, mock_create_action
    ):
        """In testnet mode, all actions should pass through to real orchestrator."""
        from controllers.portfolio_management.shadow_mode_orchestrator import ShadowModeOrchestrator

        # Given: orchestrator in testnet mode
        shadow_orchestrator = ShadowModeOrchestrator(
            executor_orchestrator=mock_orchestrator,
            deployment_mode='testnet',
            shadow_recorder=mock_recorder,
        )

        # When: executing CreateExecutorAction
        shadow_orchestrator.execute_action(mock_create_action)

        # Then: action IS passed to real orchestrator
        mock_orchestrator.execute_action.assert_called_once_with(mock_create_action)

    def test_live_mode_passes_through_create_action(
        self, mock_orchestrator, mock_recorder, mock_create_action
    ):
        """In live mode, all actions should pass through to real orchestrator."""
        from controllers.portfolio_management.shadow_mode_orchestrator import ShadowModeOrchestrator

        # Given: orchestrator in live mode
        shadow_orchestrator = ShadowModeOrchestrator(
            executor_orchestrator=mock_orchestrator,
            deployment_mode='live',
            shadow_recorder=mock_recorder,
        )

        # When: executing CreateExecutorAction
        shadow_orchestrator.execute_action(mock_create_action)

        # Then: action IS passed to real orchestrator
        mock_orchestrator.execute_action.assert_called_once_with(mock_create_action)

    def test_execute_actions_processes_list(
        self, mock_orchestrator, mock_recorder, mock_create_action, mock_stop_action
    ):
        """execute_actions() should process list of actions correctly in shadow mode."""
        from controllers.portfolio_management.shadow_mode_orchestrator import ShadowModeOrchestrator

        # Given: orchestrator in shadow mode with multiple actions
        shadow_orchestrator = ShadowModeOrchestrator(
            executor_orchestrator=mock_orchestrator,
            deployment_mode='shadow',
            shadow_recorder=mock_recorder,
        )
        actions = [mock_create_action, mock_stop_action]

        # When: executing list of actions
        shadow_orchestrator.execute_actions(actions)

        # Then: CreateExecutorAction is logged, StopExecutorAction passes through
        mock_recorder.log_signal.assert_called_once()
        mock_orchestrator.execute_action.assert_called_once_with(mock_stop_action)

    def test_shadow_mode_captures_indicator_values(
        self, mock_orchestrator, mock_recorder, mock_create_action
    ):
        """Indicator values from executor config should be captured in shadow signal log."""
        from controllers.portfolio_management.shadow_mode_orchestrator import ShadowModeOrchestrator

        # Given: orchestrator in shadow mode
        shadow_orchestrator = ShadowModeOrchestrator(
            executor_orchestrator=mock_orchestrator,
            deployment_mode='shadow',
            shadow_recorder=mock_recorder,
        )

        # When: executing CreateExecutorAction
        shadow_orchestrator.execute_action(mock_create_action)

        # Then: log_signal was called with indicator values from custom_info
        call_kwargs = mock_recorder.log_signal.call_args[1]
        assert call_kwargs["indicators_raw"] == {"rsi": 35.5}
        assert call_kwargs["indicators_interpreted"] == {"rsi": "bullish"}
        assert call_kwargs["adx_value"] == 28.5
