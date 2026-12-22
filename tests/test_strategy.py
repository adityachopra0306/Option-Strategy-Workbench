from datetime import date, time
import unittest

import pandas as pd

from options_data_app.strategy import (
    BacktestConfig,
    apply_strike_distances,
    build_backtest_data,
    nearest_50,
    select_entry_rows,
)


class StrategyTests(unittest.TestCase):
    def test_nearest_50_uses_half_up_rounding(self):
        self.assertEqual(nearest_50(24_524.99), 24_500)
        self.assertEqual(nearest_50(24_525), 24_550)
        self.assertEqual(nearest_50(24_576), 24_600)

    def test_select_entry_rows_keeps_only_matching_local_time(self):
        candles = pd.DataFrame(
            {
                "timestamp": pd.to_datetime(
                    [
                        "2024-01-02T09:20:00+05:30",
                        "2024-01-02T09:21:00+05:30",
                        "2024-01-03T09:20:00+05:30",
                    ],
                    utc=True,
                ).tz_convert("Asia/Kolkata"),
                "open": [24_500, 24_520, 24_600],
                "high": [24_550, 24_540, 24_650],
                "low": [24_480, 24_500, 24_590],
                "close": [24_525, 24_521, 24_574],
                "volume": [10, 11, 12],
                "open_interest": [0, 0, 0],
            }
        )

        selected = select_entry_rows(candles, time(9, 20))

        self.assertEqual(len(selected), 2)
        self.assertEqual(selected["ATM_strike"].tolist(), [24_550, 24_550])
        self.assertTrue(all(value.tzinfo is None for value in selected["timestamp"]))

    def test_strike_distances_apply_to_each_atm_strike(self):
        frame = pd.DataFrame({"ATM_strike": [24_500, 24_550]})
        config = BacktestConfig(
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 2),
            entry_time=time(9, 20),
            put_sell_distance=100,
            put_buy_distance=200,
            expiry=date(2024, 1, 25),
            call_sell_distance=150,
            num_lots=1,
            candle_interval_minutes=1,
            symbol="NIFTY",
        )

        result = apply_strike_distances(frame, config)

        self.assertEqual(result["PUT_strike_to_sell"].tolist(), [24_400, 24_450])
        self.assertEqual(result["PUT_strike_to_buy"].tolist(), [24_300, 24_350])
        self.assertEqual(result["CALL_strike_to_sell"].tolist(), [24_650, 24_700])

    def test_backtest_fetches_and_attaches_the_three_option_premiums(self):
        timestamp = pd.Timestamp.combine(date.today(), time(9, 20)).tz_localize(
            "Asia/Kolkata"
        )
        candles = pd.DataFrame(
            {
                "timestamp": [timestamp],
                "open": [24_500],
                "high": [24_550],
                "low": [24_480],
                "close": [24_520],
                "volume": [10],
                "open_interest": [0],
            }
        )

        class FakeClient:
            def resolve_underlying(self, symbol):
                return "NSE_INDEX|Nifty 50", "NIFTY"

            def fetch_underlying_candles(self, *args):
                return candles

            def get_option_contracts(self, underlying_key, expiry, expired):
                self.expired = expired
                return {
                    (24_400.0, "PE"): "put-sell",
                    (24_300.0, "PE"): "put-buy",
                    (24_600.0, "CE"): "call-sell",
                }

            def fetch_option_candles(self, instrument_key, trading_date, expired):
                return pd.DataFrame(
                    {
                        "timestamp": [timestamp],
                        "close": {
                            "put-sell": [120.0],
                            "put-buy": [80.0],
                            "call-sell": [95.0],
                        }[instrument_key],
                    }
                )

        config = BacktestConfig(
            start_date=date.today(),
            end_date=date.today(),
            entry_time=time(9, 20),
            put_sell_distance=100,
            put_buy_distance=200,
            expiry=date(2099, 1, 1),
            call_sell_distance=100,
            num_lots=1,
            candle_interval_minutes=1,
            symbol="NIFTY",
        )
        client = FakeClient()

        data, label = build_backtest_data(client, config)

        self.assertEqual(label, "NIFTY")
        self.assertEqual(data.loc[0, "PUT_premium_sold"], 120.0)
        self.assertEqual(data.loc[0, "PUT_premium_bought"], 80.0)
        self.assertEqual(data.loc[0, "CALL_premium_sold"], 95.0)
        self.assertFalse(client.expired)


if __name__ == "__main__":
    unittest.main()
