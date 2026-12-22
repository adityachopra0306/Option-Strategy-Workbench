"""Pure strategy transformations and orchestration for the backtest export."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time
from typing import Any

import pandas as pd

from upstox_api import UpstoxClient


@dataclass(frozen=True)
class BacktestConfig:
    start_date: date
    end_date: date
    entry_time: time
    put_sell_distance: float
    put_buy_distance: float
    expiry: date
    call_sell_distance: float
    num_lots: int
    candle_interval_minutes: int
    symbol: str


def nearest_50(price: float) -> int:
    """Round a positive price to its nearest 50, with midpoint ties rounded up."""
    return int((float(price) + 25) // 50) * 50


def select_entry_rows(candles: pd.DataFrame, entry_time: time) -> pd.DataFrame:
    if candles.empty:
        raise ValueError("Upstox returned no underlying candles for the selected date range.")
    local_times = candles["timestamp"].dt.tz_convert("Asia/Kolkata")
    selected = candles.loc[
        (local_times.dt.hour == entry_time.hour)
        & (local_times.dt.minute == entry_time.minute)
        & (local_times.dt.second == entry_time.second)
    ].copy()
    if selected.empty:
        raise ValueError(
            "No candles matched the selected trade entry time. "
            "Check the market session, date range, and candle interval."
        )
    selected["timestamp"] = selected["timestamp"].dt.tz_localize(None)
    selected["ATM_strike"] = selected["close"].map(nearest_50)
    return selected.reset_index(drop=True)


def apply_strike_distances(frame: pd.DataFrame, config: BacktestConfig) -> pd.DataFrame:
    result = frame.copy()
    result["PUT_strike_to_sell"] = result["ATM_strike"] - config.put_sell_distance
    result["PUT_strike_to_buy"] = result["ATM_strike"] - config.put_buy_distance
    result["CALL_strike_to_sell"] = result["ATM_strike"] + config.call_sell_distance
    return result


def build_backtest_data(
    client: UpstoxClient,
    config: BacktestConfig,
) -> tuple[pd.DataFrame, str]:
    """Fetch underlying candles, select entry times, then attach option premiums."""
    underlying_key, display_symbol = client.resolve_underlying(config.symbol)
    candles = client.fetch_underlying_candles(
        underlying_key,
        config.start_date,
        config.end_date,
        config.candle_interval_minutes,
    )
    trades = apply_strike_distances(select_entry_rows(candles, config.entry_time), config)

    expired = config.expiry < date.today()
    contracts = client.get_option_contracts(underlying_key, config.expiry, expired)
    option_specs = {
        "PUT_premium_sold": ("PUT_strike_to_sell", "PE"),
        "PUT_premium_bought": ("PUT_strike_to_buy", "PE"),
        "CALL_premium_sold": ("CALL_strike_to_sell", "CE"),
    }
    candle_cache: dict[tuple[str, date], pd.DataFrame] = {}
    premiums: dict[str, list[Any]] = {column: [] for column in option_specs}

    for _, row in trades.iterrows():
        timestamp = pd.Timestamp(row["timestamp"])
        trading_date = timestamp.date()
        for premium_column, (strike_column, option_type) in option_specs.items():
            strike = float(row[strike_column])
            instrument_key = contracts.get((strike, option_type))
            if instrument_key is None:
                raise ValueError(
                    f"Upstox returned no {option_type} contract at strike {strike:g} "
                    f"for expiry {config.expiry.isoformat()}."
                )
            cache_key = (instrument_key, trading_date)
            if cache_key not in candle_cache:
                candle_cache[cache_key] = client.fetch_option_candles(
                    instrument_key,
                    trading_date,
                    expired,
                )
            option_candles = candle_cache[cache_key]
            matching = option_candles.loc[
                option_candles["timestamp"].dt.tz_localize(None) == timestamp
            ]
            premiums[premium_column].append(
                None if matching.empty else float(matching.iloc[0]["close"])
            )

    for column, values in premiums.items():
        trades[column] = values
    return trades, display_symbol


def workbook_metadata(
    config: BacktestConfig,
    display_symbol: str,
    row_count: int,
) -> dict[str, Any]:
    return {
        "Symbol": display_symbol,
        "Start date": config.start_date.isoformat(),
        "End date": config.end_date.isoformat(),
        "Trade entry time": config.entry_time.strftime("%H:%M:%S"),
        "Expiry": config.expiry.isoformat(),
        "Put sell distance": config.put_sell_distance,
        "Put buy distance": config.put_buy_distance,
        "Call sell distance": config.call_sell_distance,
        "Number of lots": config.num_lots,
        "Underlying candle interval (minutes)": config.candle_interval_minutes,
        "Trade rows": row_count,
    }
