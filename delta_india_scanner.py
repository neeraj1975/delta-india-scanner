
# delta_india_scanner.py
# Streamlit dashboard for Delta Exchange (India) — prices + simple trend labels
#
# Run:
#   pip install -r requirements.txt
#   streamlit run delta_india_scanner.py
#
# Notes:
# - Uses public endpoints (no API key): /v2/products and /v2/tickers
# - Trend is computed from 24h change % and position within the 24h high-low range.
# - Set the refresh interval from the UI (default 5s).

import os
import time
import requests
import pandas as pd
import numpy as np
import streamlit as st

BASE_URL = os.environ.get("DELTA_BASE_URL", "https://api.india.delta.exchange")

def fetch_products(show_only_perps: bool = True) -> pd.DataFrame:
    url = f"{BASE_URL}/v2/products"
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    payload = r.json()
    items = payload.get("result") or payload.get("products") or []
    rows = []
    for p in items:
        symbol = p.get("symbol") or p.get("symbol_name")
        if not symbol:
            continue
        ctype = str(p.get("contract_type") or p.get("contract_type_name") or "").lower()
        state = str(p.get("state") or p.get("is_active") or "live").lower()
        if show_only_perps and "perpetual" not in ctype:
            continue
        if state not in ("live", "true", "1"):
            continue
        rows.append({
            "symbol": symbol,
            "name": p.get("description") or symbol,
            "contract_type": ctype,
        })
    return pd.DataFrame(rows)

def fetch_tickers() -> pd.DataFrame:
    url = f"{BASE_URL}/v2/tickers"
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    payload = r.json()
    items = payload.get("result") or payload.get("tickers") or []
    rows = []
    for t in items:
        sym = t.get("symbol")
        if not sym:
            continue
        last = t.get("last_price", t.get("close"))
        mark = t.get("mark_price")
        high = t.get("high", t.get("high_price"))
        low  = t.get("low",  t.get("low_price"))
        chg  = t.get("change_percent", t.get("price_change_percent_24h"))
        volu = t.get("volume_usd_24h", t.get("volume_24h_usd"))
        rows.append({
            "symbol": sym,
            "last": float(last or 0),
            "mark": float(mark or 0),
            "high": float(high or 0),
            "low":  float(low or 0),
            "change_pct": float(chg or 0),
            "vol_usd_24h": float(volu or 0),
        })
    return pd.DataFrame(rows)

def compute_trend(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # position in 24h range (0..1), handle division by zero
    range_size = (df["high"] - df["low"]).replace(0, np.nan)
    df["pos_in_range"] = (df["last"] - df["low"]) / range_size
    df["pos_in_range"] = df["pos_in_range"].clip(0, 1).fillna(0.5)

    # Trend label based on change % and position in range
    def label_row(row):
        ch = row.get("change_pct", 0)
        pos = row.get("pos_in_range", 0.5)
        if ch >= 7 and pos >= 0.70:
            return "Strong Uptrend"
        if ch >= 3 and pos >= 0.55:
            return "Uptrend"
        if ch <= -7 and pos <= 0.30:
            return "Strong Downtrend"
        if ch <= -3 and pos <= 0.45:
            return "Downtrend"
        return "Sideways"

    df["trend"] = df.apply(label_row, axis=1)

    # Simple numeric score (for sorting): strong up=+2, up=+1, sideways=0, down=-1, strong down=-2
    score_map = {
        "Strong Uptrend": 2,
        "Uptrend": 1,
        "Sideways": 0,
        "Downtrend": -1,
        "Strong Downtrend": -2,
    }
    df["trend_score"] = df["trend"].map(score_map).fillna(0)

    return df

def format_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # Order & rounding
    cols = ["symbol","name","last","mark","change_pct","high","low","vol_usd_24h","pos_in_range","trend","trend_score"]
    df = df[cols]
    df["last"] = df["last"].round(6)
    df["mark"] = df["mark"].round(6)
    df["change_pct"] = df["change_pct"].round(2)
    df["high"] = df["high"].round(6)
    df["low"] = df["low"].round(6)
    df["vol_usd_24h"] = df["vol_usd_24h"].round(0)
    df["pos_in_range"] = (df["pos_in_range"] * 100).round(1)  # show as %
    df = df.rename(columns={"pos_in_range": "pos_in_24h_range_%", "change_pct": "%24h"})
    return df

st.set_page_config(page_title="Delta India — Crypto Scanner", layout="wide")
st.title("Delta Exchange India — All Markets Scanner (Prices + Trend)")

with st.sidebar:
    st.subheader("Settings")
    refresh_secs = st.number_input("Auto-refresh (seconds)", min_value=2, max_value=60, value=5, step=1)
    min_vol = st.number_input("Min 24h Volume (USD)", min_value=0, max_value=50_000_000, value=0, step=1000)
    show_only_perps = st.checkbox("Perpetuals only", value=True)
    sort_by = st.selectbox("Sort by", ["trend_score","%24h","vol_usd_24h","symbol"])
    sort_desc = st.checkbox("Sort descending", value=True)
    trend_filter = st.multiselect(
        "Show trends",
        ["Strong Uptrend","Uptrend","Sideways","Downtrend","Strong Downtrend"],
        default=["Strong Uptrend","Uptrend","Sideways","Downtrend","Strong Downtrend"],
    )

st.caption(f"Base URL: {BASE_URL} — using public endpoints, no API key required.")

# Auto-refresh
st_autorefresh = st.experimental_rerun  # compatibility shim in case of Streamlit versions
st_autorefresh_count = st.experimental_get_query_params()

# Use Streamlit's built-in autorefresh utility if available
try:
    from streamlit_autorefresh import st_autorefresh as _auto
    _auto(interval=refresh_secs * 1000, key="auto_refresh_key")
except Exception:
    # Fallback: simple time.sleep loop with rerun at the end of script execution is not ideal in Streamlit,
    # so we rely on the widget above to change state and trigger re-renders.
    pass

# Fetch & merge
try:
    products = fetch_products(show_only_perps=show_only_perps)
    tickers = fetch_tickers()
    if products.empty:
        st.warning("No products returned. Try toggling 'Perpetuals only' or check connectivity.")
    df = products.merge(tickers, on="symbol", how="left")
    # Fill NaNs for missing tickers
    for col in ["last","mark","high","low","change_pct","vol_usd_24h"]:
        if col in df.columns:
            df[col] = df[col].fillna(0.0)

    df = compute_trend(df)
    if min_vol > 0:
        df = df[df["vol_usd_24h"] >= float(min_vol)]
    df = format_df(df)

    if trend_filter:
        df = df[df["trend"].isin(trend_filter)]

    df = df.sort_values(by=sort_by, ascending=not sort_desc).reset_index(drop=True)

    st.dataframe(df, use_container_width=True)

    # Quick summaries
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("Markets", len(df))
    with col2:
        st.metric("Strong Uptrends", int((df["trend"]=="Strong Uptrend").sum()))
    with col3:
        st.metric("Uptrends", int((df["trend"]=="Uptrend").sum()))
    with col4:
        st.metric("Sideways", int((df["trend"]=="Sideways").sum()))
    with col5:
        st.metric("Down/Strong Down", int((df["trend"].isin(["Downtrend","Strong Downtrend"])).sum()))

except requests.HTTPError as e:
    st.error(f"HTTP error from Delta API: {e}")
except Exception as e:
    st.error(f"Unexpected error: {e}")
