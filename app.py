import os
import json
from datetime import date, timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from google import genai
from google.genai import types
from google.ads.googleads.client import GoogleAdsClient

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="Recharge Ads Command Center",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------- CLEAN SAFE CSS (No opacity:0 hang risk) ----------------
st.markdown(
    """
    <style>
    .hero-banner {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 55%, #0F2942 100%);
        border: 1px solid rgba(56, 189, 248, 0.35);
        border-radius: 16px;
        padding: 18px 24px;
        margin-bottom: 18px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 12px;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.18);
    }
    .hero-title {
        color: #F8FAFC;
        font-size: 1.55rem;
        font-weight: 800;
        margin: 0;
    }
    .hero-sub {
        color: #94A3B8;
        font-size: 0.9rem;
        margin-top: 4px;
    }
    .live-pill {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(16, 185, 129, 0.14);
        border: 1px solid rgba(16, 185, 129, 0.45);
        color: #34D399;
        padding: 6px 14px;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 700;
    }
    .live-dot {
        width: 8px;
        height: 8px;
        background: #10B981;
        border-radius: 50%;
    }
    .date-badge {
        background: rgba(56, 189, 248, 0.14);
        border: 1px solid rgba(56, 189, 248, 0.45);
        color: #38BDF8;
        padding: 6px 14px;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 600;
    }
    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        padding: 16px 18px;
        border-radius: 14px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-3px);
        border-color: #38BDF8;
        box-shadow: 0 10px 20px rgba(14, 165, 233, 0.14);
    }
    div[data-testid="stMetricLabel"] p {
        color: #64748B !important;
        font-weight: 600 !important;
    }
    div[data-testid="stMetricValue"] {
        color: #0F172A !important;
        font-weight: 800 !important;
    }
    .health-card {
        border-radius: 14px;
        padding: 16px 20px;
        margin-bottom: 12px;
        border: 1px solid #E2E8F0;
        background: #FFFFFF;
        color: #0F172A;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }
    .health-critical { border-left: 5px solid #EF4444; }
    .health-warning { border-left: 5px solid #F59E0B; }
    .health-ok { border-left: 5px solid #10B981; }
    .hc-title { font-weight: 700; font-size: 1rem; margin-bottom: 4px; color: #0F172A; }
    .hc-desc { font-size: 0.9rem; color: #475569; margin-bottom: 6px; }
    .hc-sol { font-size: 0.88rem; color: #0369A1; font-weight: 600; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------- SAFE SECRET HELPER ----------------
def get_secret(key: str, default: str = "") -> str:
    val = os.getenv(key)
    if val:
        return val
    try:
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default

# ---------------- AUTH GATE ----------------
APP_PASSWORD = get_secret("APP_PASSWORD", "recharge2026")
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown(
        """
        <div class="hero-banner">
            <div>
                <div class="hero-title">⚡ Recharge Ads Command Center</div>
                <div class="hero-sub">AI-Powered Google Ads Intelligence & Auto-Fix Suite</div>
            </div>
            <div class="live-pill"><span class="live-dot"></span> SECURE ACCESS</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    pwd = st.text_input("Team Password daalein:", type="password")
    if st.button("Login", type="primary"):
        if pwd == APP_PASSWORD:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Galat password!")
    st.stop()

# ---------------- HELPERS ----------------
CURRENCY_SYMBOLS = {
    "INR": "₹",
    "GBP": "£",
    "USD": "$",
    "NZD": "NZ$",
    "EUR": "€",
    "AUD": "A$",
    "CAD": "C$",
    "AED": "AED ",
    "SGD": "S$",
}

def get_currency_symbol(code: str) -> str:
    return CURRENCY_SYMBOLS.get((code or "INR").upper(), f"{code} ")

def get_ads_client():
    config = {
        "client_id": get_secret("GOOGLE_ADS_CLIENT_ID"),
        "client_secret": get_secret("GOOGLE_ADS_CLIENT_SECRET"),
        "refresh_token": get_secret("GOOGLE_ADS_REFRESH_TOKEN"),
        "login_customer_id": get_secret("GOOGLE_ADS_LOGIN_CUSTOMER_ID").replace("-", "").strip(),
        "use_proto_plus": True,
    }
    missing = [k for k, v in config.items() if k != "use_proto_plus" and not v]
    if missing:
        raise ValueError(f"Missing Google Ads secrets: {', '.join(missing)}")
    return GoogleAdsClient.load_from_dict(config)

def flatten_dict(d, parent_key="", sep="."):
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

def pct_delta(curr_val: float, prev_val: float):
    if prev_val <= 0:
        return None
    diff = ((curr_val - prev_val) / prev_val) * 100
    return f"{diff:+.1f}% vs prev"

# ---------------- CACHED DATA FETCHERS ----------------
@st.cache_data(ttl=3600)
def fetch_mcc_accounts():
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    login_id = get_secret("GOOGLE_ADS_LOGIN_CUSTOMER_ID").replace("-", "").strip()
    query = """
        SELECT
            customer_client.id,
            customer_client.descriptive_name,
            customer_client.status,
            customer_client.currency_code,
            customer_client.manager
        FROM customer_client
        WHERE customer_client.manager = FALSE
          AND customer_client.status = 'ENABLED'
        ORDER BY customer_client.descriptive_name
    """
    accounts = []
    for batch in ga_service.search_stream(customer_id=login_id, query=query):
        for row in batch.results:
            cc = row.customer_client
            accounts.append({
                "customer_id": str(cc.id),
                "name": cc.descriptive_name or f"Account {cc.id}",
                "status": cc.status.name,
                "currency_code": cc.currency_code or "INR",
            })
    return accounts

@st.cache_data(ttl=600)
def fetch_campaign_metrics(customer_id: str, start_str: str, end_str: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = f"""
        SELECT
            campaign.id,
            campaign.name,
            campaign.status,
            metrics.cost_micros,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.conversions_value,
            metrics.search_impression_share,
            metrics.search_budget_lost_impression_share,
            metrics.search_rank_lost_impression_share
        FROM campaign
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND campaign.status != 'REMOVED'
          AND metrics.impressions > 0
        ORDER BY metrics.cost_micros DESC
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            m = row.metrics
            spend = round(m.cost_micros / 1_000_000, 2)
            impr = int(m.impressions)
            clicks = int(m.clicks)
            conv = round(float(m.conversions), 2)
            conv_val = round(float(m.conversions_value), 2)
            ctr = round((clicks / impr * 100), 2) if impr > 0 else 0.0
            cpc = round((spend / clicks), 2) if clicks > 0 else 0.0
            cpa = round((spend / conv), 2) if conv > 0 else 0.0
            cvr = round((conv / clicks * 100), 2) if clicks > 0 else 0.0
            roas = round((conv_val / spend), 2) if spend > 0 else 0.0
            sis = round(m.search_impression_share * 100, 1) if m.search_impression_share else 0.0
            lost_b = round(m.search_budget_lost_impression_share * 100, 1) if m.search_budget_lost_impression_share else 0.0
            lost_r = round(m.search_rank_lost_impression_share * 100, 1) if m.search_rank_lost_impression_share else 0.0
            rows.append({
                "Campaign": row.campaign.name,
                "Status": row.campaign.status.name,
                "Spend": spend,
                "Impressions": impr,
                "Clicks": clicks,
                "CTR (%)": ctr,
                "Avg CPC": cpc,
                "Conversions": conv,
                "CVR (%)": cvr,
                "CPA": cpa,
                "ROAS": roas,
                "Search IS (%)": sis,
                "Lost IS Budget (%)": lost_b,
                "Lost IS Rank (%)": lost_r,
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_daily_trend(customer_id: str, start_str: str, end_str: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = f"""
        SELECT
            segments.date,
            metrics.cost_micros,
            metrics.clicks,
            metrics.conversions
        FROM customer
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
        ORDER BY segments.date ASC
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            rows.append({
                "Date": row.segments.date,
                "Spend": round(row.metrics.cost_micros / 1_000_000, 2),
                "Clicks": int(row.metrics.clicks),
                "Conversions": round(float(row.metrics.conversions), 2),
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_conversion_actions(customer_id: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return []
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = """
        SELECT
            conversion_action.id,
            conversion_action.resource_name,
            conversion_action.name,
            conversion_action.category,
            conversion_action.status,
            conversion_action.primary_for_goal,
            conversion_action.counting_type,
            conversion_action.type
        FROM conversion_action
        WHERE conversion_action.status = 'ENABLED'
    """
    actions = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            ca = row.conversion_action
            actions.append({
                "id": str(ca.id),
                "resource_name": ca.resource_name,
                "name": ca.name,
                "category": ca.category.name,
                "status": ca.status.name,
                "primary": bool(ca.primary_for_goal),
                "counting": ca.counting_type.name,
                "type": ca.type_.name,
            })
    return actions

@st.cache_data(ttl=600)
def fetch_conv_action_perf(customer_id: str, start_str: str, end_str: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = f"""
        SELECT
            segments.conversion_action_name,
            metrics.all_conversions,
            metrics.conversions
        FROM customer
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            rows.append({
                "Conversion Action": row.segments.conversion_action_name,
                "Primary Conv": round(float(row.metrics.conversions), 2),
                "All Conv
