# Volta Options Workbench

A Streamlit desktop-friendly web app that collects underlying OHLCV candles and option premiums through the Upstox API, applies the requested entry-time/strike rules, and downloads the result as an Excel workbook.

## Features

- NSE index and equity symbols are resolved through Upstox instrument search. A full Upstox instrument key can also be entered directly.
- Underlying candles use Upstox Historical Candle Data V3, with date-range chunking for its documented retrieval limits.
- Rows are filtered to the selected entry time in Indian Standard Time.
- `ATM_strike` rounds the close to the nearest 50; exact 25-point ties round upward.
- Three requested option contracts are resolved for the selected expiry and their one-minute close premiums are matched to each entry timestamp.
- The Excel workbook has a **Backtest Data** sheet and a **Run Details** sheet.
- The interface uses a high-contrast dark theme and an editable 24-hour `HH:MM` entry-time field.

## Setup

1. Install Python 3.10 or newer.
2. In this folder, create and activate a virtual environment, then install dependencies:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set `UPSTOX_TOKEN` to your Upstox access token, or enter the token in the app sidebar. The app does not persist a token entered in the UI.
4. Start the application:

   ```powershell
   streamlit run app.py
   ```

5. Enter the symbol, dates, entry time, option expiry, strike distances, lot count, and candle interval. Generate and download the workbook.

## Notes and limitations

- Entry time and candle timestamps are interpreted in `Asia/Kolkata`. If the selected interval does not produce a candle at the requested time, no trade rows are generated.
- The underlying candle interval is configurable from 1 to 300 minutes; Upstox V3 supports minute intervals through 300 minutes.
- Option premium values are the close of the one-minute option candle at the exact entry timestamp. Missing premium candles are left blank and reported in the UI; a strike with no matching contract stops generation with an explicit error.
- Retrieving expired option contracts and their historical candles uses Upstox's expired-instrument APIs, which Upstox documents as requiring the Plus plan.
- Upstox historical intraday data is available from January 2022. API access, data availability, and rate limits are controlled by Upstox and the account's entitlements.
- `Number of lots` is recorded in workbook metadata; this application does not calculate position P&L.

## Project structure

```text
app.py                         Streamlit UI and input validation
upstox_api.py                  Reusable authenticated Upstox API client
options_data_app/
  strategy.py                  Entry filtering, strike calculation, premium lookup
  excel_export.py              Excel workbook creation
tests/
  test_strategy.py             Focused strategy-rule tests
```

## Validation

Run the focused tests with the standard library:

```powershell
python -m unittest discover -s tests -v
```

## Upstox API references

- [Instrument Search](https://upstox.com/developer/api-documentation/instrument-search/)
- [Historical Candle Data V3](https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/)
- [Option Contracts](https://upstox.com/developer/api-documentation/get-option-contracts/)
- [Expired Option Contracts](https://upstox.com/developer/api-documentation/get-expired-option-contracts/)
- [Expired Historical Candle Data](https://upstox.com/developer/api-documentation/get-expired-historical-candle-data/)
