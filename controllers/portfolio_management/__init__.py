"""Portfolio management controllers for multi-strategy trading."""

# Lazy imports to allow tests without Cython compilation
# GridTradingV1 requires DirectionalTradingControllerBase (Cython)
# FundingRateV1, PortfolioManager, strategy_selector use pure pydantic

__all__ = []

# Strategy selector - pure Python, always available
try:
    from controllers.portfolio_management.strategy_selector import (
        StrategyType,
        select_strategy_for_regime,
    )
    __all__.extend(["StrategyType", "select_strategy_for_regime"])
except ImportError:
    pass

# Portfolio manager - pure Python, always available
try:
    from controllers.portfolio_management.portfolio_manager import (
        PortfolioManager,
        PortfolioManagerConfig,
    )
    __all__.extend(["PortfolioManager", "PortfolioManagerConfig"])
except ImportError:
    pass

# Grid trading - requires Cython
try:
    from controllers.portfolio_management.grid_trading_v1 import (
        GridTradingV1Controller,
        GridTradingV1Config,
    )
    __all__.extend(["GridTradingV1Controller", "GridTradingV1Config"])
except ImportError:
    pass

# Funding rate - pure pydantic
try:
    from controllers.portfolio_management.funding_rate_v1 import (
        FundingRateV1Controller,
        FundingRateV1Config,
    )
    __all__.extend(["FundingRateV1Controller", "FundingRateV1Config"])
except ImportError:
    pass

# Portfolio backtest - pure Python, always available
try:
    from controllers.portfolio_management.portfolio_backtest import (
        PortfolioBacktester,
        PortfolioBacktestConfig,
        calculate_sharpe_ratio,
        analyze_regime_distribution,
    )
    __all__.extend([
        "PortfolioBacktester",
        "PortfolioBacktestConfig",
        "calculate_sharpe_ratio",
        "analyze_regime_distribution",
    ])
except ImportError:
    pass
