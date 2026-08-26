"""
Hyperliquid Pairs Configuration

Backtest results from 30-day test with conservative MTF config.
All pairs sorted by PnL percentage.

Use these to customize mtf_hyperliquid.py trading_pairs field.
"""

# Top 10 Performers (currently active in mtf_hyperliquid.py)
TOP_10 = [
    "DOT-USD",   # +70.6% | Sharpe 2.92 | Win 59.5%
    "FIL-USD",   # +70.1% | Sharpe 2.47 | Win 57.2%
    "APT-USD",   # +68.2% | Sharpe 1.45 | Win 53.0%
    "DOGE-USD",  # +61.9% | Sharpe 2.34 | Win 57.0%
    "TIA-USD",   # +60.6% | Sharpe 1.88 | Win 59.2%
    "ARB-USD",   # +60.6% | Sharpe 1.90 | Win 59.9%
    "SEI-USD",   # +53.0% | Sharpe 2.09 | Win 56.9%
    "SUI-USD",   # +51.3% | Sharpe 1.91 | Win 56.2%
    "LINK-USD",  # +48.3% | Sharpe 1.97 | Win 59.8%
    "WIF-USD",   # +45.0% | Sharpe 1.54 | Win 51.6%
]

# High Sharpe Pairs (best risk-adjusted returns, Sharpe > 2.0)
HIGH_SHARPE = [
    "DOT-USD",   # Sharpe 2.92
    "ETH-USD",   # Sharpe 2.51
    "FIL-USD",   # Sharpe 2.47
    "DOGE-USD",  # Sharpe 2.34
    "BTC-USD",   # Sharpe 2.27
    "SOL-USD",   # Sharpe 2.09
    "SEI-USD",   # Sharpe 2.09
    "RUNE-USD",  # Sharpe 2.00
]

# Highest Win Rate Pairs (Win Rate > 57%)
HIGH_WINRATE = [
    "LINK-USD",  # 59.8%
    "ARB-USD",   # 59.9%
    "DOT-USD",   # 59.5%
    "TIA-USD",   # 59.2%
    "LTC-USD",   # 58.6%
    "FIL-USD",   # 57.2%
    "DOGE-USD",  # 57.0%
]

# All Profitable Pairs (25 total, sorted by PnL%)
ALL_PROFITABLE = [
    # Tier 1: +60% or higher
    "DOT-USD",   # +70.6%
    "FIL-USD",   # +70.1%
    "APT-USD",   # +68.2%
    "DOGE-USD",  # +61.9%
    "TIA-USD",   # +60.6%
    "ARB-USD",   # +60.6%

    # Tier 2: +40% to +60%
    "SEI-USD",   # +53.0%
    "SUI-USD",   # +51.3%
    "LINK-USD",  # +48.3%
    "WIF-USD",   # +45.0%
    "NEAR-USD",  # +43.8%
    "SOL-USD",   # +43.4%
    "OP-USD",    # +43.3%
    "ETH-USD",   # +42.8%

    # Tier 3: +30% to +40%
    "XRP-USD",   # +38.6%
    "RUNE-USD",  # +38.6%
    "LTC-USD",   # +38.3%
    "UNI-USD",   # +37.9%
    "BTC-USD",   # +36.3%
    "JUP-USD",   # +36.3%
    "ATOM-USD",  # +35.1%
    "ADA-USD",   # +34.5%
    "INJ-USD",   # +32.8%

    # Tier 4: Below +30%
    "AVAX-USD",  # +23.6%
    "BNB-USD",   # +8.1%
]

# Minimum capital recommendations
# Based on $50/trade, 5x leverage
CAPITAL_RECOMMENDATIONS = {
    "5_pairs": 300,    # $300 minimum
    "10_pairs": 600,   # $600 minimum (current config)
    "15_pairs": 900,   # $900 minimum
    "all_25": 1500,    # $1500 minimum
}
