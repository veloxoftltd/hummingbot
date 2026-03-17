"""Environment-based credential loading for deployment modes.

Loads API credentials from environment variables based on deployment_mode:
- testnet: BINANCE_TESTNET_KEY, BINANCE_TESTNET_SECRET
- live: BINANCE_MAINNET_KEY, BINANCE_MAINNET_SECRET

Per CONTEXT.md:
- Single config change to switch environments
- Credentials stored in environment variables (not config files)
- Log which credential set was loaded (without exposing values)
"""
import logging
import os
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


def get_deployment_credentials(
    deployment_mode: str,
) -> Tuple[Optional[str], Optional[str]]:
    """Get API credentials based on deployment mode.

    Args:
        deployment_mode: 'testnet', 'live', or 'shadow'

    Returns:
        Tuple of (api_key, api_secret) or (None, None) if not found/needed

    Environment variables:
        testnet: BINANCE_TESTNET_KEY, BINANCE_TESTNET_SECRET
        live: BINANCE_MAINNET_KEY, BINANCE_MAINNET_SECRET
    """
    if deployment_mode == "testnet":
        key = os.getenv("BINANCE_TESTNET_KEY")
        secret = os.getenv("BINANCE_TESTNET_SECRET")
        if key and secret:
            logger.info("Loaded testnet credentials from environment")
        return key, secret

    elif deployment_mode == "live":
        key = os.getenv("BINANCE_MAINNET_KEY")
        secret = os.getenv("BINANCE_MAINNET_SECRET")
        if key and secret:
            logger.info("Loaded mainnet credentials from environment")
        return key, secret

    else:
        # shadow mode or invalid - no credentials needed
        return None, None


def get_connector_domain(deployment_mode: str) -> str:
    """Get connector domain based on deployment mode.

    Per binance_perpetual_constants.py:
    - DOMAIN = "binance_perpetual"  -> fapi.binance.com
    - TESTNET_DOMAIN = "binance_perpetual_testnet" -> testnet.binancefuture.com

    Args:
        deployment_mode: 'testnet' or 'live'

    Returns:
        Connector domain string

    Raises:
        ValueError: If deployment_mode is not 'testnet' or 'live'
    """
    if deployment_mode == "testnet":
        return "binance_perpetual_testnet"
    elif deployment_mode == "live":
        return "binance_perpetual"
    else:
        raise ValueError(
            f"Invalid deployment_mode: {deployment_mode}. "
            "Must be 'testnet' or 'live' for connector operations."
        )
