"""Stress testing utilities for strategy robustness validation (STRESS-01, STRESS-02, STRESS-05).

Transforms OHLCV data to simulate extreme market conditions:
- Crash scenarios: 30% price drops at user-specified timestamps
- Volatility scaling: 2x or 0.5x range expansion/contraction
- Funding rate spikes: For arbitrage strategy testing
- Breakout scenarios: Price exiting grid range for GridTradingV1 testing

Example usage:
    >>> from controllers.directional_trading.validation.stress_tester import (
    ...     simulate_crash,
    ...     scale_volatility,
    ...     simulate_funding_spike,
    ...     create_breakout_scenario,
    ... )
    >>> # Simulate 30% crash at specific timestamp
    >>> crashed_df = simulate_crash(df, crash_timestamp=1700000000000, crash_magnitude=0.30)
    >>> # Double volatility (2x high-low range)
    >>> volatile_df = scale_volatility(df, scale_factor=2.0)
    >>> # Add funding rate spike
    >>> funding_df = simulate_funding_spike(df, crash_timestamp=1700000000000, spike_rate=-0.001)
    >>> # Create breakout scenario
    >>> breakout_df = create_breakout_scenario(df, breakout_timestamp=1700000000000, breakout_direction='down')
"""

import pandas as pd


def simulate_crash(
    df: pd.DataFrame,
    crash_timestamp: int,
    crash_magnitude: float = 0.30,
) -> pd.DataFrame:
    """Inject crash scenario into OHLCV data.

    Scales all OHLC prices by (1 - crash_magnitude) from crash_timestamp onward.
    Volume doubles during crash to simulate realistic crash dynamics.

    Args:
        df: DataFrame with OHLCV data (timestamp index in Unix milliseconds).
            Expected columns: open, high, low, close, volume
        crash_timestamp: Unix timestamp (ms) for crash injection.
            All data from this timestamp onward will be scaled.
        crash_magnitude: Price drop as decimal (0.30 = 30% drop).
            Default is 30% crash.

    Returns:
        Modified DataFrame with crash applied. Original DataFrame is not modified.

    Example:
        >>> result = simulate_crash(df, crash_timestamp=df.index[50], crash_magnitude=0.30)
        >>> # Prices after crash are 70% of original
    """
    df = df.copy()
    scale_factor = 1 - crash_magnitude

    # Scale all prices from crash_timestamp onward
    crash_mask = df.index >= crash_timestamp

    for col in ['open', 'high', 'low', 'close']:
        df.loc[crash_mask, col] = df.loc[crash_mask, col] * scale_factor

    # Volume spikes during crash (realistic crash dynamics - 2x volume)
    df.loc[crash_mask, 'volume'] = df.loc[crash_mask, 'volume'] * 2

    return df


def scale_volatility(
    df: pd.DataFrame,
    scale_factor: float = 2.0,
) -> pd.DataFrame:
    """Scale OHLC range around close price uniformly.

    Preserves close price, expands/contracts high-low range by scale_factor.
    ATR-based indicators will auto-adapt to scaled data.
    Volume scales proportionally (per CONTEXT.md: 2x volatility = 2x volume).

    Args:
        df: DataFrame with OHLCV data.
            Expected columns: open, high, low, close, volume
        scale_factor: Range multiplier (2.0 doubles range, 0.5 halves it).
            Default is 2.0 (double volatility).

    Returns:
        Modified DataFrame with scaled volatility. Original DataFrame is not modified.

    Example:
        >>> result = scale_volatility(df, scale_factor=2.0)
        >>> # High-low range is doubled, close prices unchanged
    """
    df = df.copy()

    # Get original values
    close = df['close'].values.copy()
    high = df['high'].values.copy()
    low = df['low'].values.copy()
    open_val = df['open'].values.copy()
    volume = df['volume'].values.copy()

    # Calculate original ranges from close
    high_range = high - close
    low_range = close - low
    open_diff = open_val - close

    # Scale ranges
    new_high = close + (high_range * scale_factor)
    new_low = close - (low_range * scale_factor)
    new_open = close + (open_diff * scale_factor)

    # Clamp open to [low, high] range to ensure OHLC constraints
    new_open = pd.Series(new_open).clip(lower=pd.Series(new_low), upper=pd.Series(new_high)).values

    # Apply scaled values
    df['high'] = new_high
    df['low'] = new_low
    df['open'] = new_open
    # Close remains unchanged (preserved)

    # Volume scales proportionally (per CONTEXT.md)
    df['volume'] = volume * scale_factor

    return df


def simulate_funding_spike(
    df: pd.DataFrame,
    crash_timestamp: int,
    spike_rate: float = -0.001,
) -> pd.DataFrame:
    """Inject funding rate spike for FundingRateV1 stress testing.

    Adds 'funding_rate' column if not exists. Sets funding_rate to spike_rate
    from crash_timestamp onward, simulating extreme funding conditions during
    market stress.

    Args:
        df: DataFrame with OHLCV data.
        crash_timestamp: Unix timestamp (ms) for spike injection.
        spike_rate: Funding rate to inject during stress period.
            Default is -0.001 (-0.1%) per CONTEXT.md.

    Returns:
        Modified DataFrame with funding_rate column. Original DataFrame is not modified.

    Example:
        >>> result = simulate_funding_spike(df, crash_timestamp, spike_rate=-0.001)
        >>> # funding_rate is -0.1% from crash_timestamp onward
    """
    df = df.copy()

    # Add funding_rate column with default value of 0
    if 'funding_rate' not in df.columns:
        df['funding_rate'] = 0.0

    # Set funding rate to spike_rate from crash_timestamp onward
    crash_mask = df.index >= crash_timestamp
    df.loc[crash_mask, 'funding_rate'] = spike_rate

    return df


def create_breakout_scenario(
    df: pd.DataFrame,
    breakout_timestamp: int,
    breakout_direction: str = 'down',
    breakout_magnitude: float = 0.10,
) -> pd.DataFrame:
    """Create OHLCV data that simulates price breakout from grid range (STRESS-05).

    Tests that GridTradingV1 ADX > 30 breakout detection triggers STOP_LOSS
    correctly per CONTEXT.md. Simulates trending price action that would
    cause ADX to rise above threshold.

    Args:
        df: DataFrame with OHLCV data (timestamp index in Unix milliseconds).
            Expected columns: open, high, low, close, volume
        breakout_timestamp: Unix timestamp (ms) for breakout injection.
        breakout_direction: 'down' for downward breakout, 'up' for upward.
            Default is 'down'.
        breakout_magnitude: Price move as decimal beyond range (0.10 = 10% move).
            Default is 10% beyond current range.

    Returns:
        Modified DataFrame with breakout scenario. Original DataFrame is not modified.

    Notes:
        - Creates strong directional movement to trigger ADX > 30
        - Moves prices progressively in breakout direction
        - Volume increases to simulate breakout dynamics
        - OHLC constraints preserved (high >= close >= low)
    """
    df = df.copy()

    breakout_mask = df.index >= breakout_timestamp
    n_breakout_candles = breakout_mask.sum()

    if n_breakout_candles == 0:
        return df

    # Get reference price at breakout start
    breakout_start_idx = df.index[breakout_mask][0]
    reference_price = df.loc[breakout_start_idx, 'close']

    # Calculate target move (progressive over breakout candles)
    # Creates strong directional movement to trigger high ADX
    multiplier = -1 if breakout_direction == 'down' else 1

    # Generate progressive price move
    move_steps = []
    for i in range(n_breakout_candles):
        # Progressive move: starts slow, accelerates (simulates breakout momentum)
        progress = (i + 1) / n_breakout_candles
        # Use quadratic progression for acceleration effect
        move_pct = breakout_magnitude * progress * progress * multiplier
        move_steps.append(move_pct)

    # Apply moves to breakout candles
    breakout_indices = df.index[breakout_mask]

    for i, idx in enumerate(breakout_indices):
        move = move_steps[i]

        # Scale prices
        current_close = df.loc[idx, 'close']
        scaled_close = reference_price * (1 + move)

        # Calculate scale factor for this candle
        scale = scaled_close / current_close if current_close != 0 else 1

        # Apply to OHLC
        df.loc[idx, 'close'] = scaled_close
        df.loc[idx, 'open'] = df.loc[idx, 'open'] * scale
        df.loc[idx, 'high'] = df.loc[idx, 'high'] * scale
        df.loc[idx, 'low'] = df.loc[idx, 'low'] * scale

        # Ensure OHLC constraints
        df.loc[idx, 'high'] = max(df.loc[idx, 'high'], df.loc[idx, 'close'], df.loc[idx, 'open'])
        df.loc[idx, 'low'] = min(df.loc[idx, 'low'], df.loc[idx, 'close'], df.loc[idx, 'open'])

        # Volume increases during breakout (1.5x base)
        df.loc[idx, 'volume'] = df.loc[idx, 'volume'] * 1.5

    return df
