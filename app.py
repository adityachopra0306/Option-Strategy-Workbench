"""Streamlit UI for generating an Upstox options strategy workbook."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta

import streamlit as st
from dotenv import load_dotenv

from options_data_app.excel_export import create_workbook
from options_data_app.strategy import (
    BacktestConfig,
    build_backtest_data,
    workbook_metadata,
)
from upstox_api import UpstoxApiError, UpstoxClient


load_dotenv()
st.set_page_config(
    page_title="Options Strategy Workbench",
    layout="wide",
    initial_sidebar_state="expanded",
)

with st.sidebar:
    st.subheader("Upstox")
    env_token = os.getenv("UPSTOX_TOKEN", "")
    token = st.text_input(
        "Access token",
        value="",
        type="password",
        placeholder="Paste token",
    )
    if env_token and not token:
        st.success("Environment token detected")

palette = {
    "page": "#101815",
    "surface": "#19231f",
    "raised": "#22312b",
    "text": "#eef5f0",
    "muted": "#c0cec5",
    "border": "#40534a",
    "accent": "#57c995",
    "accent_text": "#10251b",
    "hero_a": "#12271f",
    "hero_b": "#1b4936",
}

st.markdown(
    f"""
    <style>
    :root {{
      color-scheme: dark;
      --primary-color: {palette["accent"]};
      --background-color: {palette["page"]};
      --secondary-background-color: {palette["raised"]};
      --text-color: {palette["text"]};
      --border-color: {palette["border"]};
      --base: dark;
      --volta-page: {palette["page"]};
      --volta-surface: {palette["surface"]};
      --volta-raised: {palette["raised"]};
      --volta-text: {palette["text"]};
      --volta-muted: {palette["muted"]};
      --volta-border: {palette["border"]};
      --volta-accent: {palette["accent"]};
      --volta-accent-text: {palette["accent_text"]};
    }}
    html, body, [data-testid="stAppViewContainer"], .stApp {{
      background-color: var(--volta-page);
      color: var(--volta-text);
    }}
    [data-testid="stHeader"] {{ background: var(--volta-page); }}
    [data-testid="stSidebar"] {{ background: var(--volta-surface); border-right: 1px solid var(--volta-border); }}
    [data-testid="stSidebar"] * {{ color: var(--volta-text); }}
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] *,
    [data-testid="stSidebar"] [data-testid="stHelp"] {{ color: var(--volta-muted); }}
    .main .block-container {{ max-width: 1200px; padding-top: 1.5rem; padding-bottom: 3rem; }}
    [data-testid="stForm"] {{
      background: var(--volta-surface);
      border: 1px solid var(--volta-border);
      border-radius: 16px;
      padding: 1.35rem;
    }}
    [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label,
    [data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] li {{
      color: var(--volta-text);
    }}
    [data-testid="stWidgetLabel"] svg {{ color: var(--volta-muted); opacity: 1; }}
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] *,
    [data-testid="stTooltipContent"], [data-testid="stHelp"] {{
      color: var(--volta-muted);
    }}
    div[data-baseweb="input"], div[data-baseweb="input"] > div,
    div[data-baseweb="select"] > div,
    div[data-baseweb="base-input"], [data-baseweb="textarea"] {{
      background-color: var(--volta-raised) !important;
      border-color: var(--volta-border) !important;
      color: var(--volta-text) !important;
    }}
    input, textarea, [data-baseweb="select"] *, [data-baseweb="input"] *,
    [data-baseweb="datepicker"] * {{ color: var(--volta-text); }}
    input::placeholder, input::-webkit-input-placeholder,
    textarea::placeholder, textarea::-webkit-input-placeholder {{
      color: var(--volta-muted) !important;
      opacity: 1 !important;
      -webkit-text-fill-color: var(--volta-muted) !important;
    }}
    [data-testid="stForm"] [data-testid="stVerticalBlockBorderWrapper"] {{
      background: var(--volta-raised);
      border-color: var(--volta-border);
      border-radius: 12px;
      padding: .7rem .8rem;
    }}
    [data-testid="stButton"] button, [data-testid="stDownloadButton"] button {{
      border-color: var(--volta-accent);
      color: var(--volta-accent);
    }}
    [data-testid="stButton"] button[kind="primary"],
    [data-testid="stDownloadButton"] button[kind="primary"],
    [data-testid="stFormSubmitButton"] button {{
      background: var(--volta-accent);
      border-color: var(--volta-accent);
      color: var(--volta-accent-text);
      font-weight: 700;
    }}
    [data-testid="stDataFrame"], [data-testid="stTable"] {{
      border: 1px solid var(--volta-border);
      border-radius: 12px;
    }}
    .volta-hero {{
      position: relative;
      overflow: hidden;
      padding: 1.35rem 1.6rem;
      margin-bottom: 1.15rem;
      border-radius: 18px;
      background: linear-gradient(115deg, {palette["hero_a"]}, {palette["hero_b"]});
      color: #ffffff;
    }}
    .volta-hero::after {{
      content: "";
      position: absolute;
      width: 210px;
      height: 210px;
      right: -45px;
      top: -95px;
      border: 1px solid rgba(255,255,255,.22);
      border-radius: 50%;
      box-shadow: 0 0 0 24px rgba(255,255,255,.05), 0 0 0 50px rgba(255,255,255,.035);
    }}
    .volta-hero h1 {{ color: #ffffff !important; margin: 0; font-size: 1.7rem; }}
    .section-heading {{
      margin: .15rem 0 .9rem;
      padding: .15rem .25rem .7rem;
      color: var(--volta-text);
      border-bottom: 1px solid var(--volta-border);
      font-size: 1.05rem;
      font-weight: 750;
      letter-spacing: .01em;
    }}
    .section-heading span {{ color: var(--volta-accent); font-variant-numeric: tabular-nums; margin-right: .55rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="volta-hero">
      <h1>Options strategy workbench</h1>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.form("backtest_inputs", enter_to_submit=False):
    st.markdown(
        '<div class="section-heading"><span>01</span> Market window & contract</div>',
        unsafe_allow_html=True,
    )
    date_col, end_col, time_col = st.columns(3)
    with date_col:
        start_date = st.date_input(
            "History start date",
            value=date.today() - timedelta(days=7),
            help="First calendar date to request underlying candles for.",
        )
    with end_col:
        end_date = st.date_input(
            "History end date",
            value=date.today(),
            help="Last calendar date to request underlying candles for.",
        )
    with time_col:
        entry_time_text = st.text_input(
            "Daily entry time (IST)",
            value="10:00",
            max_chars=5,
            placeholder="HH:MM",
        )

    symbol_col, expiry_input_col, interval_col = st.columns(3)
    with symbol_col:
        symbol = st.text_input(
            "Underlying symbol / instrument key",
            value="NIFTY50",
        )
    with expiry_input_col:
        expiry = st.date_input(
            "Options contract expiry",
            value=date.today(),
        )
    with interval_col:
        candle_gap = st.number_input(
            "Underlying candle interval (minutes)",
            min_value=1,
            max_value=300,
            value=1,
            step=1,
        )

    st.markdown(
        '<div class="section-heading"><span>02</span> Strike offsets & position size</div>',
        unsafe_allow_html=True,
    )
    sell_col, buy_col, call_col, lots_col = st.columns(4)
    with sell_col:
        put_sell_distance = st.number_input(
            "PUT strike to sell distance (points)",
            min_value=0.0,
            value=300.0,
            step=50.0,
        )
    with buy_col:
        put_buy_distance = st.number_input(
            "PUT strike to buy distance (points)",
            min_value=0.0,
            value=200.0,
            step=50.0,
        )
    with call_col:
        call_sell_distance = st.number_input(
            "CALL strike to sell distance (points)",
            min_value=0.0,
            value=100.0,
            step=50.0,
        )
    with lots_col:
        num_lots = st.number_input(
            "Position size (lots)",
            min_value=1,
            value=1,
            step=1,
        )

    submitted = st.form_submit_button(
        "Generate workbook",
        type="primary",
        use_container_width=True,
    )

try:
    entry_time_value = datetime.strptime(entry_time_text.strip(), "%H:%M")
    if entry_time_value.strftime("%H:%M") != entry_time_text.strip():
        entry_time_value = None
except ValueError:
    entry_time_value = None

if submitted:
    actual_token = token.strip() or env_token.strip()
    if entry_time_value is None:
        st.error("Enter the entry time in 24-hour HH:MM format, for example 09:20.")
    elif not actual_token:
        st.error("Add an Upstox access token in the sidebar or set UPSTOX_TOKEN in .env.")
    elif end_date < start_date:
        st.error("End date must be on or after start date.")
    elif not symbol.strip():
        st.error("Enter a symbol.")
    else:
        config = BacktestConfig(
            start_date=start_date,
            end_date=end_date,
            entry_time=entry_time_value.time(),
            put_sell_distance=float(put_sell_distance),
            put_buy_distance=float(put_buy_distance),
            expiry=expiry,
            call_sell_distance=float(call_sell_distance),
            num_lots=int(num_lots),
            candle_interval_minutes=int(candle_gap),
            symbol=symbol.strip(),
        )
        try:
            with st.spinner("Fetching market candles and option premiums..."):
                data, display_symbol = build_backtest_data(UpstoxClient(actual_token), config)
                missing_count = int(data[["PUT_premium_sold", "PUT_premium_bought", "CALL_premium_sold"]].isna().sum().sum())
                workbook = create_workbook(
                    data,
                    workbook_metadata(config, display_symbol, len(data)),
                )
            st.success(f"Workbook ready for {display_symbol}: {len(data):,} entry rows.")
            if missing_count:
                st.warning(
                    f"{missing_count} option premium value(s) had no candle at the exact entry time. "
                    "These are blank in the workbook."
                )
            st.download_button(
                "Download Excel workbook",
                data=workbook,
                file_name=f"{display_symbol.replace(' ', '_')}_options_data_{start_date}_{end_date}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
                use_container_width=True,
            )
            st.dataframe(data, use_container_width=True, hide_index=True)
        except (UpstoxApiError, ValueError) as exc:
            st.error(str(exc))
