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

# ---------------- FUTURISTIC ANIMATED CSS ----------------
st.markdown(
    """
    <style>
    @keyframes pulseDot {
        0% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); }
        70% { box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }
        100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
    }
    @keyframes fadeSlideIn {
        from { opacity: 0; transform: translateY(8px); }
        to { opacity: 1; transform: translateY(0); }
    }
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
        animation: fadeSlideIn 0.5s ease-out;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.25);
    }
    .hero-title {
        color: #F8FAFC;
        font-size: 1.55rem;
        font-weight: 800;
        letter-spacing: -0.02em;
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
        letter-spacing: 0.04em;
    }
    .live-dot {
        width: 8px;
        height: 8px;
        background: #10B981;
        border-radius: 50%;
        animation: pulseDot 1.8s infinite;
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
        transition: all 0.25s cubic-bezier(0.22, 1, 0.36, 1);
        animation: fadeSlideIn 0.45s ease-out;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-4px);
        border-color: #38BDF8;
        box-shadow: 0 12px 24px rgba(14, 165, 233, 0.16);
    }
    div[data-testid="stMetricLabel"] p {
        color: #64748B !important;
        font-weight: 600 !important;
        font-size: 0.85rem !important;
    }
    div[data-testid="stMetricValue"] {
        color: #0F172A !important;
        font-weight: 800 !important;
        font-size: 1.55rem !important;
    }
    .health-card {
        border-radius: 14px;
        padding: 16px 20px;
        margin-bottom: 12px;
        border: 1px solid #E2E8F0;
        background: #FFFFFF;
        color: #0F172A;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .health-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 18px rgba(15, 23, 42, 0.08);
    }
    .health-critical { border-left: 5px solid #EF4444; }
    .health-warning { border-left: 5px solid #F59E0B; }
    .health-ok { border-left: 5px solid #10B981; }
    .hc-title { font-weight: 700; font-size: 1rem; margin-bottom: 4px; color: #0F172A; }
    .hc-desc { font-size: 0.9rem; color: #475569; margin-bottom: 6px; }
    .hc-sol { font-size: 0.88rem; color: #0369A1; font-weight: 600; }
    button[data-baseweb="tab"] {
        font-weight: 600 !important;
        padding: 10px 18px !important;
        border-radius: 10px 10px 0 0 !important;
        transition: background-color 0.2s ease;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------- AUTH GATE ----------------
APP_PASSWORD = os.getenv("APP_PASSWORD", "recharge2026")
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
        "client_id": os.environ["GOOGLE_ADS_CLIENT_ID"],
        "client_secret": os.environ["GOOGLE_ADS_CLIENT_SECRET"],
        "refresh_token": os.environ["GOOGLE_ADS_REFRESH_TOKEN"],
        "login_customer_id": os.environ["GOOGLE_ADS_LOGIN_CUSTOMER_ID"],
        "use_proto_plus": True,
    }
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
    login_id = os.environ["GOOGLE_ADS_LOGIN_CUSTOMER_ID"]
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
    ga_service = client.get_service
