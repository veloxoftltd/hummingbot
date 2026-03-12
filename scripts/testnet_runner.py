"""
Testnet Runner - Deploy RegimeFlexV1 bots to Binance Perpetual testnet.

Per user decisions (VAL-04):
- Symbols: LINK, ADA, DOT, XRP, DOGE
- Capital: $1,000 per bot ($5,000 total)
- Duration: 2 weeks minimum, 50+ trades target
- Early halt: Drawdown > 25%

Usage:
    python scripts/testnet_runner.py
    python scripts/testnet_runner.py --dry-run  # Show config only

Requires:
    - BINANCE_TESTNET_API_KEY environment variable
    - BINANCE_TESTNET_API_SECRET environment variable

Note:
    Full execution requires Hummingbot environment (pandas_ta, Cython).
    Dry-run mode works in any Python 3.10+ environment.
"""
import argparse
import logging
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

import yaml

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Try to import full controller config, fall back to minimal dataclass for dry-run
try:
    from controllers.directional_trading.regime_flex_v1 import (
        RegimeFlexV1Controller,
        RegimeFlexV1ControllerConfig,
    )
    FULL_IMPORT_AVAILABLE = True
except ImportError:
    FULL_IMPORT_AVAILABLE = False

    @dataclass
    class RegimeFlexV1ControllerConfig:
        """Minimal config for dry-run mode when full imports unavailable."""
        controller_name: str = "regime_flex_v1"
        connector_name: str = ""
        trading_pair: str = ""
        interval: str = "5m"
        trend_interval: str = "1h"
        direction_interval: str = "4h"
        entry_order_type: str = "LIMIT_MAKER"
        entry_timeout_seconds: int = 15
        stop_loss_order_type: str = "MARKET"
        take_profit_order_type: str = "LIMIT"
        drawdown_halt_threshold: float = 0.25
        drawdown_alert_threshold: float = 0.15
        drawdown_resume_threshold: float = 0.10
        kelly_win_rate: float = 0.50
        kelly_rr_ratio: float = 2.0
        kelly_fraction: float = 0.5

# Testnet configuration per user decisions
TESTNET_CONFIG = {
    "connector": "binance_perpetual_testnet",
    "symbols": ["LINK-USDT", "ADA-USDT", "DOT-USDT", "XRP-USDT", "DOGE-USDT"],
    "capital_per_bot": Decimal("1000"),  # $1,000 per bot
    "total_capital": Decimal("5000"),    # $5,000 total
    "min_duration_days": 14,             # 2 weeks minimum
    "target_trades": 50,                 # 50+ trades target
    "early_halt_drawdown": 0.25,         # 25% drawdown halt
}

CONFIG_DIR = "conf/controllers"


def create_bot_config(trading_pair: str) -> RegimeFlexV1ControllerConfig:
    """
    Create bot configuration for testnet deployment.

    Uses LIMIT_MAKER entries and 25% drawdown halt per user decisions.
    """
    if FULL_IMPORT_AVAILABLE:
        return RegimeFlexV1ControllerConfig(
            controller_name=f"regime_flex_v1_{trading_pair.replace('-', '_').lower()}",
            connector_name=TESTNET_CONFIG["connector"],
            trading_pair=trading_pair,
            # Entry timeframe (5m per user decision)
            interval="5m",
            trend_interval="1h",
            direction_interval="4h",
            # Order execution (EXEC-01)
            entry_order_type="LIMIT_MAKER",
            entry_timeout_seconds=15,
            stop_loss_order_type="MARKET",
            take_profit_order_type="LIMIT",
            # Risk management (from Phase 2)
            drawdown_halt_threshold=TESTNET_CONFIG["early_halt_drawdown"],
            drawdown_alert_threshold=0.15,  # Warning at 15%
            drawdown_resume_threshold=0.10,
            # Kelly sizing
            kelly_win_rate=0.50,
            kelly_rr_ratio=2.0,
            kelly_fraction=0.5,  # Half Kelly
        )
    else:
        # Minimal config for dry-run mode
        return RegimeFlexV1ControllerConfig(
            controller_name=f"regime_flex_v1_{trading_pair.replace('-', '_').lower()}",
            connector_name=TESTNET_CONFIG["connector"],
            trading_pair=trading_pair,
            interval="5m",
            trend_interval="1h",
            direction_interval="4h",
            entry_order_type="LIMIT_MAKER",
            entry_timeout_seconds=15,
            stop_loss_order_type="MARKET",
            take_profit_order_type="LIMIT",
            drawdown_halt_threshold=TESTNET_CONFIG["early_halt_drawdown"],
            drawdown_alert_threshold=0.15,
            drawdown_resume_threshold=0.10,
            kelly_win_rate=0.50,
            kelly_rr_ratio=2.0,
            kelly_fraction=0.5,
        )


def save_config_to_yaml(config: RegimeFlexV1ControllerConfig, output_dir: str) -> str:
    """
    Save controller config as YAML file for v2_with_controllers.py.

    Args:
        config: RegimeFlexV1ControllerConfig instance
        output_dir: Directory to save YAML file

    Returns:
        Path to saved file
    """
    os.makedirs(output_dir, exist_ok=True)

    # Build YAML data with required fields for v2_with_controllers
    # controller_type and controller_name are required by load_controller_configs()
    yaml_data = {
        "controller_type": "directional_trading",
        "controller_name": "regime_flex_v1",
        "connector_name": config.connector_name,
        "trading_pair": config.trading_pair,
        "interval": config.interval,
        "trend_interval": config.trend_interval,
        "direction_interval": config.direction_interval,
        "entry_order_type": config.entry_order_type,
        "entry_timeout_seconds": config.entry_timeout_seconds,
        "stop_loss_order_type": config.stop_loss_order_type,
        "take_profit_order_type": config.take_profit_order_type,
        "drawdown_halt_threshold": config.drawdown_halt_threshold,
        "drawdown_alert_threshold": config.drawdown_alert_threshold,
        "drawdown_resume_threshold": config.drawdown_resume_threshold,
        "kelly_win_rate": config.kelly_win_rate,
        "kelly_rr_ratio": config.kelly_rr_ratio,
        "kelly_fraction": config.kelly_fraction,
    }

    # Generate filename: regime_flex_v1_link_usdt.yml
    symbol_slug = config.trading_pair.replace("-", "_").lower()
    filename = f"regime_flex_v1_{symbol_slug}.yml"
    filepath = os.path.join(output_dir, filename)

    with open(filepath, "w") as f:
        yaml.dump(yaml_data, f, default_flow_style=False, sort_keys=False)

    return filepath


def validate_environment() -> bool:
    """Check required environment variables."""
    required_vars = [
        "BINANCE_TESTNET_API_KEY",
        "BINANCE_TESTNET_API_SECRET",
    ]
    missing = [var for var in required_vars if not os.getenv(var)]

    if missing:
        print(f"Missing environment variables: {', '.join(missing)}")
        print("\nTo set up testnet:")
        print("1. Register at testnet.binancefuture.com")
        print("2. Generate API keys in API Management")
        print("3. Export keys:")
        for var in missing:
            print(f"   export {var}='your_key_here'")
        return False

    return True


def display_config(configs: List[RegimeFlexV1ControllerConfig]) -> None:
    """Display deployment configuration."""
    print("\n" + "=" * 60)
    print("TESTNET DEPLOYMENT CONFIGURATION")
    print("=" * 60)
    print(f"\nConnector: {TESTNET_CONFIG['connector']}")
    print(f"Total Capital: ${TESTNET_CONFIG['total_capital']}")
    print(f"Capital per Bot: ${TESTNET_CONFIG['capital_per_bot']}")
    print(f"Duration: {TESTNET_CONFIG['min_duration_days']} days minimum")
    print(f"Target: {TESTNET_CONFIG['target_trades']}+ trades")
    print(f"Early Halt: {TESTNET_CONFIG['early_halt_drawdown'] * 100}% drawdown")

    print("\nBots:")
    for config in configs:
        print(f"  - {config.trading_pair}")
        print(f"      Entry: {config.entry_order_type} (timeout: {config.entry_timeout_seconds}s)")
        print(f"      Stop Loss: {config.stop_loss_order_type}")
        print(f"      Drawdown Halt: {config.drawdown_halt_threshold * 100}%")

    print("\n" + "=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Deploy RegimeFlexV1 bots to testnet")
    parser.add_argument("--dry-run", action="store_true", help="Show config only, don't deploy")
    args = parser.parse_args()

    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    logger = logging.getLogger("testnet_runner")

    # Create configs for all symbols
    configs = [create_bot_config(symbol) for symbol in TESTNET_CONFIG["symbols"]]

    # Display configuration
    display_config(configs)

    if args.dry_run:
        print("\n[DRY RUN] No bots deployed. Use without --dry-run to deploy.")
        if not FULL_IMPORT_AVAILABLE:
            print("[NOTE] Full imports not available - run in Hummingbot environment for deployment.")
        return 0

    # Check full imports are available for actual deployment
    if not FULL_IMPORT_AVAILABLE:
        print("\n[ERROR] Full Hummingbot imports required for deployment.")
        print("Run in Hummingbot conda environment with pandas_ta and Cython compiled.")
        return 1

    # Validate environment
    if not validate_environment():
        return 1

    print("\nStarting testnet deployment...")
    print(f"Start time: {datetime.now().isoformat()}")
    print(f"Target end: {datetime.now().isoformat()} + {TESTNET_CONFIG['min_duration_days']} days")

    # Save YAML configs for v2_with_controllers.py
    saved_files = []
    for config in configs:
        filepath = save_config_to_yaml(config, CONFIG_DIR)
        saved_files.append(filepath)
        logger.info(f"Saved config: {filepath}")

    print("\n" + "-" * 60)
    print("CONFIG FILES SAVED")
    print("-" * 60)
    print(f"\nDirectory: {CONFIG_DIR}/")
    for f in saved_files:
        print(f"  - {os.path.basename(f)}")

    print("\n" + "-" * 60)
    print("NEXT STEPS - START BOTS")
    print("-" * 60)
    print("\nOption 1: Use launcher script (recommended)")
    print("  ./scripts/launch_testnet.sh")
    print("\nOption 2: Manual start in Hummingbot")
    print("  1. Start Hummingbot: ./start")
    print("  2. In Hummingbot CLI: start --script v2_with_controllers.py")
    print("  3. When prompted for controllers_config, enter:")
    config_names = [os.path.basename(f) for f in saved_files]
    print(f"     {','.join(config_names)}")

    logger.info("Testnet configs generated. Run launch_testnet.sh to deploy.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
