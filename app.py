import os
import json
import time
import re
from io import BytesIO
from PIL import Image, ImageOps
from datetime import date, timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import ai_campaign
import ai_ads
from google import genai
from google.genai import types
from google.ads.googleads.client import GoogleAdsClient

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="Recharge Ads Command Center V3",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------- CLEAN FUTURISTIC CSS ----------------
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
    .table-wrap {
        width: 100%;
        overflow-x: auto;
        border-radius: 12px;
        border: 1px solid #E2E8F0;
        background: #FFFFFF;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
    }
    .ads-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 14px;
        color: #0F172A;
    }
    .ads-table thead th {
        background: #0F172A;
        color: #F8FAFC;
        font-weight: 700;
        padding: 11px 9px;
        text-align: left;
        border-bottom: 2px solid #38BDF8;
        white-space: nowrap;
    }
    .ads-table tbody td {
        padding: 10px 9px;
        border-bottom: 1px solid #E2E8F0;
        vertical-align: top;
    }
    .ads-table tbody tr:hover {
        background: #F1F5F9;
    }
    .ads-table td.camp-name {
        min-width: 230px;
        max-width: 320px;
        white-space: normal;
        word-wrap: break-word;
        font-weight: 600;
        line-height: 1.35;
    }
    .ads-table td.num, .ads-table th.num {
        text-align: right;
    }
    .ads-table tr.total-row td {
        background: #E0F2FE;
        color: #0F172A;
        font-weight: 800;
        font-size: 14.5px;
        border-top: 2px solid #0284C7;
        border-bottom: none;
    }
    .status-pill {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 11.5px;
        font-weight: 700;
    }
    .st-enabled { background: #DCFCE7; color: #166534; }
    .st-paused { background: #FEF3C7; color: #92400E; }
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
APP_PASSWORD = get_secret("APP_PASSWORD")
if not APP_PASSWORD:
    st.error("APP_PASSWORD secret set karo.")
    st.stop()
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown(
        """
        <div class="hero-banner">
            <div>
                <div class="hero-title">⚡ Recharge Ads Command Center V3</div>
                <div class="hero-sub">AI-Powered Google Ads Intelligence, Planner & Creator Suite</div>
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

GEO_TARGETS = {
    "India": "2356",
    "United Kingdom": "2826",
    "United States": "2840",
    "New Zealand": "2554",
    "Netherlands": "2528",
    "Germany": "2276",
    "Belgium": "2056",
    "Australia": "2036",
    "Canada": "2124",
    "UAE": "2784",
}

LANGUAGE_CONSTANTS = {
    "English": "1000",
    "Hindi": "1023",
    "Bengali": "1056",
    "Dutch": "1010",
    "German": "1001",
    "French": "1002",
}

def get_currency_symbol(code: str) -> str:
    return CURRENCY_SYMBOLS.get((code or "INR").upper(), f"{code} ")

def get_ads_client():
    config = {
        **({"developer_token": t} if (t := get_secret("GOOGLE_ADS_DEVELOPER_TOKEN")) else {}),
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

def generate_ai_text_safe(prompt, system_instruction: str = "", tools=None, temperature: float = 0.2) -> str:
    api_key = get_secret("GEMINI_API_KEY")
    if not api_key:
        return "⚠️ GEMINI_API_KEY missing hai."
    client = genai.Client(api_key=api_key)
    models_to_try = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
    last_err = ""
    for mdl in models_to_try:
        try:
            cfg = types.GenerateContentConfig(temperature=temperature)
            if system_instruction:
                cfg.system_instruction = system_instruction
            if tools:
                cfg.tools = tools
            res = client.models.generate_content(model=mdl, contents=prompt, config=cfg)
            return res.text or "Response khaali aaya."
        except Exception as e:
            last_err = str(e)
            if "503" in last_err or "UNAVAILABLE" in last_err or "429" in last_err:
                time.sleep(1)
                continue
            break
    return f"⚠️ AI Error: {last_err}"

def money(v, sym):
    return f"{sym}{v:,.2f}" if pd.notna(v) else "—"

def render_campaign_html_table(df: pd.DataFrame, curr_sym: str) -> str:
    tot_spend = float(df["Spend"].fillna(0).sum())
    tot_budget = float(df[df["Status"] == "ENABLED"].drop_duplicates("Budget ID")["Daily Budget"].sum())
    tot_impr = int(df["Impressions"].fillna(0).sum())
    tot_clicks = int(df["Clicks"].fillna(0).sum())
    tot_conv = float(df["Conversions"].fillna(0).sum())
    tot_ctr = (tot_clicks / tot_impr * 100) if tot_impr > 0 else 0.0
    tot_cpc = (tot_spend / tot_clicks) if tot_clicks > 0 else 0.0
    tot_cvr = (tot_conv / tot_clicks * 100) if tot_clicks > 0 else 0.0
    tot_cpa = (tot_spend / tot_conv) if tot_conv > 0 else 0.0

    rows_html = []
    for _, r in df.iterrows():
        st_cls = "st-enabled" if r["Status"] == "ENABLED" else "st-paused"
        rows_html.append(
            "<tr>"
            f'<td class="camp-name">{r["Campaign"]}</td>'
            f'<td><span class="status-pill {st_cls}">{r["Status"]}</span></td>'
            f'<td>{r["Bid Strategy"]}</td>'
            f'<td class="num">{curr_sym}{float(r["Daily Budget"] or 0):,.2f}</td>'
            f'<td class="num">{curr_sym}{float(r["Spend"] or 0):,.2f}</td>'
            f'<td class="num">{int(r["Impressions"] or 0):,}</td>'
            f'<td class="num">{int(r["Clicks"] or 0):,}</td>'
            f'<td class="num">{float(r["CTR (%)"] or 0):.2f}%</td>'
            f'<td class="num">{curr_sym}{float(r["Avg CPC"] or 0):,.2f}</td>'
            f'<td class="num">{float(r["Conversions"] or 0):,.2f}</td>'
            f'<td class="num">{float(r["CVR (%)"] or 0):.2f}%</td>'
            f'<td class="num">{money(r["CPA"], curr_sym)}</td>'
            f'<td class="num">{float(r["Search IS (%)"] or 0):.1f}%</td>'
            f'<td class="num">{float(r["Lost IS Budget (%)"] or 0):.1f}%</td>'
            f'<td class="num">{float(r["Lost IS Rank (%)"] or 0):.1f}%</td>'
            "</tr>"
        )

    total_row = (
        '<tr class="total-row">'
        '<td class="camp-name">TOTAL / WEIGHTED AVG</td>'
        '<td>—</td><td>—</td>'
        f'<td class="num">{curr_sym}{tot_budget:,.2f}</td>'
        f'<td class="num">{curr_sym}{tot_spend:,.2f}</td>'
        f'<td class="num">{tot_impr:,}</td>'
        f'<td class="num">{tot_clicks:,}</td>'
        f'<td class="num">{tot_ctr:.2f}%</td>'
        f'<td class="num">{curr_sym}{tot_cpc:,.2f}</td>'
        f'<td class="num">{tot_conv:,.2f}</td>'
        f'<td class="num">{tot_cvr:.2f}%</td>'
        f'<td class="num">{curr_sym}{tot_cpa:,.2f}</td>'
        '<td class="num">—</td><td class="num">—</td><td class="num">—</td>'
        '</tr>'
    )

    return (
        '<div class="table-wrap"><table class="ads-table">'
        '<thead><tr>'
        '<th>Campaign</th><th>Status</th><th>Bid Strategy</th><th class="num">Daily Budget</th>'
        '<th class="num">Spend</th><th class="num">Impr.</th><th class="num">Clicks</th>'
        '<th class="num">CTR</th><th class="num">Avg CPC</th><th class="num">Conv.</th>'
        '<th class="num">CVR</th><th class="num">CPA</th>'
        '<th class="num">Search IS</th><th class="num">Lost IS (Budget)</th><th class="num">Lost IS (Rank)</th>'
        '</tr></thead>'
        f'<tbody>{"".join(rows_html)}{total_row}</tbody>'
        '</table></div>'
    )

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
            campaign.advertising_channel_type,
            campaign.bidding_strategy_type,
            campaign_budget.id,
            campaign_budget.amount_micros,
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
            daily_budget = round(row.campaign_budget.amount_micros / 1_000_000, 2) if row.campaign_budget.amount_micros else 0.0
            impr = int(m.impressions)
            clicks = int(m.clicks)
            conv = round(float(m.conversions), 2)
            conv_val = round(float(m.conversions_value), 2)
            ctr = round((clicks / impr * 100), 2) if impr > 0 else 0.0
            cpc = round((spend / clicks), 2) if clicks > 0 else 0.0
            cpa = round((spend / conv), 2) if conv > 0 else float("nan")
            cvr = round((conv / clicks * 100), 2) if clicks > 0 else 0.0
            roas = round((conv_val / spend), 2) if spend > 0 else 0.0
            sis = round(m.search_impression_share * 100, 1) if m.search_impression_share else 0.0
            lost_b = round(m.search_budget_lost_impression_share * 100, 1) if m.search_budget_lost_impression_share else 0.0
            lost_r = round(m.search_rank_lost_impression_share * 100, 1) if m.search_rank_lost_impression_share else 0.0
            rows.append({
                "Campaign ID": str(row.campaign.id),
                "Budget ID": row.campaign_budget.id,
                "Campaign": row.campaign.name,
                "Channel": row.campaign.advertising_channel_type.name,
                "Status": row.campaign.status.name,
                "Bid Strategy": row.campaign.bidding_strategy_type.name.replace("_", " ").title(),
                "Daily Budget": daily_budget,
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
        FROM campaign
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND campaign.status != 'REMOVED'
          AND metrics.impressions > 0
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
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.groupby("Date", as_index=False)[["Spend", "Clicks", "Conversions"]].sum()

@st.cache_data(ttl=600)
def fetch_age_breakdown(customer_id: str, start_str: str, end_str: str, campaign_id: str = ""):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    camp_filter = f"AND campaign.id = {campaign_id}" if campaign_id else ""
    query = f"""
        SELECT
            ad_group_criterion.age_range.type,
            metrics.cost_micros,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions
        FROM age_range_view
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          {camp_filter}
    """
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            rows.append({
                "Age Range": row.ad_group_criterion.age_range.type_.name.replace("AGE_RANGE_", "").replace("_", "-"),
                "Spend": round(row.metrics.cost_micros / 1_000_000, 2),
                "Impressions": int(row.metrics.impressions),
                "Clicks": int(row.metrics.clicks),
                "Conversions": round(float(row.metrics.conversions), 2),
            })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.groupby("Age Range", as_index=False)[["Spend", "Impressions", "Clicks", "Conversions"]].sum()

@st.cache_data(ttl=600)
def fetch_gender_breakdown(customer_id: str, start_str: str, end_str: str, campaign_id: str = ""):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    camp_filter = f"AND campaign.id = {campaign_id}" if campaign_id else ""
    query = f"""
        SELECT
            ad_group_criterion.gender.type,
            metrics.cost_micros,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions
        FROM gender_view
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          {camp_filter}
    """
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            rows.append({
                "Gender": row.ad_group_criterion.gender.type_.name,
                "Spend": round(row.metrics.cost_micros / 1_000_000, 2),
                "Impressions": int(row.metrics.impressions),
                "Clicks": int(row.metrics.clicks),
                "Conversions": round(float(row.metrics.conversions), 2),
            })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.groupby("Gender", as_index=False)[["Spend", "Impressions", "Clicks", "Conversions"]].sum()

@st.cache_data(ttl=600)
def fetch_day_hour_heatmap(customer_id: str, start_str: str, end_str: str, campaign_id: str = ""):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    camp_filter = f"AND campaign.id = {campaign_id}" if campaign_id else ""
    resource = "campaign" if campaign_id else "customer"
    query = f"""
        SELECT
            segments.day_of_week,
            segments.hour,
            metrics.cost_micros,
            metrics.clicks,
            metrics.conversions
        FROM {resource}
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          {camp_filter}
    """
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            rows.append({
                "Day": row.segments.day_of_week.name,
                "Hour": int(row.segments.hour),
                "Spend": round(row.metrics.cost_micros / 1_000_000, 2),
                "Clicks": int(row.metrics.clicks),
                "Conversions": round(float(row.metrics.conversions), 2),
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_device_breakdown(customer_id: str, start_str: str, end_str: str, campaign_id: str = ""):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    camp_filter = f"AND campaign.id = {campaign_id}" if campaign_id else ""
    resource = "campaign" if campaign_id else "customer"
    query = f"""
        SELECT
            segments.device,
            metrics.cost_micros,
            metrics.clicks,
            metrics.conversions
        FROM {resource}
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          {camp_filter}
    """
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            spend = round(row.metrics.cost_micros / 1_000_000, 2)
            conv = round(float(row.metrics.conversions), 2)
            rows.append({
                "Device": row.segments.device.name,
                "Spend": spend,
                "Clicks": int(row.metrics.clicks),
                "Conversions": conv,
                "CPA": round(spend / conv, 2) if conv > 0 else 0.0,
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_geo_breakdown(customer_id: str, start_str: str, end_str: str, campaign_id: str = ""):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    camp_filter = f"AND campaign.id = {campaign_id}" if campaign_id else ""
    query = f"""
        SELECT
            user_location_view.country_criterion_id,
            metrics.cost_micros,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions
        FROM user_location_view
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND metrics.impressions > 0
          {camp_filter}
        ORDER BY metrics.cost_micros DESC
        LIMIT 25
    """
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            spend = round(row.metrics.cost_micros / 1_000_000, 2)
            conv = round(float(row.metrics.conversions), 2)
            rows.append({
                "Country Criterion ID": str(row.user_location_view.country_criterion_id),
                "Spend": spend,
                "Impressions": int(row.metrics.impressions),
                "Clicks": int(row.metrics.clicks),
                "Conversions": conv,
                "CPA": round(spend / conv, 2) if conv > 0 else 0.0,
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_placements(customer_id: str, start_str: str, end_str: str, campaign_id: str = ""):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    camp_filter = f"AND campaign.id = {campaign_id}" if campaign_id else ""
    query = f"""
        SELECT
            group_placement_view.display_name,
            group_placement_view.placement,
            group_placement_view.placement_type,
            group_placement_view.target_url,
            metrics.cost_micros,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions
        FROM group_placement_view
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND metrics.impressions > 0
          {camp_filter}
        ORDER BY metrics.cost_micros DESC
        LIMIT 50
    """
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            gp = row.group_placement_view
            rows.append({
                "Placement": gp.display_name or gp.target_url or gp.placement,
                "Exact Placement ID": gp.placement or gp.target_url,
                "Type": gp.placement_type.name,
                "URL": gp.target_url,
                "Spend": round(row.metrics.cost_micros / 1_000_000, 2) if row.metrics.cost_micros else 0.0,
                "Impressions": int(row.metrics.impressions or 0),
                "Clicks": int(row.metrics.clicks or 0),
                "Conversions": round(float(row.metrics.conversions or 0), 2),
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_content_topics(customer_id: str, start_str: str, end_str: str, campaign_id: str = ""):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    camp_filter = f"AND campaign.id = {campaign_id}" if campaign_id else ""
    query = f"""
        SELECT
            ad_group_criterion.topic.path,
            metrics.cost_micros,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions
        FROM topic_view
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND metrics.impressions > 0
          {camp_filter}
        ORDER BY metrics.cost_micros DESC
        LIMIT 40
    """
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            topic_path = " > ".join(row.ad_group_criterion.topic.path) if row.ad_group_criterion.topic.path else "Unknown"
            rows.append({
                "Content Topic": topic_path,
                "Spend": round(row.metrics.cost_micros / 1_000_000, 2) if row.metrics.cost_micros else 0.0,
                "Impressions": int(row.metrics.impressions or 0),
                "Clicks": int(row.metrics.clicks or 0),
                "Conversions": round(float(row.metrics.conversions or 0), 2),
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_video_engagement(customer_id: str, start_str: str, end_str: str, campaign_id: str = ""):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return {}
    camp_filter = f"AND campaign.id = {campaign_id}" if campaign_id else ""
    resource = "campaign" if campaign_id else "customer"
    query = f"""
        SELECT
            metrics.impressions,
            metrics.video_quartile_p25_rate,
            metrics.video_quartile_p50_rate,
            metrics.video_quartile_p75_rate,
            metrics.video_quartile_p100_rate
        FROM {resource}
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND metrics.impressions > 0
          {camp_filter}
    """
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    tot_impr = 0
    w25 = w50 = w75 = w100 = 0.0
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            m = row.metrics
            impr = int(m.impressions)
            if m.video_quartile_p25_rate or m.video_quartile_p100_rate:
                tot_impr += impr
                w25 += (m.video_quartile_p25_rate * 100) * impr
                w50 += (m.video_quartile_p50_rate * 100) * impr
                w75 += (m.video_quartile_p75_rate * 100) * impr
                w100 += (m.video_quartile_p100_rate * 100) * impr
    if tot_impr == 0:
        return {}
    return {
        "p25": w25 / tot_impr,
        "p50": w50 / tot_impr,
        "p75": w75 / tot_impr,
        "p100": w100 / tot_impr,
    }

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
            conversion_action.type,
            conversion_action.click_through_lookback_window_days,
            conversion_action.attribution_model_settings.attribution_model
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
                "lookback_days": int(ca.click_through_lookback_window_days or 0),
                "attribution": ca.attribution_model_settings.attribution_model.name if ca.attribution_model_settings else "UNKNOWN",
            })
    return actions

@st.cache_data(ttl=600)
def fetch_conv_action_perf(customer_id: str, start_str: str, end_str: str, by_campaign: bool = False):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    if by_campaign:
        query = f"""
            SELECT
                campaign.name,
                segments.conversion_action_name,
                metrics.conversions,
                metrics.all_conversions
            FROM campaign
            WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
              AND metrics.all_conversions > 0
            ORDER BY metrics.all_conversions DESC
            LIMIT 100
        """
    else:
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
            d = {
                "Conversion Action": row.segments.conversion_action_name,
                "Primary Conv": round(float(row.metrics.conversions), 2),
                "All Conv": round(float(row.metrics.all_conversions), 2),
            }
            if by_campaign:
                d["Campaign"] = row.campaign.name
            rows.append(d)
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_quality_scores(customer_id: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = """
        SELECT
            campaign.name,
            ad_group.name,
            ad_group_criterion.keyword.text,
            ad_group_criterion.quality_info.quality_score,
            ad_group_criterion.quality_info.post_click_quality_score,
            ad_group_criterion.quality_info.creative_quality_score,
            ad_group_criterion.quality_info.search_predicted_ctr,
            metrics.cost_micros
        FROM keyword_view
        WHERE ad_group_criterion.status = 'ENABLED'
          AND campaign.status = 'ENABLED'
          AND ad_group_criterion.quality_info.quality_score > 0
          AND segments.date DURING LAST_30_DAYS
        ORDER BY metrics.cost_micros DESC
        LIMIT 150
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            qi = row.ad_group_criterion.quality_info
            rows.append({
                "Campaign": row.campaign.name,
                "Ad Group": row.ad_group.name,
                "Keyword": row.ad_group_criterion.keyword.text,
                "QS (1-10)": int(qi.quality_score),
                "Landing Page Exp": qi.post_click_quality_score.name,
                "Ad Relevance": qi.creative_quality_score.name,
                "Expected CTR": qi.search_predicted_ctr.name,
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_existing_keywords_by_ag(customer_id: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return set()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = """
        SELECT ad_group.id, ad_group_criterion.keyword.text
        FROM keyword_view
        WHERE ad_group_criterion.status != 'REMOVED'
          AND campaign.status != 'REMOVED'
    """
    kws = set()
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            kws.add((str(row.ad_group.id), row.ad_group_criterion.keyword.text.strip().lower()))
    return kws

@st.cache_data(ttl=600)
def fetch_rsa_ad_strength(customer_id: str, start_str: str, end_str: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = f"""
        SELECT
            campaign.name,
            ad_group.name,
            ad_group_ad.ad_strength,
            ad_group_ad.ad.responsive_search_ad.headlines,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions
        FROM ad_group_ad
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND ad_group_ad.status = 'ENABLED'
          AND ad_group_ad.ad.type = 'RESPONSIVE_SEARCH_AD'
          AND metrics.impressions > 0
        LIMIT 50
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            hls = [h.text for h in row.ad_group_ad.ad.responsive_search_ad.headlines][:3]
            impr = int(row.metrics.impressions)
            clicks = int(row.metrics.clicks)
            rows.append({
                "Campaign": row.campaign.name,
                "Ad Group": row.ad_group.name,
                "Ad Strength": row.ad_group_ad.ad_strength.name,
                "Sample Headlines": " | ".join(hls),
                "Impressions": impr,
                "Clicks": clicks,
                "CTR (%)": round(clicks / impr * 100, 2) if impr > 0 else 0.0,
                "Conversions": round(float(row.metrics.conversions), 2),
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_wasted_search_terms(customer_id: str, start_str: str, end_str: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    ga_service = get_ads_client().get_service("GoogleAdsService")
    query = f"""
        SELECT campaign.id, campaign.name, search_term_view.search_term,
               metrics.cost_micros, metrics.clicks, metrics.impressions, metrics.conversions
        FROM search_term_view
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            rows.append({
                "Campaign ID": str(row.campaign.id),
                "Campaign": row.campaign.name,
                "Search Term": row.search_term_view.search_term,
                "Spend": row.metrics.cost_micros / 1_000_000,
                "Clicks": int(row.metrics.clicks),
                "Impressions": int(row.metrics.impressions),
                "Conversions": float(row.metrics.conversions),
            })
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).groupby(["Campaign ID", "Campaign", "Search Term"], as_index=False).sum()
    df = df[(df["Conversions"] == 0) & (df["Spend"] > 0)]
    return df.sort_values("Spend", ascending=False).head(100).round(2)

@st.cache_data(ttl=600)
def fetch_winning_search_terms(customer_id: str, start_str: str, end_str: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    existing_by_ag = fetch_existing_keywords_by_ag(clean_id)
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = f"""
        SELECT
            campaign.name,
            ad_group.id,
            ad_group.name,
            search_term_view.search_term,
            metrics.cost_micros,
            metrics.clicks,
            metrics.conversions
        FROM search_term_view
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND metrics.conversions > 0
        ORDER BY metrics.conversions DESC
        LIMIT 60
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            spend = round(row.metrics.cost_micros / 1_000_000, 2)
            conv = round(float(row.metrics.conversions), 2)
            term = row.search_term_view.search_term
            ag_id = str(row.ad_group.id)
            is_dup = (ag_id, term.strip().lower()) in existing_by_ag
            rows.append({
                "Ad Group ID": ag_id,
                "Campaign": row.campaign.name,
                "Ad Group": row.ad_group.name,
                "Search Term": term,
                "Already in AdGroup?": "Yes (Skip)" if is_dup else "No (Add New)",
                "Suggested Keyword": f"[{term}]",
                "Spend": spend,
                "Clicks": int(row.metrics.clicks),
                "Conversions": conv,
                "CPA": round(spend / conv, 2) if conv > 0 else 0.0,
            })
    return pd.DataFrame(rows)

# ---------------- KEYWORD PLANNER ----------------
def run_keyword_planner(customer_id: str, seed_keywords: list, site_url: str, geo_id: str, lang_id: str):
    clean_id = customer_id.replace("-", "").strip()
    client = get_ads_client()
    kp_service = client.get_service("KeywordPlanIdeaService")
    request = client.get_type("GenerateKeywordIdeasRequest")
    request.customer_id = clean_id
    request.language = client.get_service("GoogleAdsService").language_constant_path(lang_id)
    for g in geo_id if isinstance(geo_id, list) else [geo_id]:
        request.geo_target_constants.append(f"geoTargetConstants/{g}")
    request.keyword_plan_network = client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH

    if seed_keywords and site_url:
        request.keyword_and_url_seed.url = site_url
        request.keyword_and_url_seed.keywords.extend(seed_keywords)
    elif seed_keywords:
        request.keyword_seed.keywords.extend(seed_keywords)
    elif site_url:
        request.url_seed.url = site_url
    else:
        return pd.DataFrame()

    rows = []
    for idea in kp_service.generate_keyword_ideas(request=request):
        m = idea.keyword_idea_metrics
        rows.append({
            "Keyword": idea.text,
            "Avg Monthly Searches": int(m.avg_monthly_searches) if m.avg_monthly_searches else 0,
            "Competition": m.competition.name if m.competition else "UNKNOWN",
            "Low Bid": round(m.low_top_of_page_bid_micros / 1_000_000, 2) if m.low_top_of_page_bid_micros else 0.0,
            "High Bid": round(m.high_top_of_page_bid_micros / 1_000_000, 2) if m.high_top_of_page_bid_micros else 0.0,
        })
    df = pd.DataFrame(rows)
    return df if df.empty else df.sort_values("Avg Monthly Searches", ascending=False).head(100)

def keyword_metrics(customer_id: str, keywords: list, geo_ids: list, lang_id: str):
    client = get_ads_client()
    request = client.get_type("GenerateKeywordHistoricalMetricsRequest")
    request.customer_id = customer_id.replace("-", "").strip()
    request.keywords.extend(keywords)
    request.language = f"languageConstants/{lang_id}"
    request.geo_target_constants.extend(f"geoTargetConstants/{g}" for g in geo_ids)
    request.keyword_plan_network = client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH
    rows = []
    response = client.get_service("KeywordPlanIdeaService").generate_keyword_historical_metrics(request=request)
    for item in response.results:
        m = item.keyword_metrics
        for text in [item.text, *item.close_variants]:
            rows.append({
                "Keyword": text,
                "Avg Monthly Searches": int(m.avg_monthly_searches or 0),
                "Low Bid": round((m.low_top_of_page_bid_micros or 0) / 1_000_000, 2),
                "High Bid": round((m.high_top_of_page_bid_micros or 0) / 1_000_000, 2),
            })
    return rows

# ---------------- AUTO-FIX & CREATION MUTATIONS ----------------
def apply_conversion_action_fix(customer_id: str, resource_name: str, fix_type: str):
    clean_id = customer_id.replace("-", "").strip()
    client = get_ads_client()
    service = client.get_service("ConversionActionService")
    operation = client.get_type("ConversionActionOperation")
    action = operation.update
    action.resource_name = resource_name
    if fix_type == "SET_ONE_PER_CLICK":
        action.counting_type = client.enums.ConversionActionCountingTypeEnum.ONE_PER_CLICK
        operation.update_mask.paths.append("counting_type")
    elif fix_type == "SET_SECONDARY":
        action.primary_for_goal = False
        operation.update_mask.paths.append("primary_for_goal")
    else:
        return False, "Unknown fix type."
    try:
        service.mutate_conversion_actions(customer_id=clean_id, operations=[operation])
        fetch_conversion_actions.clear()
        fetch_conv_action_perf.clear()
        return True, "Fix successfully Google Ads account mein apply ho gaya!"
    except Exception as e:
        return False, f"API Error: {str(e)}"

def exclude_placement_from_campaign(customer_id: str, campaign_id: str, exact_id: str, placement_url: str, placement_type: str):
    clean_id = customer_id.replace("-", "").strip()
    client = get_ads_client()
    service = client.get_service("CampaignCriterionService")
    operation = client.get_type("CampaignCriterionOperation")
    criterion = operation.create
    criterion.campaign = client.get_service("CampaignService").campaign_path(clean_id, campaign_id)
    criterion.negative = True

    if placement_type == "YOUTUBE_CHANNEL" and exact_id:
        ch_id = exact_id.rstrip("/").split("/")[-1]
        criterion.youtube_channel.channel_id = ch_id
    elif placement_type == "YOUTUBE_VIDEO" and exact_id:
        vid_id = exact_id.split("v=")[-1].split("&")[0] if "v=" in exact_id else exact_id.rstrip("/").split("/")[-1]
        criterion.youtube_video.video_id = vid_id
    elif placement_type == "MOBILE_APPLICATION" and exact_id:
        app = exact_id.replace("mobileapp::", "")
        if not app.startswith(("1-", "2-")):
            app = ("1-" if app.isdigit() else "2-") + app
        criterion.mobile_application.app_id = app
    else:
        criterion.placement.url = placement_url or exact_id

    try:
        service.mutate_campaign_criteria(customer_id=clean_id, operations=[operation])
        fetch_placements.clear()
        fetch_campaign_metrics.clear()
        return True, f"Excluded from campaign: {exact_id or placement_url}"
    except Exception as e:
        return False, f"API Error: {str(e)}"

def add_negative_keyword_to_campaign(customer_id: str, campaign_id: str, term: str, match_type: str = "EXACT"):
    clean_id = customer_id.replace("-", "").strip()
    client = get_ads_client()
    service = client.get_service("CampaignCriterionService")
    operation = client.get_type("CampaignCriterionOperation")
    criterion = operation.create
    criterion.campaign = client.get_service("CampaignService").campaign_path(clean_id, campaign_id)
    criterion.negative = True
    criterion.keyword.text = term
    criterion.keyword.match_type = getattr(client.enums.KeywordMatchTypeEnum, match_type)
    try:
        service.mutate_campaign_criteria(customer_id=clean_id, operations=[operation])
        fetch_wasted_search_terms.clear()
        return True, f"Negative keyword added ({match_type}): {term}"
    except Exception as e:
        return False, f"API Error: {str(e)}"

def add_positive_keyword_to_adgroup(customer_id: str, ad_group_id: str, term: str, match_type: str = "EXACT"):
    clean_id = customer_id.replace("-", "").strip()
    client = get_ads_client()
    service = client.get_service("AdGroupCriterionService")
    operation = client.get_type("AdGroupCriterionOperation")
    c = operation.create
    c.ad_group = client.get_service("AdGroupService").ad_group_path(clean_id, ad_group_id)
    c.status = client.enums.AdGroupCriterionStatusEnum.ENABLED
    c.keyword.text = term
    c.keyword.match_type = getattr(client.enums.KeywordMatchTypeEnum, match_type)
    try:
        service.mutate_ad_group_criteria(customer_id=clean_id, operations=[operation])
        fetch_existing_keywords_by_ag.clear()
        fetch_winning_search_terms.clear()
        return True, f"Added keyword ({match_type}): {term}"
    except Exception as e:
        return False, f"API Error: {str(e)}"

def create_paused_search_campaign(customer_id, camp_name, daily_budget_val, bidding_type, target_val,
                                  geo_id, lang_id, include_search_partners, start_dt, ad_group_name,
                                  keywords_list, default_match, final_url, headlines, descriptions):
    cid = customer_id.replace("-", "").strip()
    keywords = [k.strip() for k in keywords_list if k.strip()]
    if not keywords or not final_url.startswith("https://"):
        return False, "Kam se kam 1 keyword aur https:// wala Final URL do."
    try:
        client = get_ads_client()
        budget_rn = client.get_service("CampaignBudgetService").campaign_budget_path(cid, "-1")
        camp_rn = client.get_service("CampaignService").campaign_path(cid, "-2")
        ag_rn = client.get_service("AdGroupService").ad_group_path(cid, "-3")
        ops = []

        def new(field):
            op = client.get_type("MutateOperation")
            ops.append(op)
            return getattr(op, field).create

        b = new("campaign_budget_operation")
        b.resource_name = budget_rn
        b.name = f"Budget - {camp_name} - {int(time.time())}"
        b.amount_micros = round(daily_budget_val * 100) * 10_000
        b.explicitly_shared = False

        c = new("campaign_operation")
        c.resource_name = camp_rn
        c.name = camp_name
        c.campaign_budget = budget_rn
        c.status = client.enums.CampaignStatusEnum.PAUSED
        c.advertising_channel_type = client.enums.AdvertisingChannelTypeEnum.SEARCH
        c.contains_eu_political_advertising = (
            client.enums.EuPoliticalAdvertisingStatusEnum.DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING)
        if "start_date_time" in type(c).pb(c).DESCRIPTOR.fields_by_name:
            c.start_date_time = f"{start_dt:%Y-%m-%d} 00:00:00"
        else:
            c.start_date = f"{start_dt:%Y%m%d}"
        c.network_settings.target_google_search = True
        c.network_settings.target_search_network = include_search_partners
        c.network_settings.target_content_network = False
        c.geo_target_type_setting.positive_geo_target_type = client.enums.PositiveGeoTargetTypeEnum.PRESENCE

        micros = round(target_val * 100) * 10_000
        if bidding_type == "Maximize Clicks":
            c._pb.target_spend.SetInParent()
            if micros:
                c.target_spend.cpc_bid_ceiling_micros = micros
        elif bidding_type == "Maximize Conversions":
            c._pb.maximize_conversions.SetInParent()
            if micros:
                c.maximize_conversions.target_cpa_micros = micros
        elif bidding_type == "Maximize Conversion Value":
            c._pb.maximize_conversion_value.SetInParent()
            if target_val:
                c.maximize_conversion_value.target_roas = float(target_val)
        else:
            c._pb.manual_cpc.SetInParent()

        opts = st.session_state.get("cr_opts", {})
        add_targeting(new, client, camp_rn, geo_id, opts)
        lang = new("campaign_criterion_operation")
        lang.campaign = camp_rn
        lang.language.language_constant = f"languageConstants/{lang_id}"

        ag = new("ad_group_operation")
        ag.resource_name = ag_rn
        ag.name = ad_group_name
        ag.campaign = camp_rn
        ag.type_ = client.enums.AdGroupTypeEnum.SEARCH_STANDARD
        ag.status = client.enums.AdGroupStatusEnum.ENABLED
        if bidding_type == "Manual CPC" and micros:
            ag.cpc_bid_micros = micros

        for kw in keywords:
            k = new("ad_group_criterion_operation")
            k.ad_group = ag_rn
            k.status = client.enums.AdGroupCriterionStatusEnum.ENABLED
            match = default_match
            if kw.startswith("[") and kw.endswith("]"):
                match = "EXACT"
            elif kw.startswith('"') and kw.endswith('"'):
                match = "PHRASE"
            k.keyword.text = kw.strip('[]"')
            k.keyword.match_type = getattr(client.enums.KeywordMatchTypeEnum, match)

        ad = new("ad_group_ad_operation")
        ad.ad_group = ag_rn
        ad.status = client.enums.AdGroupAdStatusEnum.ENABLED
        ad.ad.final_urls.append(final_url)
        rsa = ad.ad.responsive_search_ad
        for target, texts in ((rsa.headlines, headlines[:15]), (rsa.descriptions, descriptions[:4])):
            for text in dict.fromkeys(texts):
                asset = client.get_type("AdTextAsset")
                asset.text = text.strip()
                target.append(asset)

        add_search_extras(client, new, cid, c, camp_rn, rsa, opts)
        res = client.get_service("GoogleAdsService").mutate(customer_id=cid, mutate_operations=ops)
        camp_real = res.mutate_operation_responses[1].campaign_result.resource_name
        note = set_goal(client, cid, camp_real, camp_name, opts)
        fetch_campaign_metrics.clear()
        return True, f"🎉 Campaign `{camp_name}` ho gaya (PAUSED, {len(keywords)} keywords)! Google Ads me jaake check karein. Campaign ID: {str(camp_real).split('/')[-1]}. {note}"
    except Exception as e:
        return False, f"Campaign Creation Error (kuch bhi create nahi hua): {e}"

# ---------------- AI DRAFT + DISPLAY / PMAX ----------------
def ai_campaign_draft(brief: str, url: str, ctype: str, lang: str):
    prompt = (
        f"Google Ads {ctype} draft in {lang}. Business brief: {brief}\nURL: {url}\n"
        "Use only facts from the brief. No invented offers, prices or claims. Return ONLY JSON with keys: "
        "business_name (<=25 chars), keywords (12 strings, use [exact] or \"phrase\"), "
        "headlines (12, <=30 chars), long_headline (<=90), descriptions (4, <=90, first one <=60)."
    )
    raw = generate_ai_text_safe(prompt, temperature=0.4)
    found = re.search(r"\{.*\}", raw, re.S)
    if not found:
        raise ValueError(raw)
    return json.loads(found.group(0))

def prep_image(upload, size, pad=False):
    img = Image.open(upload).convert("RGB")
    img = ImageOps.pad(img, size, color="white") if pad else ImageOps.fit(img, size)
    buf = BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()

def create_paused_asset_campaign(customer_id, ctype, name, budget, geo_id, lang_id, url,
                                 business, headlines, long_headline, descriptions, photo, logo):
    cid = customer_id.replace("-", "").strip()
    try:
        client = get_ads_client()
        pmax = ctype == "Performance Max"
        budget_rn = client.get_service("CampaignBudgetService").campaign_budget_path(cid, "-1")
        camp_rn = client.get_service("CampaignService").campaign_path(cid, "-2")
        ops = []

        def new(field):
            op = client.get_type("MutateOperation")
            ops.append(op)
            return getattr(op, field).create

        b = new("campaign_budget_operation")
        b.resource_name = budget_rn
        b.name = f"Budget - {name} - {int(time.time())}"
        b.amount_micros = round(budget * 100) * 10_000
        b.explicitly_shared = False

        c = new("campaign_operation")
        c.resource_name = camp_rn
        c.name = name
        c.campaign_budget = budget_rn
        c.status = client.enums.CampaignStatusEnum.PAUSED
        c.contains_eu_political_advertising = (
            client.enums.EuPoliticalAdvertisingStatusEnum.DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING)
        c.geo_target_type_setting.positive_geo_target_type = client.enums.PositiveGeoTargetTypeEnum.PRESENCE
        if pmax:
            c.advertising_channel_type = client.enums.AdvertisingChannelTypeEnum.PERFORMANCE_MAX
            c.brand_guidelines_enabled = False
            c._pb.maximize_conversions.SetInParent()
        else:
            c.advertising_channel_type = client.enums.AdvertisingChannelTypeEnum.DISPLAY
            c.network_settings.target_content_network = True
            c._pb.target_spend.SetInParent()

        opts = st.session_state.get("cr_opts", {})
        add_targeting(new, client, camp_rn, geo_id, opts)
        lang = new("campaign_criterion_operation")
        lang.campaign = camp_rn
        lang.language.language_constant = f"languageConstants/{lang_id}"

        assets = []  # (field type, resource name)

        def asset(field_type, text=None, data=None):
            rn = client.get_service("AssetService").asset_path(cid, str(-10 - len(assets)))
            a = new("asset_operation")
            a.resource_name = rn
            if data:
                a.name = f"{name} {field_type} {int(time.time())}"
                a.image_asset.data = data
            else:
                a.text_asset.text = text
            assets.append((field_type, rn))
            return rn

        landscape = prep_image(photo, (1200, 628))
        square = prep_image(photo, (1200, 1200))
        logo_data = prep_image(logo, (1200, 1200), pad=True)

        if pmax:
            for text in headlines[:15]:
                asset("HEADLINE", text)
            asset("LONG_HEADLINE", long_headline)
            for text in descriptions[:4]:
                asset("DESCRIPTION", text)
            asset("BUSINESS_NAME", business)
            asset("MARKETING_IMAGE", data=landscape)
            asset("SQUARE_MARKETING_IMAGE", data=square)
            asset("LOGO", data=logo_data)
            group_rn = client.get_service("AssetGroupService").asset_group_path(cid, "-3")
            g = new("asset_group_operation")
            g.resource_name = group_rn
            g.name = f"{name} - Assets"
            g.campaign = camp_rn
            g.final_urls.append(url)
            g.status = client.enums.AssetGroupStatusEnum.PAUSED
            for field_type, rn in assets:
                link = new("asset_group_asset_operation")
                link.asset_group = group_rn
                link.asset = rn
                link.field_type = getattr(client.enums.AssetFieldTypeEnum, field_type)
        else:
            images = [asset("MARKETING_IMAGE", data=landscape), asset("SQUARE_MARKETING_IMAGE", data=square),
                      asset("LOGO", data=logo_data)]
            group_rn = client.get_service("AdGroupService").ad_group_path(cid, "-3")
            g = new("ad_group_operation")
            g.resource_name = group_rn
            g.name = f"{name} - Ad Group"
            g.campaign = camp_rn
            g.type_ = client.enums.AdGroupTypeEnum.DISPLAY_STANDARD
            g.status = client.enums.AdGroupStatusEnum.ENABLED
            ad = new("ad_group_ad_operation")
            ad.ad_group = group_rn
            ad.status = client.enums.AdGroupAdStatusEnum.ENABLED
            ad.ad.final_urls.append(url)
            rda = ad.ad.responsive_display_ad

            def text_asset(value):
                item = client.get_type("AdTextAsset")
                item.text = value
                return item

            for text in headlines[:5]:
                rda.headlines.append(text_asset(text))
            for text in descriptions[:5]:
                rda.descriptions.append(text_asset(text))
            rda.long_headline.text = long_headline
            rda.business_name = business
            for target, rn in zip((rda.marketing_images, rda.square_marketing_images, rda.square_logo_images), images):
                item = client.get_type("AdImageAsset")
                item.asset = rn
                target.append(item)

        res = client.get_service("GoogleAdsService").mutate(customer_id=cid, mutate_operations=ops)
        camp_real = res.mutate_operation_responses[1].campaign_result.resource_name
        note = set_goal(client, cid, camp_real, name, opts)
        fetch_campaign_metrics.clear()
        return True, f"🎉 {ctype} campaign `{name}` ho gaya (PAUSED)! Google Ads me jaake check karein. Campaign ID: {str(camp_real).split('/')[-1]}. {note}"
    except Exception as e:
        return False, f"Campaign Creation Error (kuch bhi create nahi hua): {e}"

# ---------------- CREATOR SETTINGS ----------------
def search_locations(query: str):
    client = get_ads_client()
    req = client.get_type("SuggestGeoTargetConstantsRequest")
    req.locale = "en"
    req.location_names.names.append(query)
    res = client.get_service("GeoTargetConstantService").suggest_geo_target_constants(request=req)
    return {f"{x.geo_target_constant.canonical_name} [{x.geo_target_constant.target_type}]":
            x.geo_target_constant.resource_name for x in res.geo_target_constant_suggestions}

def add_targeting(new, client, camp_rn, geo_id, opts):
    include = opts.get("include", [])
    radius = opts.get("radius")
    if not include and not radius:
        include = [f"geoTargetConstants/{geo_id}"]
    for rn, negative in [(x, False) for x in include] + [(x, True) for x in opts.get("exclude", [])]:
        crit = new("campaign_criterion_operation")
        crit.campaign = camp_rn
        crit.negative = negative
        crit.location.geo_target_constant = rn
    if radius:
        lat, lng, km = radius
        crit = new("campaign_criterion_operation")
        crit.campaign = camp_rn
        crit.proximity.geo_point.latitude_in_micro_degrees = round(lat * 1_000_000)
        crit.proximity.geo_point.longitude_in_micro_degrees = round(lng * 1_000_000)
        crit.proximity.radius = km
        crit.proximity.radius_units = client.enums.ProximityRadiusUnitsEnum.KILOMETERS

def add_search_extras(client, new, cid, campaign, camp_rn, rsa, opts):
    if opts.get("interest"):
        campaign.geo_target_type_setting.positive_geo_target_type = (
            client.enums.PositiveGeoTargetTypeEnum.PRESENCE_OR_INTEREST)
    campaign.network_settings.target_content_network = opts.get("display_network", False)
    end = opts.get("end")
    if end:
        if "end_date_time" in type(campaign).pb(campaign).DESCRIPTOR.fields_by_name:
            campaign.end_date_time = f"{end:%Y-%m-%d} 23:59:59"
        else:
            campaign.end_date = f"{end:%Y%m%d}"
    campaign.tracking_url_template = opts.get("tracking", "")
    campaign.final_url_suffix = opts.get("suffix", "")
    rsa.path1 = opts.get("path1", "")
    rsa.path2 = opts.get("path2", "")

    def criterion():
        crit = new("campaign_criterion_operation")
        crit.campaign = camp_rn
        return crit

    for lang_id in opts.get("languages", []):
        criterion().language.language_constant = f"languageConstants/{lang_id}"
    for kw in opts.get("negatives", []):
        crit = criterion()
        crit.negative = True
        match = "EXACT" if kw.startswith("[") else "PHRASE" if kw.startswith('"') else "BROAD"
        crit.keyword.text = kw.strip('[]"')
        crit.keyword.match_type = getattr(client.enums.KeywordMatchTypeEnum, match)
    for day in opts.get("days", []):
        crit = criterion()
        crit.ad_schedule.day_of_week = getattr(client.enums.DayOfWeekEnum, day)
        crit.ad_schedule.start_hour, crit.ad_schedule.end_hour = opts["hours"]
        crit.ad_schedule.start_minute = client.enums.MinuteOfHourEnum.ZERO
        crit.ad_schedule.end_minute = client.enums.MinuteOfHourEnum.ZERO
    for device in opts.get("no_devices", []):
        crit = criterion()
        crit.device.type_ = getattr(client.enums.DeviceEnum, device)
        crit.bid_modifier = 0.0

    assets = [("SITELINK", x) for x in opts.get("sitelinks", [])] + [("CALLOUT", x) for x in opts.get("callouts", [])]
    for i, (kind, value) in enumerate(assets):
        rn = client.get_service("AssetService").asset_path(cid, str(-100 - i))
        asset = new("asset_operation")
        asset.resource_name = rn
        if kind == "SITELINK":
            text, _, link = value.partition("|")
            asset.sitelink_asset.link_text = text.strip()
            asset.final_urls.append(link.strip())
        else:
            asset.callout_asset.callout_text = value
        item = new("campaign_asset_operation")
        item.campaign = camp_rn
        item.asset = rn
        item.field_type = getattr(client.enums.AssetFieldTypeEnum, kind)

def set_goal(client, cid, camp_rn, name, opts):
    if not opts.get("goals"):
        return "Conversion goal: account default."
    try:
        op = client.get_type("CustomConversionGoalOperation")
        op.create.name = f"{name} goal {int(time.time())}"
        op.create.conversion_actions.extend(opts["goals"])
        op.create.status = client.enums.CustomConversionGoalStatusEnum.ENABLED
        goal = client.get_service("CustomConversionGoalService").mutate_custom_conversion_goals(
            customer_id=cid, operations=[op]).results[0].resource_name
        service = client.get_service("ConversionGoalCampaignConfigService")
        cfg = client.get_type("ConversionGoalCampaignConfigOperation")
        cfg.update.resource_name = service.conversion_goal_campaign_config_path(cid, camp_rn.split("/")[-1])
        cfg.update.custom_conversion_goal = goal
        cfg.update.goal_config_level = client.enums.GoalConfigLevelEnum.CAMPAIGN
        cfg.update_mask.paths.extend(["custom_conversion_goal", "goal_config_level"])
        service.mutate_conversion_goal_campaign_configs(customer_id=cid, operations=[cfg])
        return "Selected conversion goal set ho gaya."
    except Exception as e:
        return f"⚠️ Campaign ban gaya, par conversion goal set NAHI hua. UI me set karo. ({e})"

# ---------------- MANAGE & HISTORY ----------------
def gaql_rows(cid: str, query: str):
    service = get_ads_client().get_service("GoogleAdsService")
    return [row for batch in service.search_stream(customer_id=cid, query=query) for row in batch.results]

def list_campaigns(cid: str):
    rows = gaql_rows(cid, """
        SELECT campaign.id, campaign.name, campaign.status, campaign_budget.id,
               campaign_budget.amount_micros, campaign_budget.explicitly_shared
        FROM campaign WHERE campaign.status != 'REMOVED' ORDER BY campaign.name
    """)
    return {f"{r.campaign.name} [{r.campaign.status.name}] ({r.campaign.id})": r for r in rows}

def update_campaign(cid: str, campaign_id: int, status: str):
    client = get_ads_client()
    service = client.get_service("CampaignService")
    op = client.get_type("CampaignOperation")
    op.update.resource_name = service.campaign_path(cid, campaign_id)
    op.update.status = getattr(client.enums.CampaignStatusEnum, status)
    op.update_mask.paths.append("status")
    service.mutate_campaigns(customer_id=cid, operations=[op])

def update_budget(cid: str, budget_id: int, amount: float):
    client = get_ads_client()
    service = client.get_service("CampaignBudgetService")
    op = client.get_type("CampaignBudgetOperation")
    op.update.resource_name = service.campaign_budget_path(cid, budget_id)
    op.update.amount_micros = round(amount * 100) * 10_000
    op.update_mask.paths.append("amount_micros")
    service.mutate_campaign_budgets(customer_id=cid, operations=[op])

def change_history(cid: str):
    since, until = date.today() - timedelta(days=14), date.today() + timedelta(days=1)
    rows = gaql_rows(cid, f"""
        SELECT change_event.change_date_time, change_event.user_email, change_event.change_resource_type,
               change_event.resource_change_operation, change_event.changed_fields, campaign.name
        FROM change_event
        WHERE change_event.change_date_time BETWEEN '{since}' AND '{until}'
        ORDER BY change_event.change_date_time DESC LIMIT 200
    """)
    return pd.DataFrame([{
        "Time": r.change_event.change_date_time, "User": r.change_event.user_email,
        "Campaign": r.campaign.name, "Item": r.change_event.change_resource_type.name,
        "Action": r.change_event.resource_change_operation.name,
        "Fields": ", ".join(r.change_event.changed_fields.paths),
    } for r in rows])

# ---------------- AI TOOLS ----------------
def list_mcc_accounts() -> str:
    """Returns all active client accounts linked under the Recharge Trendd setter MCC."""
    return json.dumps(fetch_mcc_accounts())

def run_gaql_query(customer_id: str, query: str) -> str:
    """Executes a GAQL query on a specific Google Ads customer_id (digits only) and returns results."""
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return f"GAQL Error: Invalid customer_id '{customer_id}'. Use digits only."
    if clean_id != st.session_state.get("active_cid"):
        return "GAQL Error: sirf selected account allowed hai."
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    try:
        rows_text = []
        csv_rows = []
        for batch in ga_service.search_stream(customer_id=clean_id, query=query):
            for row in batch.results:
                rows_text.append(str(row))
                try:
                    csv_rows.append(flatten_dict(type(row).to_dict(row)))
                except Exception:
                    csv_rows.append({"raw_data": str(row)})
        if csv_rows:
            st.session_state["last_csv_data"] = pd.DataFrame(csv_rows).to_csv(index=False)
        return "\n".join(rows_text[:200]) if rows_text else "No data found for this query."
    except Exception as e:
        return f"GAQL Error: {str(e)}"

# ---------------- SIDEBAR ----------------
with st.sidebar:
    st.markdown("### ⚡ Command Controls")
    selected_account = {"name": "All", "customer_id": "", "currency_code": "INR"}
    try:
        mcc_accounts = fetch_mcc_accounts()
        if mcc_accounts:
            account_options = {f"{acc['name']} ({acc['customer_id']})": acc for acc in mcc_accounts}
            selected_label = st.selectbox("Client Account:", list(account_options.keys()))
            selected_account = account_options[selected_label]
        else:
            st.warning("Koi active client account nahi mila.")
    except Exception as e:
        st.error(f"Accounts load error: {e}")

    curr_code = selected_account.get("currency_code", "INR")
    curr_sym = get_currency_symbol(curr_code)

    date_option = st.selectbox(
        "Date Range:",
        ["Last 7 Days", "Last 14 Days", "Last 30 Days", "This Month", "Custom"],
        index=2,
    )
    today = date.today() - timedelta(days=1)
    if date_option == "Last 7 Days":
        start_date, end_date = today - timedelta(days=6), today
    elif date_option == "Last 14 Days":
        start_date, end_date = today - timedelta(days=13), today
    elif date_option == "Last 30 Days":
        start_date, end_date = today - timedelta(days=29), today
    elif date_option == "This Month":
        start_date, end_date = today.replace(day=1), today
    else:
        c_s, c_e = st.columns(2)
        with c_s:
            start_date = st.date_input("Start", today - timedelta(days=30))
        with c_e:
            end_date = st.date_input("End", today)

    period_days = max((end_date - start_date).days + 1, 1)
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=period_days - 1)

    st.caption(f"Currency: **{curr_code}** ({curr_sym.strip()})")
    st.session_state["active_cid"] = selected_account["customer_id"]
    write_ok = st.toggle("✏️ Live account changes allow karein", key=f"w_{selected_account['customer_id']}")
    st.caption(f"Comparing vs: `{prev_start}` to `{prev_end}`")
    st.divider()

    if st.button("🔄 Refresh All Live Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    if st.button("🗑️ Clear AI Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pop("last_csv_data", None)
        st.rerun()

# ---------------- PROMINENT HERO & DATE BANNER ----------------
st.markdown(
    f"""
    <div class="hero-banner">
        <div>
            <div class="hero-title">⚡ Recharge Ads Command Center V3</div>
            <div class="hero-sub"><b>{selected_account['name']}</b> &nbsp;•&nbsp; ID: {selected_account['customer_id']} &nbsp;•&nbsp; Currency: {curr_code}</div>
        </div>
        <div style="display:flex; gap:10px; align-items:center; flex-wrap:wrap;">
            <div class="date-badge">📅 {start_date} → {end_date} ({period_days} Days)</div>
            <div class="live-pill"><span class="live-dot"></span> LIVE API</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

campaigns_df = pd.DataFrame()
if selected_account["customer_id"]:
    try:
        campaigns_df = fetch_campaign_metrics(selected_account["customer_id"], str(start_date), str(end_date))
    except Exception as e:
        st.error(f"Campaign data error: {e}")

# ---------------- 8 MODULAR TABS ----------------
t_overview, t_aud, t_health, t_quality, t_waste, t_kp, t_creator, t_chat, t_manage = st.tabs([
    "📊 Overview",
    "👥 Audience, Geo & Placements",
    "🩺 Tracking Health",
    "🎯 Conv. Mix, Quality & RSA",
    "🔍 Keywords & Waste",
    "💡 Keyword Planner",
    "🚀 Campaign Creator",
    "🤖 AI Analyst",
    "🛠️ Manage & Pacing",
])

# ==================== TAB 1: OVERVIEW ====================
with t_overview:
    if not selected_account["customer_id"]:
        st.info("Sidebar se ek client account select karo.")
    else:
        try:
            with st.spinner("Overview & comparison metrics load ho rahe hain..."):
                df = campaigns_df
                prev_df = fetch_campaign_metrics(selected_account["customer_id"], str(prev_start), str(prev_end))
                trend_df = fetch_daily_trend(selected_account["customer_id"], str(start_date), str(end_date))

            if df.empty:
                st.warning(f"{start_date} se {end_date} ke beech koi campaign data nahi mila.")
            else:
                t_spend = df["Spend"].sum()
                t_impr = int(df["Impressions"].sum())
                t_clicks = int(df["Clicks"].sum())
                t_conv = df["Conversions"].sum()
                t_ctr = (t_clicks / t_impr * 100) if t_impr > 0 else 0.0
                t_cpa = (t_spend / t_conv) if t_conv > 0 else 0.0

                p_spend = prev_df["Spend"].sum() if not prev_df.empty else 0.0
                p_clicks = int(prev_df["Clicks"].sum()) if not prev_df.empty else 0.0
                p_impr = int(prev_df["Impressions"].sum()) if not prev_df.empty else 0.0
                p_conv = prev_df["Conversions"].sum() if not prev_df.empty else 0.0
                p_ctr = (p_clicks / p_impr * 100) if p_impr > 0 else 0.0
                p_cpa = (p_spend / p_conv) if p_conv > 0 else 0.0

                k1, k2, k3, k4, k5 = st.columns(5)
                k1.metric("Total Spend", f"{curr_sym}{t_spend:,.2f}", pct_delta(t_spend, p_spend))
                k2.metric("Clicks", f"{t_clicks:,}", pct_delta(t_clicks, p_clicks))
                k3.metric("Avg CTR", f"{t_ctr:.2f}%", pct_delta(t_ctr, p_ctr))
                k4.metric("Conversions", f"{t_conv:,.2f}", pct_delta(t_conv, p_conv))
                k5.metric("Avg CPA", f"{curr_sym}{t_cpa:,.2f}" if t_conv > 0 else "N/A", pct_delta(t_cpa, p_cpa) if t_conv > 0 else None, delta_color="inverse")
                value = (df["ROAS"] * df["Spend"]).sum()
                v1, v2 = st.columns(2)
                v1.metric("Conv. Value", f"{curr_sym}{value:,.2f}")
                v2.metric("ROAS", f"{value / t_spend:.2f}x" if t_spend > 0 else "N/A")

                st.divider()
                c1, c2 = st.columns(2)
                with c1:
                    if not trend_df.empty:
                        fig_trend = go.Figure()
                        fig_trend.add_trace(go.Bar(x=trend_df["Date"], y=trend_df["Spend"], name=f"Spend ({curr_code})", marker_color="#38BDF8"))
                        fig_trend.add_trace(go.Scatter(x=trend_df["Date"], y=trend_df["Conversions"], name="Conversions", yaxis="y2", line=dict(color="#10B981", width=3)))
                        fig_trend.update_layout(
                            title="Daily Trend: Spend vs Conversions",
                            yaxis=dict(title=f"Spend ({curr_code})"),
                            yaxis2=dict(title="Conversions", overlaying="y", side="right"),
                            height=390,
                            margin=dict(l=10, r=10, t=40, b=10),
                            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                        )
                        st.plotly_chart(fig_trend, use_container_width=True)
                with c2:
                    scatter_df = df[(df["Spend"] > 0) & (df["Conversions"] > 0)].copy()
                    scatter_df["Bubble"] = scatter_df["Spend"].clip(lower=1)
                    fig_eff = px.scatter(
                        scatter_df,
                        x="CTR (%)",
                        y="CPA",
                        size="Bubble",
                        color="Conversions",
                        hover_name="Campaign",
                        hover_data=["Bid Strategy", "Daily Budget", "Spend", "Clicks", "CVR (%)"],
                        title="Efficiency Matrix: CTR vs CPA (Lower = Better)",
                        color_continuous_scale="Tealgrn",
                    )
                    fig_eff.update_layout(height=390, margin=dict(l=10, r=10, t=40, b=10))
                    st.plotly_chart(fig_eff, use_container_width=True)

                st.markdown(f"### 📋 Campaigns Breakdown ({start_date} to {end_date})")
                search_q = st.text_input("Campaign search karein:", placeholder="e.g., Pan 5050, Fat Freezing, Melasma...")
                display_df = df[df["Campaign"].str.contains(search_q, case=False, na=False)] if search_q else df

                if display_df.empty:
                    st.info("Search se match karne wala koi campaign nahi mila.")
                else:
                    st.markdown(render_campaign_html_table(display_df, curr_sym), unsafe_allow_html=True)
                    st.write("")
                    st.download_button(
                        label="📥 Download Campaign Table (CSV)",
                        data=display_df.to_csv(index=False),
                        file_name=f"{selected_account['name'].replace(' ', '_')}_campaigns_{start_date}_to_{end_date}.csv",
                        mime="text/csv",
                    )
        except Exception as e:
            st.error(f"Overview Error: {e}")

# ==================== TAB 2: DYNAMIC AUDIENCE, GEO & PLACEMENTS ====================
with t_aud:
    st.markdown("### 👥 Audience, Geo, Best Time & Video/Display Placements")
    if not selected_account["customer_id"]:
        st.info("Sidebar se ek client account select karo.")
    else:
        try:
            camp_options = {"All Campaigns": ("", "ALL")}
            if not campaigns_df.empty:
                for _, crow in campaigns_df.iterrows():
                    label = f"{crow['Campaign']} [{crow['Channel']}]"
                    camp_options[label] = (str(crow["Campaign ID"]), str(crow["Channel"]))

            chosen_label = st.selectbox("🎯 Filter by Campaign (Dynamic Data):", list(camp_options.keys()))
            sel_camp_id, sel_channel = camp_options[chosen_label]

            d1, d2 = st.columns(2)
            with d1:
                try:
                    age_df = fetch_age_breakdown(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                    if not age_df.empty:
                        st.plotly_chart(px.bar(age_df, x="Age Range", y="Spend", color="Conversions", text_auto=True, title=f"Age Range Breakdown ({curr_code})"), use_container_width=True)
                    else:
                        st.info("Age breakdown data available nahi hai.")
                except Exception:
                    st.info("Age breakdown available nahi hai.")
            with d2:
                try:
                    gen_df = fetch_gender_breakdown(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                    if not gen_df.empty:
                        st.plotly_chart(px.pie(gen_df, names="Gender", values="Spend", hole=0.45, title=f"Gender Spend Share ({curr_code})"), use_container_width=True)
                    else:
                        st.info("Gender breakdown data available nahi hai.")
                except Exception:
                    st.info("Gender breakdown available nahi hai.")

            st.divider()
            t1, t2 = st.columns([2, 1])
            with t1:
                try:
                    dh_df = fetch_day_hour_heatmap(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                    if not dh_df.empty:
                        metric_choice = st.radio("Heatmap Metric:", ["Conversions", "Clicks", "Spend"], horizontal=True)
                        day_order = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
                        piv = dh_df.pivot_table(index="Day", columns="Hour", values=metric_choice, aggfunc="sum", fill_value=0)
                        piv = piv.reindex([d for d in day_order if d in piv.index])
                        st.plotly_chart(px.imshow(piv, aspect="auto", color_continuous_scale="Blues", title=f"Best Performing Time Heatmap ({metric_choice})"), use_container_width=True)
                    else:
                        st.info("Day/Hour data available nahi hai.")
                except Exception:
                    st.info("Day/Hour heatmap available nahi hai.")
            with t2:
                try:
                    dev_df = fetch_device_breakdown(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                    if not dev_df.empty:
                        st.markdown("#### 📱 Device Breakdown")
                        st.plotly_chart(px.bar(dev_df, x="Device", y="Spend", color="Conversions", text_auto=True), use_container_width=True)
                        st.dataframe(dev_df, use_container_width=True, hide_index=True)
                except Exception:
                    st.info("Device breakdown available nahi hai.")

            st.divider()
            st.markdown("#### 🌍 Top Locations (Country Criterion Breakdown)")
            try:
                geo_df = fetch_geo_breakdown(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                if not geo_df.empty:
                    names = {v: k for k, v in GEO_TARGETS.items()}
                    geo_df.insert(0, "Country", geo_df["Country Criterion ID"].map(names).fillna("Other"))
                if not geo_df.empty:
                    st.dataframe(geo_df, use_container_width=True, hide_index=True)
                else:
                    st.info("Location data available nahi hai.")
            except Exception:
                st.info("Location breakdown available nahi hai.")

            st.divider()
            st.markdown("### 📺 Video & Display Insights (Weighted Retention, Placements & Topics)")
            try:
                vid_data = fetch_video_engagement(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                if vid_data:
                    funnel_df = pd.DataFrame({
                        "Stage": ["25% Watched", "50% Watched", "75% Watched", "100% Watched"],
                        "Rate (%)": [vid_data["p25"], vid_data["p50"], vid_data["p75"], vid_data["p100"]],
                    })
                    st.plotly_chart(px.bar(funnel_df, x="Stage", y="Rate (%)", text_auto=".1f", title="Impressions-Weighted Video Retention (%)"), use_container_width=True)
            except Exception:
                st.caption("Video retention funnel is selection ke liye available nahi hai.")

            p1, p2 = st.columns(2)
            with p1:
                st.markdown("#### 🌐 Top Placements (Channels / Websites / Apps)")
                try:
                    pl_df = fetch_placements(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                except Exception:
                    pl_df = pd.DataFrame()

                if not pl_df.empty:
                    pl_df["CTR (%)"] = (pl_df["Clicks"] / pl_df["Impressions"].replace(0, pd.NA) * 100).round(2).fillna(0.0)
                    st.dataframe(pl_df[["Placement", "Type", "Spend", "Impressions", "Clicks", "CTR (%)", "Conversions"]], use_container_width=True, hide_index=True)

                    good_pl = pl_df[
                        (pl_df["Conversions"] > 0)
                        | ((pl_df["Impressions"] >= 100) & (pl_df["CTR (%)"] >= pl_df["CTR (%)"].median()) & (pl_df["Clicks"] > 0))
                    ].sort_values(["Conversions", "CTR (%)"], ascending=[False, False]).head(15)
                    bad_pl = pl_df[(pl_df["Conversions"] == 0) & (pl_df["Spend"] > 0)].sort_values("Spend", ascending=False).head(10)

                    dl_col1, dl_col2, dl_col3 = st.columns(3)
                    with dl_col1:
                        if not good_pl.empty:
                            st.download_button("📥 Target CSV", good_pl.to_csv(index=False), "target_placements.csv", "text/csv", use_container_width=True)
                    with dl_col2:
                        if not bad_pl.empty:
                            st.download_button("📥 Exclude CSV", bad_pl.to_csv(index=False), "exclude_placements.csv", "text/csv", use_container_width=True)
                    with dl_col3:
                        st.download_button("📥 All CSV", pl_df.to_csv(index=False), "all_placements.csv", "text/csv", use_container_width=True)

                    if not sel_camp_id:
                        st.caption("💡 1-click **Exclude** karne ke liye upar dropdown se ek specific campaign select karo.")
                    elif not bad_pl.empty:
                        st.warning(f"🚫 **{len(bad_pl)} High-Spend / 0-Conv Placements Exclude karne ke liye ready:**")
                        for i, prow in bad_pl.iterrows():
                            c_txt, c_act = st.columns([3, 1])
                            with c_txt:
                                st.markdown(f"**{prow['Placement']}** (`{prow['Type']}`) — Spend: {curr_sym}{prow['Spend']:,.2f} | CTR: {prow['CTR (%)']}% | 0 Conv")
                            with c_act:
                                if st.button("🚫 Exclude", key=f"excl_{sel_camp_id}_{i}", disabled=not write_ok, use_container_width=True):
                                    ok, msg = exclude_placement_from_campaign(
                                        selected_account["customer_id"],
                                        sel_camp_id,
                                        str(prow["Exact Placement ID"]),
                                        str(prow["URL"]),
                                        str(prow["Type"]),
                                    )
                                    if ok:
                                        st.success(msg)
                                        st.rerun()
                                    else:
                                        st.error(msg)

                    if st.button("✨ Scan Placements with Gemini AI", key=f"ai_pl_scan_{sel_camp_id}", use_container_width=True):
                        with st.spinner("Gemini placements ko scan kar raha hai..."):
                            scan_data = pl_df[["Placement", "Type", "URL", "Spend", "Impressions", "Clicks", "CTR (%)", "Conversions"]].head(40).to_string(index=False)
                            scan_prompt = (
                                f"Campaign: {chosen_label} | Currency: {curr_code}\nPlacements:\n{scan_data}\n\n"
                                "Hinglish mein audit table do: (1) Exclude Immediately (Kids/Rhymes/Gaming/Irrelevant Apps/0 Conv), (2) Add/Focus (High CTR/Converting)."
                            )
                            st.markdown(generate_ai_text_safe(scan_prompt, temperature=0.0))
                else:
                    st.info("Is selection ke liye placement data available nahi hai.")
            with p2:
                st.markdown("#### 🏷️ Content Topics")
                try:
                    tp_df = fetch_content_topics(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                    if not tp_df.empty:
                        st.dataframe(tp_df, use_container_width=True, hide_index=True)
                    else:
                        st.info("Is selection ke liye content topic data available nahi hai.")
                except Exception:
                    st.info("Content topic data available nahi hai.")
        except Exception as e:
            st.error(f"Audience & Placements Tab Error: {e}")

# ==================== TAB 3: TRACKING HEALTH & AUTO-FIX ====================
with t_health:
    st.markdown("### 🩺 Conversion Tracking Health Checker & Auto-Fix")
    if not selected_account["customer_id"]:
        st.info("Sidebar se client account select karo.")
    else:
        try:
            actions = fetch_conversion_actions(selected_account["customer_id"])
            perf_df = fetch_conv_action_perf(selected_account["customer_id"], str(start_date), str(end_date), by_campaign=False)
            perf_map = dict(zip(perf_df["Conversion Action"], perf_df["All Conv"])) if not perf_df.empty else {}

            issues = []
            lead_categories = {"SUBMIT_LEAD_FORM", "PHONE_CALL_LEAD", "CONTACT", "BOOK_APPOINTMENT", "REQUEST_QUOTE"}
            micro_categories = {"PAGE_VIEW", "OUTBOUND_CLICK", "ENGAGEMENT"}

            for act in actions:
                conv_count = perf_map.get(act["name"], 0.0)
                if act["primary"] and act["category"] in lead_categories and act["counting"] == "MANY_PER_CLICK":
                    issues.append({"severity": "critical", "title": f"Inflated Counting: {act['name']}", "desc": f"`{act['category']}` par `MANY_PER_CLICK` set hai.", "solution": "`ONE_PER_CLICK` par switch karo.", "fix_type": "SET_ONE_PER_CLICK", "resource_name": act["resource_name"], "id": act["id"]})
                if act["primary"] and act["category"] in micro_categories:
                    issues.append({"severity": "critical", "title": f"Micro-Action as Primary: {act['name']}", "desc": f"`{act['category']}` Primary set hai.", "solution": "`Secondary` par switch karo.", "fix_type": "SET_SECONDARY", "resource_name": act["resource_name"], "id": act["id"]})
                if act["primary"] and conv_count == 0:
                    issues.append({"severity": "warning", "title": f"0 Conversions (Active Primary): {act['name']}", "desc": f"{start_date} se {end_date} tak 0 conversions.", "solution": "Pehle GTM Preview / Tag Assistant se tag check karo.", "fix_type": None, "resource_name": act["resource_name"], "id": act["id"]})

            if not issues:
                st.markdown('<div class="health-card health-ok"><div class="hc-title">✅ Conversion Tracking Healthy Hai!</div><div class="hc-desc">Koi major issue nahi mila.</div></div>', unsafe_allow_html=True)
            else:
                st.warning(f"⚠️ **{len(issues)} Tracking Issues Detect Hue Hain.** Confirm karke hi `Apply Fix` dabana.")
                for idx, iss in enumerate(issues):
                    css_cls = "health-critical" if iss["severity"] == "critical" else "health-warning"
                    c_info, c_btn = st.columns([4, 1])
                    with c_info:
                        st.markdown(f'<div class="health-card {css_cls}"><div class="hc-title">{iss["title"]}</div><div class="hc-desc">{iss["desc"]}</div><div class="hc-sol">💡 Solution: {iss["solution"]}</div></div>', unsafe_allow_html=True)
                    with c_btn:
                        st.write("")
                        if st.button("✅ Apply Fix", key=f"fix_{idx}_{iss['id']}", disabled=not (write_ok and iss["fix_type"]), use_container_width=True):
                            ok, msg = apply_conversion_action_fix(selected_account["customer_id"], iss["resource_name"], iss["fix_type"])
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)

            st.divider()
            if actions:
                ca_df = pd.DataFrame(actions)[["name", "category", "primary", "counting", "attribution", "lookback_days", "type"]]
                ca_df["Conv (Selected Range)"] = ca_df["name"].map(lambda n: perf_map.get(n, 0.0))
                st.dataframe(ca_df, use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"Tracking Health Error: {e}")

# ==================== TAB 4: CONVERSION BREAKDOWN, QUALITY & RSA ====================
with t_quality:
    if not selected_account["customer_id"]:
        st.info("Sidebar se client account select karo.")
    else:
        try:
            st.markdown("### 🎯 Conversion Action Breakdown (Account & Per-Campaign)")
            cb1, cb2 = st.columns(2)
            with cb1:
                cp_df = fetch_conv_action_perf(selected_account["customer_id"], str(start_date), str(end_date), by_campaign=False)
                if not cp_df.empty:
                    st.plotly_chart(px.pie(cp_df, names="Conversion Action", values="All Conv", hole=0.45, title="Account Conversion Action Mix"), use_container_width=True)
                else:
                    st.info("Is date range mein conversion breakdown data nahi mila.")
            with cb2:
                cp_camp_df = fetch_conv_action_perf(selected_account["customer_id"], str(start_date), str(end_date), by_campaign=True)
                if not cp_camp_df.empty:
                    st.markdown("#### Per-Campaign Conversions")
                    st.dataframe(cp_camp_df, use_container_width=True, hide_index=True)
                else:
                    st.info("Per-campaign conversion actions available nahi hain.")

            st.divider()
            st.markdown("### 📝 Existing RSA Ad Strength Audit")
            rsa_df = fetch_rsa_ad_strength(selected_account["customer_id"], str(start_date), str(end_date))
            if not rsa_df.empty:
                st.dataframe(rsa_df, use_container_width=True, hide_index=True)
            else:
                st.info("Active Responsive Search Ads nahi mile.")

            st.divider()
            st.markdown("### ⭐ Keyword Quality Score & Landing Page Experience")
            qs_df = fetch_quality_scores(selected_account["customer_id"])
            if not qs_df.empty:
                st.dataframe(qs_df.sort_values("QS (1-10)"), use_container_width=True, hide_index=True)
                low_qs = qs_df[(qs_df["QS (1-10)"] <= 6) | (qs_df["Landing Page Exp"] == "BELOW_AVERAGE") | (qs_df["Ad Relevance"] == "BELOW_AVERAGE")].head(15)
                if not low_qs.empty:
                    if st.button("🚀 Generate Ad Copy & LP Relevancy Action Plan", type="primary"):
                        with st.spinner("Gemini AI naye headlines, descriptions aur LP fixes bana raha hai..."):
                            fixer_prompt = (
                                f"Account: {selected_account['name']} ({curr_code})\n"
                                f"Low QS Keywords:\n{low_qs.to_string(index=False)}\n\n"
                                f"Existing RSA Sample:\n{rsa_df.head(5).to_string(index=False) if not rsa_df.empty else 'None'}\n\n"
                                "Hinglish mein actionable plan do:\n"
                                "1. Ad Quality improve karne ke liye 5 naye RSA Headlines (<30 chars) aur 3 Descriptions (<90 chars).\n"
                                "2. Landing Page relevancy badhane ke exact actions (H1 match, CTA, Trust signals, Speed)."
                            )
                            st.markdown(generate_ai_text_safe(fixer_prompt, temperature=0.3))
            else:
                st.info("Active keywords ke liye Quality Score data available nahi hai.")
        except Exception as e:
            st.error(f"Quality Tab Error: {e}")

# ==================== TAB 5: KEYWORDS, WASTE & NEGATIVES ====================
with t_waste:
    if not selected_account["customer_id"]:
        st.info("Sidebar se client account select karo.")
    else:
        try:
            st.markdown(f"### 🚀 Converting Search Terms (Ad-Group Duplicate Check + 1-Click Add) ({start_date} to {end_date})")
            win_df = fetch_winning_search_terms(selected_account["customer_id"], str(start_date), str(end_date))
            if win_df.empty:
                st.info("Is date range mein converting search terms nahi mile.")
            else:
                st.dataframe(win_df.drop(columns=["Ad Group ID"]), use_container_width=True, hide_index=True)
                st.download_button("📥 Download Winning Search Terms (CSV)", win_df.to_csv(index=False), "add_keywords.csv", "text/csv")

                new_wins = win_df[win_df["Already in AdGroup?"] == "No (Add New)"].head(8)
                if not new_wins.empty:
                    pos_match = st.radio("Positive Keyword Match Type:", ["EXACT", "PHRASE"], horizontal=True, key="pos_mt")
                    for i, wrow in new_wins.iterrows():
                        c1, c2 = st.columns([3, 1])
                        with c1:
                            st.markdown(f"**{wrow['Search Term']}** — *{wrow['Ad Group']}* ({wrow['Conversions']} Conv, CPA: {curr_sym}{wrow['CPA']:,.2f})")
                        with c2:
                            if st.button("➕ Add Keyword", key=f"add_kw_{i}_{wrow['Ad Group ID']}", disabled=not write_ok, use_container_width=True):
                                ok, msg = add_positive_keyword_to_adgroup(selected_account["customer_id"], wrow["Ad Group ID"], wrow["Search Term"], pos_match)
                                if ok:
                                    st.success(msg)
                                    st.rerun()
                                else:
                                    st.error(msg)

            st.divider()
            st.markdown(f"### 🚫 0-Conversion Search Terms (1-Click Negative Add) ({start_date} to {end_date})")
            w_df = fetch_wasted_search_terms(selected_account["customer_id"], str(start_date), str(end_date))
            min_clicks = st.slider("Minimum clicks (kam data par negative mat lagao):", 1, 30, 3)
            w_df = w_df[w_df["Clicks"] >= min_clicks] if not w_df.empty else w_df
            if w_df.empty:
                st.success("✅ Is date range mein koi 0-conversion spending search term nahi mila!")
            else:
                st.error(f"🚨 **Total Wasted Spend (Top 100 0-Conv Terms):** {curr_sym}{w_df['Spend'].sum():,.2f}")
                st.dataframe(w_df.drop(columns=["Campaign ID"]), use_container_width=True, hide_index=True)
                st.download_button("📥 Download 0-Conv Search Terms (CSV)", w_df.to_csv(index=False), "waste_terms.csv", "text/csv")

                neg_match = st.radio("Negative Keyword Match Type:", ["EXACT", "PHRASE"], horizontal=True, key="neg_mt")
                for i, wrow in w_df.head(10).iterrows():
                    c1, c2 = st.columns([3, 1])
                    with c1:
                        st.markdown(f"**{wrow['Search Term']}** — *{wrow['Campaign']}* | Spend: {curr_sym}{wrow['Spend']:,.2f}")
                    with c2:
                        if st.button("🚫 Add Negative", key=f"neg_{i}_{wrow['Campaign ID']}", disabled=not write_ok, use_container_width=True):
                            ok, msg = add_negative_keyword_to_campaign(selected_account["customer_id"], wrow["Campaign ID"], wrow["Search Term"], neg_match)
                            if ok:
                                st.success(msg)
                            else:
                                st.error(msg)
        except Exception as e:
            st.error(f"Waste Tab Error: {e}")

# ==================== TAB 6: KEYWORD PLANNER ====================
with t_kp:
    st.markdown("### 💡 Live Google Ads Keyword Planner")
    if not selected_account["customer_id"]:
        st.info("Sidebar se client account select karo.")
    else:
        kp_c1, kp_c2, kp_c3, kp_c4 = st.columns([2, 2, 1, 1])
        with kp_c1:
            seed_input = st.text_input("Seed Keywords (comma separated):", placeholder="e.g., skin clinic near me, fat freezing")
        with kp_c2:
            url_input = st.text_input("Website / Landing Page URL (Optional):", placeholder="https://example.com")
        with kp_c3:
            geo_choice = st.selectbox("Target Country:", list(GEO_TARGETS.keys()), index=0, key="kp_geo")
        with kp_c4:
            lang_choice = st.selectbox("Language:", list(LANGUAGE_CONSTANTS.keys()), index=0, key="kp_lang")

        if st.button("🔍 Get Keyword Ideas & Search Volume", type="primary"):
            seeds = [s.strip() for s in seed_input.split(",") if s.strip()]
            with st.spinner("Google Ads Keyword Planner data aa raha hai..."):
                try:
                    kp_df = run_keyword_planner(selected_account["customer_id"], seeds, url_input.strip(), GEO_TARGETS[geo_choice], LANGUAGE_CONSTANTS[lang_choice])
                    st.session_state["kp_results"] = kp_df
                except Exception as e:
                    st.error(f"Keyword Planner Error: {e}")

        if "kp_results" in st.session_state and not st.session_state["kp_results"].empty:
            kp_df = st.session_state["kp_results"]
            st.dataframe(kp_df, use_container_width=True, hide_index=True)
            st.download_button("📥 Download Keyword Ideas (CSV)", kp_df.to_csv(index=False), "keyword_planner_ideas.csv", "text/csv")

            if st.button("✨ Auto-Group Keywords into Ad Groups (AI)"):
                with st.spinner("Gemini themes ke hisaab se Ad Groups bana raha hai..."):
                    grp_prompt = f"In keywords ko tightly themed Google Ads Ad Groups mein group karo (Hinglish):\n{kp_df.head(40).to_string(index=False)}"
                    st.markdown(generate_ai_text_safe(grp_prompt, temperature=0.2))

# ==================== TAB 7: CAMPAIGN CREATOR (PAUSED MODE) ====================
with t_creator:
    mode = st.radio("Mode:", ["Manual", "AI Powered"], horizontal=True)
    if mode == "AI Powered":
        ai_campaign.render(get_secret("GEMINI_API_KEY"), get_secret("PAGESPEED_API_KEY"), selected_account["name"])
        acct = selected_account["customer_id"]
        st.markdown("#### 📍 Keyword data ki location")
        area = st.session_state.get("p1_result", {}).get("inputs", {}).get("area", "")
        place = st.text_input("City / area / pincode search (e.g. Auckland):", value=area, key=f"p2_q_{acct}")
        found = st.session_state.setdefault(f"p2_found_{acct}", {})
        if st.button("Location dhoondo", key="p2_find") and place.strip():
            try:
                hits = search_locations(place.strip())
                found.update(hits)
                if not hits:
                    st.warning("Kuch nahi mila. Sirf city ka naam likh kar try karo.")
            except Exception as e:
                st.error(f"Location search error: {e}")
        picked = st.multiselect("Locations (max 10):", list(found), max_selections=10, key=f"p2_locs_{acct}")
        geo_ids = [found[x].split("/")[-1] for x in picked]
        if geo_ids:
            ai_ads.render(get_secret("GEMINI_API_KEY"),
                          lambda seeds, url: run_keyword_planner(acct, seeds, url, geo_ids, "1000"),
                          lambda words: keyword_metrics(acct, words, geo_ids, "1000"),
                          curr_sym, ", ".join(picked))
        else:
            st.info("Phase 2 ke liye kam se kam ek location dhoond kar select karo.")
    else:
        st.markdown("### 🚀 Campaign Creator (Safe `PAUSED` Mode)")
        st.caption("Har naya campaign default **`PAUSED`** state mein create hoga — Location, Language, aur Bidding Strategy properly attach hongi.")
        if not selected_account["customer_id"]:
            st.info("Sidebar se client account select karo.")
        else:
            ctype = st.radio("Campaign Type:", ["Search", "Display", "Performance Max"], horizontal=True)
            with st.expander("✨ AI se draft banao", expanded=True):
                brief = st.text_area("Business / offer ke baare mein likho:", key="ai_brief")
                ai_url = st.text_input("Website URL:", key="ai_url")
                ai_lang = st.selectbox("Ad copy language:", list(LANGUAGE_CONSTANTS), key="ai_lang")
                if st.button("Generate draft", disabled=not brief.strip()):
                    try:
                        with st.spinner("AI draft bana raha hai..."):
                            d = ai_campaign_draft(brief, ai_url, ctype, ai_lang)
                        st.session_state["cr_kws"] = "\n".join(d.get("keywords", []))
                        st.session_state["cr_hl"] = "\n".join(h for h in d.get("headlines", []) if len(h) <= 30)
                        st.session_state["cr_ds"] = "\n".join(x for x in d.get("descriptions", []) if len(x) <= 90)
                        st.session_state["cr_long"] = d.get("long_headline", "")[:90]
                        st.session_state["cr_biz"] = d.get("business_name", "")[:25]
                        st.session_state["cr_url"] = ai_url
                    except Exception as e:
                        st.error(f"AI draft error: {e}")
                st.caption("AI ka draft hai: submit se pehle har claim aur keyword check karo.")
            acct = selected_account["customer_id"]
            opts = {}
            st.markdown("#### 📍 Locations (city, state, pincode, area)")
            query = st.text_input("Location search (e.g. Auckland):", key=f"loc_q_{acct}")
            found = st.session_state.setdefault(f"loc_found_{acct}", {})
            if st.button("Search location") and query.strip():
                try:
                    found.update(search_locations(query.strip()))
                except Exception as e:
                    st.error(f"Location search error: {e}")
            inc = st.multiselect("Target locations (khali = neeche wali Country):", list(found), key=f"inc_{acct}")
            exc = st.multiselect("Exclude locations:", list(found), key=f"exc_{acct}")
            opts["include"], opts["exclude"] = [found[x] for x in inc], [found[x] for x in exc]
            if st.checkbox("Radius targeting"):
                r1, r2, r3 = st.columns(3)
                lat = r1.number_input("Latitude", -90.0, 90.0, 0.0, format="%.6f")
                lng = r2.number_input("Longitude", -180.0, 180.0, 0.0, format="%.6f")
                km = r3.number_input("Radius (km)", 1.0, 500.0, 10.0)
                if lat or lng:
                    opts["radius"] = (lat, lng, km)
            try:
                goal_map = {f"{x['name']} ({x['category']})": x["resource_name"] for x in fetch_conversion_actions(acct)}
            except Exception as e:
                goal_map = {}
                st.warning(f"Conversion actions load nahi hue: {e}")
            goals = st.multiselect("🎯 Conversion Goals (khali = account default):", list(goal_map), key=f"goal_{acct}")
            opts["goals"] = [goal_map[x] for x in goals]

            if ctype == "Search":
                with st.expander("⚙️ Search campaign settings"):
                    lines = lambda t: list(dict.fromkeys(x.strip() for x in t.splitlines() if x.strip()))
                    opts["interest"] = st.radio("Location option:", ["Presence", "Presence or interest"]) != "Presence"
                    opts["display_network"] = st.checkbox("Display Network expansion")
                    extra_langs = st.multiselect("Extra languages:", list(LANGUAGE_CONSTANTS))
                    opts["languages"] = [LANGUAGE_CONSTANTS[x] for x in extra_langs if x != st.session_state.get("cr_lang")]
                    opts["end"] = st.date_input("End date (optional):", value=None)
                    opts["days"] = st.multiselect("Ad schedule days (khali = 24x7):",
                        ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"])
                    opts["hours"] = st.slider("Ad schedule hours:", 0, 24, (0, 24))
                    opts["no_devices"] = st.multiselect("Exclude devices:", ["MOBILE", "DESKTOP", "TABLET"])
                    opts["negatives"] = lines(st.text_area("Negative keywords (ek line mein ek):"))
                    opts["sitelinks"] = lines(st.text_area("Sitelinks (Text max 25 | https://url):"))
                    opts["callouts"] = lines(st.text_area("Callouts (ek line mein ek, max 25):"))
                    opts["path1"] = st.text_input("Display path 1:", max_chars=15)
                    opts["path2"] = st.text_input("Display path 2:", max_chars=15)
                    opts["tracking"] = st.text_input("Tracking template:")
                    opts["suffix"] = st.text_input("Final URL suffix:")
            st.session_state["cr_opts"] = opts

            if ctype != "Search":
                with st.form("asset_campaign_form"):
                    name = st.text_input("Campaign Name:")
                    budget = st.number_input(f"Daily Budget ({curr_code}):", min_value=1.0,
                                             value=500.0 if curr_code == "INR" else 20.0)
                    geo = st.selectbox("Target Country:", list(GEO_TARGETS))
                    lang = st.selectbox("Language:", list(LANGUAGE_CONSTANTS))
                    url = st.text_input("Final URL:", key="cr_url")
                    biz = st.text_input("Business Name (max 25):", key="cr_biz", max_chars=25)
                    hl = st.text_area("Headlines (ek line mein ek, max 30):", key="cr_hl")
                    long_hl = st.text_input("Long Headline (max 90):", key="cr_long", max_chars=90)
                    ds = st.text_area("Descriptions (ek line mein ek, max 90):", key="cr_ds")
                    photo = st.file_uploader("Marketing photo (kam se kam 1200x1200, subject center mein)", type=["jpg", "jpeg", "png"])
                    logo = st.file_uploader("Logo", type=["jpg", "jpeg", "png"])
                    if st.form_submit_button(f"Create PAUSED {ctype} campaign", type="primary", disabled=not write_ok):
                        hls = list(dict.fromkeys(x.strip() for x in hl.splitlines() if x.strip()))
                        dss = list(dict.fromkeys(x.strip() for x in ds.splitlines() if x.strip()))
                        if not all([name, biz, long_hl, photo, logo]) or not url.startswith("https://") or len(hls) < 3 or len(dss) < 2:
                            st.error("Sab fields, https:// URL, 3 headlines, 2 descriptions, photo aur logo zaroori hain.")
                        elif any(len(x) > 30 for x in hls) or any(len(x) > 90 for x in dss) or min(map(len, dss)) > 60:
                            st.error("Headline max 30, description max 90, aur ek description 60 chars tak ki ho.")
                        else:
                            with st.spinner("Campaign ban raha hai..."):
                                ok, msg = create_paused_asset_campaign(
                                    selected_account["customer_id"], ctype, name, budget, GEO_TARGETS[geo],
                                    LANGUAGE_CONSTANTS[lang], url, biz, hls, long_hl, dss, photo, logo)
                            (st.success if ok else st.error)(msg)
            else:
                with st.form("create_campaign_form"):
                    fc1, fc2 = st.columns(2)
                    with fc1:
                        new_camp_name = st.text_input("Campaign Name:", placeholder="e.g., Search - Brand - India")
                        new_budget = st.number_input(f"Daily Budget ({curr_code}):", min_value=1.0, value=500.0 if curr_code == "INR" else 20.0, step=5.0)
                        new_bidding = st.selectbox(
                            "Bidding Strategy:",
                            ["Maximize Clicks", "Maximize Conversions", "Maximize Conversion Value", "Manual CPC"],
                        )
                        target_val = st.number_input(
                            f"Optional Target ({curr_code} Max CPC / Target CPA / Target ROAS):",
                            min_value=0.0,
                            value=0.0,
                            step=1.0,
                        )
                    with fc2:
                        new_geo = st.selectbox("Target Location (Country):", list(GEO_TARGETS.keys()), index=0, key="cr_geo")
                        new_lang = st.selectbox("Language:", list(LANGUAGE_CONSTANTS.keys()), index=0, key="cr_lang")
                        new_start_dt = st.date_input("Start Date:", date.today())
                        include_partners = st.checkbox("Include Search Partners Network", value=False)

                    ag1, ag2, ag3 = st.columns(3)
                    with ag1:
                        new_ag_name = st.text_input("Ad Group Name:", value="Ad Group 1", key="cr_ag")
                    with ag2:
                        default_kw_match = st.selectbox("Default Match Type (unbracketed):", ["PHRASE", "EXACT", "BROAD"])
                    with ag3:
                        new_final_url = st.text_input("Final Landing Page URL:", placeholder="https://example.com/offer", key="cr_url")

                    new_kws = st.text_area("Keywords (ek line mein ek — `[exact]` ya `\"phrase\"` supported):", height=95, key="cr_kws")
                    new_headlines = st.text_area("RSA Headlines (ek line mein ek, max 30 chars, kam se kam 3):", height=105, key="cr_hl")
                    new_descriptions = st.text_area("RSA Descriptions (ek line mein ek, max 90 chars, kam se kam 2):", height=85, key="cr_ds")

                    submitted = st.form_submit_button("✅ Create PAUSED Campaign in Google Ads", type="primary", disabled=not write_ok)
                    if submitted:
                        kw_list = [k.strip() for k in new_kws.splitlines() if k.strip()]
                        hl_list = [h.strip() for h in new_headlines.splitlines() if h.strip()]
                        ds_list = [d.strip() for d in new_descriptions.splitlines() if d.strip()]
                        bad_hl = [h for h in hl_list if len(h) > 30]
                        bad_ds = [d for d in ds_list if len(d) > 90]

                        if not new_camp_name or not new_ag_name or not new_final_url or len(hl_list) < 3 or len(ds_list) < 2:
                            need = {"Campaign Name": new_camp_name, "Ad Group Name": new_ag_name, "Final URL": new_final_url,
                                    "3 Headlines": len(hl_list) >= 3, "2 Descriptions": len(ds_list) >= 2}
                            st.error("Ye missing hai: " + ", ".join(k for k, v in need.items() if not v))
                        elif bad_hl or bad_ds:
                            st.error(f"Character limit exceed hui! Headlines >30 chars: {bad_hl} | Descriptions >90 chars: {bad_ds}")
                        else:
                            with st.spinner("Google Ads mein campaign ban raha hai..."):
                                ok, msg = create_paused_search_campaign(
                                    selected_account["customer_id"],
                                    new_camp_name,
                                    new_budget,
                                    new_bidding,
                                    target_val,
                                    GEO_TARGETS[new_geo],
                                    LANGUAGE_CONSTANTS[new_lang],
                                    include_partners,
                                    new_start_dt,
                                    new_ag_name,
                                    kw_list,
                                    default_kw_match,
                                    new_final_url,
                                    hl_list,
                                    ds_list,
                                )
                                if ok:
                                    st.success(msg)
                                else:
                                    st.error(msg)

# ==================== TAB 8: AI ANALYST CHAT ====================
with t_chat:
    SYSTEM_PROMPT = (
        "You are a senior Performance Marketing Analyst for Recharge Trendd setter.\n"
        f"Account: {selected_account['name']} | Customer ID: {selected_account['customer_id']} | Currency: {curr_code} ({curr_sym}) | Date: {start_date} to {end_date}.\n"
        f"STRICT RULES: Always use {curr_sym} ({curr_code}). Divide cost_micros by 1,000,000. Never use ALL_TIME or OR in GAQL queries. Respond concisely in Hinglish."
    )

    if "messages" not in st.session_state:
        st.session_state.messages = []

    st.markdown("**Quick AI Actions:**")
    q1, q2, q3, q4 = st.columns(4)
    quick_prompt = None
    with q1:
        if st.button("🔍 Wasted Spend & Negatives", use_container_width=True):
            quick_prompt = f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke top 15 0-conversion search terms ({curr_code}) dikhao aur Negative Keywords list do."
    with q2:
        if st.button("🚀 Keywords to Add", use_container_width=True):
            quick_prompt = f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke converting search terms nikaalo."
    with q3:
        if st.button("✨ Ad Copy & LP Audit", use_container_width=True):
            quick_prompt = f"{selected_account['name']} ({selected_account['customer_id']}) ke low QS/CVR keywords check karo. Ad copy aur LP relevancy actions batao."
    with q4:
        if st.button("📝 Client Report (WhatsApp)", use_container_width=True):
            quick_prompt = f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke live data ({curr_code}) par English WhatsApp update likho."

    st.divider()
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_input = st.chat_input("e.g., Specific campaign ka naam likh kar placements, keywords, ad copy ya LP fixes maango...")
    active_prompt = quick_prompt or user_input

    if active_prompt:
        st.session_state.messages.append({"role": "user", "content": active_prompt})
        with st.chat_message("user"):
            st.markdown(active_prompt)

        gemini_contents = [
            types.Content(role="user" if m["role"] == "user" else "model", parts=[types.Part.from_text(text=m["content"])])
            for m in st.session_state.messages
        ]

        with st.chat_message("assistant"):
            with st.spinner("Google Ads data fetch aur analyze ho raha hai..."):
                answer = generate_ai_text_safe(
                    gemini_contents,
                    system_instruction=SYSTEM_PROMPT,
                    tools=[run_gaql_query],
                    temperature=0.0,
                )
                st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})

    if "last_csv_data" in st.session_state:
        st.download_button(
            "📥 Download Last Raw GAQL Data (CSV)",
            st.session_state["last_csv_data"],
            f"{selected_account['name'].replace(' ', '_')}_gaql.csv",
            "text/csv",
        )

# ==================== TAB 9: MANAGE, PACING, HISTORY ====================
with t_manage:
    cid = selected_account["customer_id"]
    if not cid:
        st.info("Sidebar se client account select karo.")
    else:
        st.markdown("### ▶️ Enable / Pause aur Budget")
        try:
            options = list_campaigns(cid)
            if options:
                row = options[st.selectbox("Campaign:", list(options), key=f"mg_{cid}")]
                budget = row.campaign_budget.amount_micros / 1_000_000
                if row.campaign_budget.explicitly_shared:
                    st.warning("Ye shared budget hai: badlav dusri campaigns par bhi lagega.")
                new_budget = st.number_input(f"Daily budget ({curr_code}):", min_value=0.01,
                                             value=max(budget, 0.01), key=f"bud_{cid}_{row.campaign.id}")
                sure = st.checkbox("Haan, live account me change karna hai", key=f"sure_{cid}_{row.campaign.id}")
                locked = not (write_ok and sure)
                b1, b2, b3 = st.columns(3)
                action = None
                if b1.button("▶️ Enable", disabled=locked):
                    action = lambda: update_campaign(cid, row.campaign.id, "ENABLED")
                if b2.button("⏸️ Pause", disabled=locked):
                    action = lambda: update_campaign(cid, row.campaign.id, "PAUSED")
                if b3.button("💰 Update budget", disabled=locked):
                    action = lambda: update_budget(cid, row.campaign_budget.id, new_budget)
                if action:
                    action()
                    st.cache_data.clear()
                    st.success("Ho gaya! Google Ads me check karein.")
        except Exception as e:
            st.error(f"Manage error: {e}")

        st.markdown("### 📈 Is mahine ki Budget Pacing")
        try:
            last = date.today() - timedelta(days=1)
            first = last.replace(day=1)
            month_days = ((first + timedelta(days=32)).replace(day=1) - first).days
            mtd = fetch_campaign_metrics(cid, str(first), str(last))
            if not mtd.empty:
                pace = mtd[mtd["Status"] == "ENABLED"][["Campaign", "Daily Budget", "Spend"]].copy()
                pace["Projected"] = (pace["Spend"] / last.day * month_days).round(2)
                pace["Pacing %"] = (pace["Projected"] / (pace["Daily Budget"] * month_days) * 100).round(1)
                st.dataframe(pace, use_container_width=True, hide_index=True)
                st.caption(f"{first} se {last} tak. Beech me budget badla ho ya campaign naya ho to % andaza hai.")
            else:
                st.info("Is mahine ka data nahi mila.")
        except Exception as e:
            st.error(f"Pacing error: {e}")

        st.markdown("### 🕓 Change History (14 din)")
        if st.button("Load change history"):
            try:
                st.dataframe(change_history(cid), use_container_width=True, hide_index=True)
            except Exception as e:
                st.error(f"History error: {e}")
