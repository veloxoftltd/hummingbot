"""Portfolio management controllers for multi-strategy trading."""

# Lazy imports to allow tests without Cython compilation
# GridTradingV1 requires DirectionalTradingControllerBase (Cython)
# FundingRateV1 uses pure pydantic (no Cython required)

__all__ = []

try:
    from controllers.portfolio_management.grid_trading_v1 import (
        GridTradingV1Controller,
        GridTradingV1Config,
    )
    __all__.extend(["GridTradingV1Controller", "GridTradingV1Config"])
except ImportError:
    pass

try:
    from controllers.portfolio_management.funding_rate_v1 import (
        FundingRateV1Controller,
        FundingRateV1Config,
    )
    __all__.extend(["FundingRateV1Controller", "FundingRateV1Config"])
except ImportError:
    pass
