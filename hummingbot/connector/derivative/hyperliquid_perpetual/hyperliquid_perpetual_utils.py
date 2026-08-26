from decimal import Decimal
from typing import Literal, Optional

from pydantic import ConfigDict, Field, SecretStr, field_validator

from hummingbot.client.config.config_data_types import BaseConnectorConfigMap
from hummingbot.core.data_type.trade_fee import TradeFeeSchema

# Hyperliquid charges BOTH sides. There is no maker rebate at the base tier: the live fee
# schedule returns feeSchedule.add = 0.00015, i.e. 1.5 bps the maker PAYS. Reaching the first
# rebate tier requires 0.5% of trailing-14-day exchange maker volume, about $515M at 2026-08
# volumes. The comment that used to sit here claimed a "-0.02% maker rebate", and the constants
# below it booked maker=0 and taker=0.00025 (2.5 bps) -- a ~3.6 bps per-round-trip
# understatement that flowed into every executor's accounting, always in the profitable
# direction.
#
# Base schedule (https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees):
#   taker (feeSchedule.cross) 0.045%   maker (feeSchedule.add) 0.015%
#
# A taker fee of 4.32 bps was measured against the live API on 2026-08-26, consistent with the
# 4% referral discount applied to the 4.5 bps base. The base rate is used here because a
# connector-wide default must not assume any account's discount.
DEFAULT_FEES = TradeFeeSchema(
    maker_percent_fee_decimal=Decimal("0.00015"),
    taker_percent_fee_decimal=Decimal("0.00045"),
    buy_percent_fee_deducted_from_returns=True
)

CENTRALIZED = True

EXAMPLE_PAIR = "BTC-USD"

BROKER_ID = "HBOT"


def validate_wallet_mode(value: str) -> Optional[str]:
    """
    Check if the value is a valid mode
    """
    allowed = ('arb_wallet', 'api_wallet')

    if isinstance(value, str):
        formatted_value = value.strip().lower()

        if formatted_value in allowed:
            return formatted_value

    raise ValueError(f"Invalid wallet mode '{value}', choose from: {allowed}")


def validate_bool(value: str) -> Optional[str]:
    """
    Permissively interpret a string as a boolean
    """
    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        formatted_value = value.strip().lower()
        truthy = {"yes", "y", "true", "1"}
        falsy = {"no", "n", "false", "0"}

        if formatted_value in truthy:
            return True
        if formatted_value in falsy:
            return False

    raise ValueError(f"Invalid value, please choose value from {truthy.union(falsy)}")


class HyperliquidPerpetualConfigMap(BaseConnectorConfigMap):
    connector: str = "hyperliquid_perpetual"
    hyperliquid_perpetual_mode: Literal["arb_wallet", "api_wallet"] = Field(
        default="arb_wallet",
        json_schema_extra={
            "prompt": "Select connection mode (arb_wallet/api_wallet)",
            "is_secure": False,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )
    use_vault: bool = Field(
        default="no",
        json_schema_extra={
            "prompt": "Do you want to use the Vault address? (Yes/No)",
            "is_secure": False,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )
    hyperliquid_perpetual_address: SecretStr = Field(
        default=...,
        json_schema_extra={
            "prompt": lambda cm: (
                "Enter your Vault address"
                if getattr(cm, "use_vault", False)
                else "Enter your Arbitrum wallet address"
            ),
            "is_secure": True,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )
    hyperliquid_perpetual_secret_key: SecretStr = Field(
        default=...,
        json_schema_extra={
            "prompt": lambda cm: {
                "arb_wallet": "Enter your Arbitrum wallet private key",
                "api_wallet": "Enter your API wallet private key (from https://app.hyperliquid.xyz/API)"
            }.get(getattr(cm, "hyperliquid_perpetual_mode", "arb_wallet")),
            "is_secure": True,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )
    model_config = ConfigDict(title="hyperliquid_perpetual")

    @field_validator("hyperliquid_perpetual_mode", mode="before")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        """Used for client-friendly error output."""
        return validate_wallet_mode(value)

    @field_validator("use_vault", mode="before")
    @classmethod
    def validate_use_vault(cls, value: str):
        """Used for client-friendly error output."""
        return validate_bool(value)

    @field_validator("hyperliquid_perpetual_address", mode="before")
    @classmethod
    def validate_address(cls, value: str):
        """Used for client-friendly error output."""
        if isinstance(value, str):
            if value.startswith("HL:"):
                # Strip out the "HL:" that the HyperLiquid Vault page adds to vault addresses
                return value[3:]
        return value


KEYS = HyperliquidPerpetualConfigMap.model_construct()

OTHER_DOMAINS = ["hyperliquid_perpetual_testnet"]
OTHER_DOMAINS_PARAMETER = {"hyperliquid_perpetual_testnet": "hyperliquid_perpetual_testnet"}
OTHER_DOMAINS_EXAMPLE_PAIR = {"hyperliquid_perpetual_testnet": "BTC-USD"}
OTHER_DOMAINS_DEFAULT_FEES = {"hyperliquid_perpetual_testnet": [0, 0.025]}


class HyperliquidPerpetualTestnetConfigMap(BaseConnectorConfigMap):
    connector: str = "hyperliquid_perpetual_testnet"
    hyperliquid_perpetual_testnet_mode: Literal["arb_wallet", "api_wallet"] = Field(
        default="arb_wallet",
        json_schema_extra={
            "prompt": "Select connection mode (arb_wallet/api_wallet)",
            "is_secure": False,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )
    use_vault: bool = Field(
        default="no",
        json_schema_extra={
            "prompt": "Do you want to use the Vault address? (Yes/No)",
            "is_secure": False,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )
    hyperliquid_perpetual_testnet_address: SecretStr = Field(
        default=...,
        json_schema_extra={
            "prompt": lambda cm: (
                "Enter your Vault address"
                if getattr(cm, "use_vault", False)
                else "Enter your Arbitrum wallet address"
            ),
            "is_secure": True,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )
    hyperliquid_perpetual_testnet_secret_key: SecretStr = Field(
        default=...,
        json_schema_extra={
            "prompt": lambda cm: {
                "arb_wallet": "Enter your Arbitrum wallet private key",
                "api_wallet": "Enter your API wallet private key (from https://app.hyperliquid.xyz/API)"
            }.get(getattr(cm, "hyperliquid_perpetual_testnet_mode", "arb_wallet")),
            "is_secure": True,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )
    model_config = ConfigDict(title="hyperliquid_perpetual")

    @field_validator("hyperliquid_perpetual_testnet_mode", mode="before")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        """Used for client-friendly error output."""
        return validate_wallet_mode(value)

    @field_validator("use_vault", mode="before")
    @classmethod
    def validate_use_vault(cls, value: str):
        """Used for client-friendly error output."""
        return validate_bool(value)

    @field_validator("hyperliquid_perpetual_testnet_address", mode="before")
    @classmethod
    def validate_address(cls, value: str):
        """Used for client-friendly error output."""
        if isinstance(value, str):
            if value.startswith("HL:"):
                # Strip out the "HL:" that the HyperLiquid Vault page adds to vault addresses
                return value[3:]
        return value


OTHER_DOMAINS_KEYS = {
    "hyperliquid_perpetual_testnet": HyperliquidPerpetualTestnetConfigMap.model_construct()
}
