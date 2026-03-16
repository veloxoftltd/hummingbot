"""Portfolio management controllers for multi-strategy trading."""

# Lazy imports to allow tests without Cython compilation
# GridTradingV1 requires DirectionalTradingControllerBase (Cython)
# FundingRateV1, PortfolioManager, strategy_selector use pure pydantic

__all__ = []

# Strategy selector - pure Python, always available
try:
    from controllers.portfolio_management.strategy_selector import (  # noqa: F401
        StrategyType,
        select_strategy_for_regime,
    )
    __all__.extend(["StrategyType", "select_strategy_for_regime"])
except ImportError:
    pass

# Portfolio manager - pure Python, always available
try:
    from controllers.portfolio_management.portfolio_manager import (  # noqa: F401
        PortfolioManager,
        PortfolioManagerConfig,
    )
    __all__.extend(["PortfolioManager", "PortfolioManagerConfig"])
except ImportError:
    pass

# Grid trading - requires Cython
try:
    from controllers.portfolio_management.grid_trading_v1 import (  # noqa: F401
        GridTradingV1Config,
        GridTradingV1Controller,
    )
    __all__.extend(["GridTradingV1Controller", "GridTradingV1Config"])
except ImportError:
    pass

# Funding rate - pure pydantic
try:
    from controllers.portfolio_management.funding_rate_v1 import (  # noqa: F401
        FundingRateV1Config,
        FundingRateV1Controller,
    )
    __all__.extend(["FundingRateV1Controller", "FundingRateV1Config"])
except ImportError:
    pass

# Portfolio backtest - pure Python, always available
try:
    from controllers.portfolio_management.portfolio_backtest import (  # noqa: F401
        PortfolioBacktestConfig,
        PortfolioBacktester,
        analyze_regime_distribution,
        calculate_sharpe_ratio,
    )
    __all__.extend([
        "PortfolioBacktester",
        "PortfolioBacktestConfig",
        "calculate_sharpe_ratio",
        "analyze_regime_distribution",
    ])
except ImportError:
    pass

# Comparison report - pure Python, always available
try:
    from controllers.portfolio_management.comparison_report import (  # noqa: F401
        NormalizedBacktestResult,
        StrategyComparator,
        generate_comparison_report,
    )
    __all__.extend([
        "NormalizedBacktestResult",
        "StrategyComparator",
        "generate_comparison_report",
    ])
except ImportError:
    pass

# Optimization report - pure Python, always available
try:
    from controllers.portfolio_management.optimization_report import generate_optimization_report  # noqa: F401
    __all__.extend([
        "generate_optimization_report",
    ])
except ImportError:
    pass

# Stress test report - pure Python, always available
try:
    from controllers.portfolio_management.stress_test_report import generate_stress_test_report  # noqa: F401
    __all__.extend([
        "generate_stress_test_report",
    ])
except ImportError:
    pass

# Tearsheet report - requires quantstats
try:
    from controllers.portfolio_management.tearsheet_report import (  # noqa: F401
        calculate_buy_and_hold_benchmark,
        equity_curve_to_returns,
        generate_tearsheet,
    )
    __all__.extend([
        "generate_tearsheet",
        "equity_curve_to_returns",
        "calculate_buy_and_hold_benchmark",
    ])
except ImportError:
    pass
