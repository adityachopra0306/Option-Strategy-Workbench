"""Small, reusable Upstox API client for market and option-history data."""

from __future__ import annotations

import time
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote

import pandas as pd
import requests


class UpstoxApiError(RuntimeError):
    """Raised when Upstox rejects a request or returns an invalid response."""


class UpstoxClient:
    BASE_URL = "https://api.upstox.com"

    def __init__(
        self,
        token: str,
        session: requests.Session | None = None,
        request_interval: float = 0.12,
    ) -> None:
        if not token.strip():
            raise ValueError("An Upstox access token is required.")
        self._session = session or requests.Session()
        self._session.headers.update(
            {
                "Authorization": f"Bearer {token.strip()}",
                "Accept": "application/json",
            }
        )
        self._request_interval = request_interval
        self._last_request_at = 0.0

    def _get(self, url: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        wait = self._request_interval - (time.monotonic() - self._last_request_at)
        if wait > 0:
            time.sleep(wait)
        try:
            response = self._session.get(url, params=params, timeout=30)
            self._last_request_at = time.monotonic()
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as exc:
            detail = ""
            if exc.response is not None:
                detail = f" Upstox response: {exc.response.text[:500]}"
            raise UpstoxApiError(f"Upstox request failed: {exc}.{detail}") from exc
        except ValueError as exc:
            raise UpstoxApiError("Upstox returned invalid JSON.") from exc

        if not isinstance(payload, dict) or payload.get("status") == "error":
            raise UpstoxApiError(f"Upstox returned an error response: {payload}")
        return payload

    def resolve_underlying(self, symbol: str) -> tuple[str, str]:
        """Resolve an Upstox key directly or search NSE index/equity instruments."""
        query = symbol.strip()
        if not query:
            raise ValueError("Enter a symbol or Upstox instrument key.")
        if "|" in query:
            return query, query

        payload = self._get(
            f"{self.BASE_URL}/v2/instruments/search",
            params={
                "query": query[:50],
                "exchanges": "NSE",
                "segments": "INDEX,EQ",
                "records": "30",
            },
        )
        instruments = payload.get("data", [])
        if not isinstance(instruments, list):
            raise UpstoxApiError("Instrument search returned an unexpected response.")

        normalized = query.casefold()
        exact = [
            item
            for item in instruments
            if any(
                str(item.get(field, "")).strip().casefold() == normalized
                for field in ("trading_symbol", "name", "short_name")
            )
        ]
        candidates = exact or instruments
        if not candidates:
            raise UpstoxApiError(f"No NSE index or equity matched '{query}'.")

        chosen = sorted(
            candidates,
            key=lambda item: (
                0 if item.get("instrument_type") == "INDEX" else 1,
                str(item.get("trading_symbol", "")),
            ),
        )[0]
        key = chosen.get("instrument_key")
        if not key:
            raise UpstoxApiError("Instrument search result did not include an instrument key.")
        label = str(chosen.get("trading_symbol") or chosen.get("name") or key)
        return str(key), label

    def fetch_underlying_candles(
        self,
        instrument_key: str,
        start_date: date,
        end_date: date,
        interval_minutes: int,
    ) -> pd.DataFrame:
        """Fetch V3 minute candles in chunks within Upstox's range limits."""
        if not 1 <= interval_minutes <= 300:
            raise ValueError("Candle interval must be from 1 to 300 minutes.")
        if end_date < start_date:
            raise ValueError("End date must be on or after start date.")

        max_days = 30 if interval_minutes <= 15 else 90
        encoded_key = quote(instrument_key, safe="")
        records: list[list[Any]] = []
        chunk_start = start_date
        while chunk_start <= end_date:
            chunk_end = min(end_date, chunk_start + timedelta(days=max_days - 1))
            payload = self._get(
                f"{self.BASE_URL}/v3/historical-candle/{encoded_key}/minutes/"
                f"{interval_minutes}/{chunk_end.isoformat()}/{chunk_start.isoformat()}"
            )
            records.extend(payload.get("data", {}).get("candles", []))
            chunk_start = chunk_end + timedelta(days=1)

        return self._candles_to_frame(records)

    def get_option_contracts(
        self,
        underlying_key: str,
        expiry: date,
        expired: bool,
    ) -> dict[tuple[float, str], str]:
        endpoint = (
            "/v2/expired-instruments/option/contract"
            if expired
            else "/v2/option/contract"
        )
        payload = self._get(
            f"{self.BASE_URL}{endpoint}",
            params={
                "instrument_key": underlying_key,
                "expiry_date": expiry.isoformat(),
            },
        )
        contracts = payload.get("data", [])
        if not isinstance(contracts, list):
            raise UpstoxApiError("Option-contract lookup returned an unexpected response.")

        result: dict[tuple[float, str], str] = {}
        for contract in contracts:
            key = contract.get("instrument_key")
            strike = contract.get("strike_price")
            option_type = contract.get("instrument_type")
            if key and strike is not None and option_type in {"PE", "CE"}:
                result[(float(strike), str(option_type))] = str(key)
        return result

    def fetch_option_candles(
        self,
        instrument_key: str,
        trading_date: date,
        expired: bool,
    ) -> pd.DataFrame:
        """Fetch one-minute option candles for a single trading date."""
        encoded_key = quote(instrument_key, safe="")
        if expired:
            url = (
                f"{self.BASE_URL}/v2/expired-instruments/historical-candle/"
                f"{encoded_key}/1minute/{trading_date.isoformat()}/{trading_date.isoformat()}"
            )
        else:
            url = (
                f"{self.BASE_URL}/v3/historical-candle/{encoded_key}/minutes/1/"
                f"{trading_date.isoformat()}/{trading_date.isoformat()}"
            )
        payload = self._get(url)
        records = payload.get("data", {}).get("candles", [])
        return self._candles_to_frame(records)

    @staticmethod
    def _candles_to_frame(records: list[list[Any]]) -> pd.DataFrame:
        columns = ["timestamp", "open", "high", "low", "close", "volume", "open_interest"]
        if not records:
            return pd.DataFrame(columns=columns)
        frame = pd.DataFrame(records, columns=columns)
        frame["timestamp"] = (
            pd.to_datetime(frame["timestamp"], utc=True)
            .dt.tz_convert("Asia/Kolkata")
        )
        return frame.sort_values("timestamp").drop_duplicates("timestamp").reset_index(drop=True)
