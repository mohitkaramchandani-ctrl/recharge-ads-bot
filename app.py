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
    /* Custom Large-Font Wrapped Campaign Table */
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
        font-size: 14.5px;
        color: #0F172A;
    }
    .ads-table thead th {
        background: #0F172A;
        color: #F8FAFC;
        font-weight: 700;
        padding: 12px 10px;
        text-align: left;
        border-bottom: 2px solid #38BDF8;
        white-space: nowrap;
    }
    .ads-table tbody td {
        padding: 11px 10px;
        border-bottom: 1px solid #E2E8F0;
        vertical-align: top;
    }
    .ads-table tbody tr:hover {
        background: #F1F5F9;
    }
    .ads-table td.camp-name {
        min-width: 240px;
        max-width: 340px;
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
        font-size: 15px;
        border-top: 2px solid #0284C7;
        border-bottom: none;
    }
    .status-pill {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 12px;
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

def render_campaign_html_table(df: pd.DataFrame, curr_sym: str) -> str:
    tot_spend = df["Spend"].sum()
    tot_impr = int(df["Impressions"].sum())
    tot_clicks = int(df["Clicks"].sum())
    tot_conv = df["Conversions"].sum()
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
            f'<td class="num">{curr_sym}{r["Spend"]:,.2f}</td>'
            f'<td class="num">{int(r["Impressions"]):,}</td>'
            f'<td class="num">{int(r["Clicks"]):,}</td>'
            f'<td class="num">{r["CTR (%)"]:.2f}%</td>'
            f'<td class="num">{curr_sym}{r["Avg CPC"]:,.2f}</td>'
            f'<td class="num">{r["Conversions"]:,.2f}</td>'
            f'<td class="num">{r["CVR (%)"]:.2f}%</td>'
            f'<td class="num">{curr_sym}{r["CPA"]:,.2f}</td>'
            f'<td class="num">{r["Search IS (%)"]:.1f}%</td>'
            f'<td class="num">{r["Lost IS Budget (%)"]:.1f}%</td>'
            f'<td class="num">{r["Lost IS Rank (%)"]:.1f}%</td>'
            "</tr>"
        )

    total_row = (
        '<tr class="total-row">'
        '<td class="camp-name">TOTAL / WEIGHTED AVG</td>'
        '<td>—</td>'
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
        '<th>Campaign</th><th>Status</th>'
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
                "Campaign ID": str(row.campaign.id),
                "Campaign": row.campaign.name,
                "Channel": row.campaign.advertising_channel_type.name,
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
def fetch_placements(customer_id: str, start_str: str, end_str: str, campaign_id: str = ""):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    camp_filter = f"AND campaign.id = {campaign_id}" if campaign_id else ""
    query = f"""
        SELECT
            group_placement_view.display_name,
            group_placement_view.placement_type,
            group_placement_view.target_url,
            metrics.cost_micros,
            metrics.impressions,
            metrics.clicks,
            metrics.video_views,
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
                "Placement": gp.display_name or gp.target_url,
                "Type": gp.placement_type.name,
                "URL": gp.target_url,
                "Spend": round(row.metrics.cost_micros / 1_000_000, 2),
                "Impressions": int(row.metrics.impressions),
                "Clicks": int(row.metrics.clicks),
                "Video Views": int(row.metrics.video_views),
                "Conversions": round(float(row.metrics.conversions), 2),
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
                "Spend": round(row.metrics.cost_micros / 1_000_000, 2),
                "Impressions": int(row.metrics.impressions),
                "Clicks": int(row.metrics.clicks),
                "Conversions": round(float(row.metrics.conversions), 2),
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
            metrics.video_views,
            metrics.video_view_rate,
            metrics.average_cpv,
            metrics.video_quartile_p25_rate,
            metrics.video_quartile_p50_rate,
            metrics.video_quartile_p75_rate,
            metrics.video_quartile_p100_rate
        FROM {resource}
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          {camp_filter}
    """
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    total_views = 0
    vr_list, cpv_list, q25, q50, q75, q100 = [], [], [], [], [], []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            m = row.metrics
            total_views += int(m.video_views)
            if m.video_view_rate:
                vr_list.append(m.video_view_rate * 100)
            if m.average_cpv:
                cpv_list.append(m.average_cpv / 1_000_000)
            if m.video_quartile_p25_rate:
                q25.append(m.video_quartile_p25_rate * 100)
            if m.video_quartile_p50_rate:
                q50.append(m.video_quartile_p50_rate * 100)
            if m.video_quartile_p75_rate:
                q75.append(m.video_quartile_p75_rate * 100)
            if m.video_quartile_p100_rate:
                q100.append(m.video_quartile_p100_rate * 100)
    if total_views == 0 and not q25:
        return {}
    return {
        "views": total_views,
        "view_rate": sum(vr_list) / len(vr_list) if vr_list else 0.0,
        "avg_cpv": sum(cpv_list) / len(cpv_list) if cpv_list else 0.0,
        "p25": sum(q25) / len(q25) if q25 else 0.0,
        "p50": sum(q50) / len(q50) if q50 else 0.0,
        "p75": sum(q75) / len(q75) if q75 else 0.0,
        "p100": sum(q100) / len(q100) if q100 else 0.0,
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
                "All Conv": round(float(row.metrics.all_conversions), 2),
            })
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
            ad_group_criterion.quality_info.search_predicted_ctr
        FROM keyword_view
        WHERE ad_group_criterion.status = 'ENABLED'
          AND campaign.status = 'ENABLED'
          AND ad_group_criterion.quality_info.quality_score > 0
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
def fetch_wasted_search_terms(customer_id: str, start_str: str, end_str: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = f"""
        SELECT
            campaign.name,
            search_term_view.search_term,
            metrics.cost_micros,
            metrics.clicks,
            metrics.impressions,
            metrics.conversions
        FROM search_term_view
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND metrics.conversions = 0
          AND metrics.cost_micros > 0
        ORDER BY metrics.cost_micros DESC
        LIMIT 100
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            rows.append({
                "Campaign": row.campaign.name,
                "Search Term": row.search_term_view.search_term,
                "Spend": round(row.metrics.cost_micros / 1_000_000, 2),
                "Clicks": int(row.metrics.clicks),
                "Impressions": int(row.metrics.impressions),
                "Conversions": float(row.metrics.conversions),
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=600)
def fetch_winning_search_terms(customer_id: str, start_str: str, end_str: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = f"""
        SELECT
            campaign.name,
            ad_group.name,
            search_term_view.search_term,
            metrics.cost_micros,
            metrics.clicks,
            metrics.conversions
        FROM search_term_view
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
          AND metrics.conversions > 0
        ORDER BY metrics.conversions DESC
        LIMIT 50
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=clean_id, query=query):
        for row in batch.results:
            spend = round(row.metrics.cost_micros / 1_000_000, 2)
            conv = round(float(row.metrics.conversions), 2)
            term = row.search_term_view.search_term
            rows.append({
                "Campaign": row.campaign.name,
                "Ad Group": row.ad_group.name,
                "Search Term": term,
                "Suggested Keyword": f"[{term}]",
                "Recommended Match": "Exact / Phrase",
                "Spend": spend,
                "Clicks": int(row.metrics.clicks),
                "Conversions": conv,
                "CPA": round(spend / conv, 2) if conv > 0 else 0.0,
            })
    return pd.DataFrame(rows)

# ---------------- AUTO-FIX MUTATIONS ----------------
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
        return True, "Fix successfully Google Ads account mein apply ho gaya!"
    except Exception as e:
        return False, f"API Error: {str(e)}"

def exclude_placement_from_campaign(customer_id: str, campaign_id: str, placement_url: str, placement_type: str):
    """Safely adds a negative placement (YouTube Channel, Video, Website, or App) at campaign level."""
    clean_id = customer_id.replace("-", "").strip()
    client = get_ads_client()
    service = client.get_service("CampaignCriterionService")
    operation = client.get_type("CampaignCriterionOperation")
    criterion = operation.create
    criterion.campaign = client.get_service("CampaignService").campaign_path(clean_id, campaign_id)
    criterion.negative = True

    if placement_type == "YOUTUBE_CHANNEL" and placement_url:
        channel_id = placement_url.rstrip("/").split("/")[-1]
        criterion.youtube_channel.channel_id = channel_id
    elif placement_type == "YOUTUBE_VIDEO" and placement_url:
        vid_id = placement_url.split("v=")[-1].split("&")[0] if "v=" in placement_url else placement_url.rstrip("/").split("/")[-1]
        criterion.youtube_video.video_id = vid_id
    else:
        criterion.placement.url = placement_url

    try:
        service.mutate_campaign_criteria(customer_id=clean_id, operations=[operation])
        fetch_placements.clear()
        return True, f"Excluded from campaign: {placement_url}"
    except Exception as e:
        return False, f"API Error: {str(e)}"

# ---------------- AI TOOLS ----------------
def list_mcc_accounts() -> str:
    """Returns all active client accounts linked under the Recharge Trendd setter MCC."""
    return json.dumps(fetch_mcc_accounts())

def run_gaql_query(customer_id: str, query: str) -> str:
    """Executes a GAQL query on a specific Google Ads customer_id (digits only) and returns results."""
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return f"GAQL Error: Invalid customer_id '{customer_id}'. Use digits only."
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
    today = date.today()
    if date_option == "Last 7 Days":
        start_date, end_date = today - timedelta(days=7), today
    elif date_option == "Last 14 Days":
        start_date, end_date = today - timedelta(days=14), today
    elif date_option == "Last 30 Days":
        start_date, end_date = today - timedelta(days=30), today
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
            <div class="hero-title">⚡ Recharge Ads Command Center</div>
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

# Preload campaigns once for Overview & Dynamic Audience dropdown
campaigns_df = pd.DataFrame()
if selected_account["customer_id"]:
    try:
        campaigns_df = fetch_campaign_metrics(selected_account["customer_id"], str(start_date), str(end_date))
    except Exception:
        campaigns_df = pd.DataFrame()

# ---------------- 6 MODULAR TABS ----------------
t_overview, t_aud, t_health, t_quality, t_waste, t_chat = st.tabs([
    "📊 Overview",
    "👥 Audience, Timing & Placements",
    "🩺 Tracking Health & Fix",
    "🎯 Quality, Copy & LP",
    "🔍 Keywords, Waste & Negatives",
    "🤖 AI Analyst Chat",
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
                p_clicks = int(prev_df["Clicks"].sum()) if not prev_df.empty else 0
                p_impr = int(prev_df["Impressions"].sum()) if not prev_df.empty else 0
                p_conv = prev_df["Conversions"].sum() if not prev_df.empty else 0.0
                p_ctr = (p_clicks / p_impr * 100) if p_impr > 0 else 0.0
                p_cpa = (p_spend / p_conv) if p_conv > 0 else 0.0

                k1, k2, k3, k4, k5 = st.columns(5)
                k1.metric("Total Spend", f"{curr_sym}{t_spend:,.2f}", pct_delta(t_spend, p_spend))
                k2.metric("Clicks", f"{t_clicks:,}", pct_delta(t_clicks, p_clicks))
                k3.metric("Avg CTR", f"{t_ctr:.2f}%", pct_delta(t_ctr, p_ctr))
                k4.metric("Conversions", f"{t_conv:,.2f}", pct_delta(t_conv, p_conv))
                k5.metric("Avg CPA", f"{curr_sym}{t_cpa:,.2f}" if t_conv > 0 else "N/A", pct_delta(t_cpa, p_cpa), delta_color="inverse")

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
                    scatter_df = df[df["Spend"] > 0].copy()
                    scatter_df["Bubble"] = scatter_df["Spend"].clip(lower=1)
                    fig_eff = px.scatter(
                        scatter_df,
                        x="CTR (%)",
                        y="CPA",
                        size="Bubble",
                        color="Conversions",
                        hover_name="Campaign",
                        hover_data=["Spend", "Clicks", "CVR (%)", "Lost IS Budget (%)"],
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

# ==================== TAB 2: DYNAMIC AUDIENCE, TIMING & PLACEMENTS ====================
with t_aud:
    st.markdown("### 👥 Audience, Best Time & Video/Display Placements")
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

            if sel_camp_id:
                st.caption(f"Showing live breakdown for: **{chosen_label}**")

            # --- Demographics: Age & Gender ---
            d1, d2 = st.columns(2)
            with d1:
                age_df = fetch_age_breakdown(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                if not age_df.empty:
                    fig_age = px.bar(age_df, x="Age Range", y="Spend", color="Conversions", text_auto=True, title=f"Age Range Breakdown ({curr_code})")
                    st.plotly_chart(fig_age, use_container_width=True)
                else:
                    st.info("Age breakdown data available nahi hai.")
            with d2:
                gen_df = fetch_gender_breakdown(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                if not gen_df.empty:
                    fig_gen = px.pie(gen_df, names="Gender", values="Spend", hole=0.45, title=f"Gender Spend Share ({curr_code})")
                    st.plotly_chart(fig_gen, use_container_width=True)
                else:
                    st.info("Gender breakdown data available nahi hai.")

            st.divider()

            # --- Best Time Heatmap (Day of Week x Hour) & Device ---
            t1, t2 = st.columns([2, 1])
            with t1:
                dh_df = fetch_day_hour_heatmap(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                if not dh_df.empty:
                    metric_choice = st.radio("Heatmap Metric:", ["Conversions", "Clicks", "Spend"], horizontal=True)
                    day_order = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
                    piv = dh_df.pivot_table(index="Day", columns="Hour", values=metric_choice, aggfunc="sum", fill_value=0)
                    piv = piv.reindex([d for d in day_order if d in piv.index])
                    fig_hm = px.imshow(
                        piv,
                        aspect="auto",
                        color_continuous_scale="Blues",
                        title=f"Best Performing Time Heatmap ({metric_choice})",
                        labels=dict(x="Hour of Day (0-23)", y="Day", color=metric_choice),
                    )
                    st.plotly_chart(fig_hm, use_container_width=True)
                else:
                    st.info("Day/Hour data available nahi hai.")
            with t2:
                dev_df = fetch_device_breakdown(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                if not dev_df.empty:
                    st.markdown("#### 📱 Device Breakdown")
                    st.plotly_chart(px.bar(dev_df, x="Device", y="Spend", color="Conversions", text_auto=True), use_container_width=True)
                    st.dataframe(dev_df, use_container_width=True, hide_index=True)

            st.divider()

            # --- Video / Display Section: Engagement, Placements & Topics ---
            st.markdown("### 📺 Video & Display Insights (Placements, Topics & Engagement)")
            vid_data = fetch_video_engagement(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
            if vid_data:
                v1, v2, v3, v4 = st.columns(4)
                v1.metric("Video Views", f"{vid_data['views']:,}")
                v2.metric("View Rate", f"{vid_data['view_rate']:.2f}%")
                v3.metric("Avg CPV", f"{curr_sym}{vid_data['avg_cpv']:.4f}")
                v4.metric("100% Completed", f"{vid_data['p100']:.1f}%")
                funnel_df = pd.DataFrame({
                    "Stage": ["25% Watched", "50% Watched", "75% Watched", "100% Watched"],
                    "Rate (%)": [vid_data["p25"], vid_data["p50"], vid_data["p75"], vid_data["p100"]],
                })
                st.plotly_chart(px.bar(funnel_df, x="Stage", y="Rate (%)", text_auto=".1f", title="Video Watch Retention Funnel"), use_container_width=True)

            p1, p2 = st.columns(2)
            with p1:
                st.markdown("#### 🌐 Top Placements (Channels / Websites / Apps)")
                pl_df = fetch_placements(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                if not pl_df.empty:
                    pl_df["CTR (%)"] = (pl_df["Clicks"] / pl_df["Impressions"] * 100).round(2).fillna(0.0)
                    st.dataframe(pl_df, use_container_width=True, hide_index=True)

                    # ---- 1. SMART RULE-BASED TARGETING & EXCLUSION ----
                    st.markdown("##### ⚡ Smart Placement Suggestions & 1-Click Exclude")
                    good_pl = pl_df[
                        (pl_df["Conversions"] > 0)
                        | ((pl_df["Impressions"] >= 100) & (pl_df["CTR (%)"] >= pl_df["CTR (%)"].median()) & (pl_df["Clicks"] > 0))
                        | (pl_df["Video Views"] >= max(pl_df["Video Views"].median(), 1))
                    ].sort_values(["Conversions", "CTR (%)", "Video Views"], ascending=[False, False, False]).head(15)

                    bad_pl = pl_df[(pl_df["Conversions"] == 0) & (pl_df["Spend"] > 0)].sort_values("Spend", ascending=False).head(10)

                    dl_col1, dl_col2, dl_col3 = st.columns(3)
                    with dl_col1:
                        if not good_pl.empty:
                            st.download_button(
                                "📥 Target CSV",
                                good_pl.to_csv(index=False),
                                f"{selected_account['name'].replace(' ', '_')}_target_placements.csv",
                                "text/csv",
                                use_container_width=True,
                            )
                    with dl_col2:
                        if not bad_pl.empty:
                            st.download_button(
                                "📥 Exclude CSV",
                                bad_pl.to_csv(index=False),
                                f"{selected_account['name'].replace(' ', '_')}_exclude_placements.csv",
                                "text/csv",
                                use_container_width=True,
                            )
                    with dl_col3:
                        st.download_button(
                            "📥 All CSV",
                            pl_df.to_csv(index=False),
                            f"{selected_account['name'].replace(' ', '_')}_all_placements.csv",
                            "text/csv",
                            use_container_width=True,
                        )

                    if not good_pl.empty:
                        st.success(f"🌟 **Add / Target Suggestions ({len(good_pl)} channels):** " + ", ".join(good_pl["Placement"].head(4).tolist()))

                    if not sel_camp_id:
                        st.caption("💡 1-click **Exclude** karne ke liye upar dropdown se ek specific campaign select karo.")
                    elif not bad_pl.empty:
                        st.warning(f"🚫 **{len(bad_pl)} High-Spend / 0-Conv Placements Exclude karne ke liye ready:**")
                        for i, prow in bad_pl.iterrows():
                            c_txt, c_act = st.columns([3, 1])
                            with c_txt:
                                st.markdown(
                                    f"**{prow['Placement']}** (`{prow['Type']}`) — Spend: {curr_sym}{prow['Spend']:,.2f} | Views: {int(prow['Video Views']):,} | CTR: {prow['CTR (%)']}% | 0 Conv"
                                )
                            with c_act:
                                if st.button("🚫 Exclude", key=f"excl_{sel_camp_id}_{i}", use_container_width=True):
                                    ok, msg = exclude_placement_from_campaign(
                                        selected_account["customer_id"],
                                        sel_camp_id,
                                        str(prow["URL"]),
                                        str(prow["Type"]),
                                    )
                                    if ok:
                                        st.success(msg)
                                        st.rerun()
                                    else:
                                        st.error(msg)

                    # ---- 2. AI PLACEMENT SCANNER (Kids / Games / Irrelevant Apps) ----
                    st.markdown("##### 🤖 AI Placement Scanner (Kids / Games / Junk Detector)")
                    if st.button("✨ Scan Placements with Gemini AI", key=f"ai_pl_scan_{sel_camp_id}", use_container_width=True):
                        with st.spinner("Gemini placements ko scan karke irrelevant channels/apps pakad raha hai..."):
                            try:
                                gemini_client = genai.Client(api_key=get_secret("GEMINI_API_KEY"))
                                scan_data = pl_df[["Placement", "Type", "URL", "Spend", "Impressions", "Clicks", "Video Views", "CTR (%)", "Conversions"]].head(40).to_string(index=False)
                                scan_prompt = (
                                    f"Campaign: {chosen_label} | Currency: {curr_code}\n"
                                    f"Placements Data:\n{scan_data}\n\n"
                                    "In placements ko audit karke Hinglish mein crisp table do:\n"
                                    "1. **Exclude Immediately (Kids / Rhymes / Gaming / Irrelevant Apps / High Spend 0 Conv)** — exact naam, reason, aur saved spend.\n"
                                    "2. **Add / Focus (High Intent / High CTR / High Video Views / Converting Channels)** — exact naam aur kyun keep karna chahiye.\n"
                                    "Sirf diye gaye data par based exact naam aur numbers likhna."
                                )
                                res = gemini_client.models.generate_content(
                                    model="gemini-3.5-flash-lite",
                                    contents=scan_prompt,
                                    config=types.GenerateContentConfig(temperature=0.0),
                                )
                                st.markdown(res.text)
                            except Exception as e:
                                st.error(f"AI Scan Error: {e}")
                else:
                    st.info("Is selection ke liye placement data available nahi hai (Search campaigns mein placements nahi hote).")
            with p2:
                st.markdown("#### 🏷️ Content Topics")
                tp_df = fetch_content_topics(selected_account["customer_id"], str(start_date), str(end_date), sel_camp_id)
                if not tp_df.empty:
                    st.dataframe(tp_df, use_container_width=True, hide_index=True)
                else:
                    st.info("Is selection ke liye content topic data available nahi hai.")
        except Exception as e:
            st.error(f"Audience & Placements Tab Error: {e}")

# ==================== TAB 3: TRACKING HEALTH & AUTO-FIX ====================
with t_health:
    st.markdown("### 🩺 Conversion Tracking Health Checker & Auto-Fix")
    if not selected_account["customer_id"]:
        st.info("Sidebar se client account select karo.")
    else:
        try:
            with st.spinner("Conversion tracking audit chal raha hai..."):
                actions = fetch_conversion_actions(selected_account["customer_id"])
                perf_df = fetch_conv_action_perf(selected_account["customer_id"], str(start_date), str(end_date))
                perf_map = dict(zip(perf_df["Conversion Action"], perf_df["All Conv"])) if not perf_df.empty else {}

            issues = []
            lead_categories = {"SUBMIT_LEAD_FORM", "PHONE_CALL_LEAD", "CONTACT", "BOOK_APPOINTMENT", "REQUEST_QUOTE"}
            micro_categories = {"PAGE_VIEW", "OUTBOUND_CLICK", "ENGAGEMENT"}

            for act in actions:
                conv_count = perf_map.get(act["name"], 0.0)
                if act["primary"] and act["category"] in lead_categories and act["counting"] == "MANY_PER_CLICK":
                    issues.append({
                        "severity": "critical",
                        "title": f"Inflated Counting: {act['name']}",
                        "desc": f"Yeh lead/call action `{act['category']}` par `MANY_PER_CLICK` set hai.",
                        "solution": "Ise `ONE_PER_CLICK` par switch karo.",
                        "fix_type": "SET_ONE_PER_CLICK",
                        "resource_name": act["resource_name"],
                        "id": act["id"],
                    })
                if act["primary"] and act["category"] in micro_categories:
                    issues.append({
                        "severity": "critical",
                        "title": f"Micro-Action as Primary: {act['name']}",
                        "desc": f"`{act['category']}` Primary conversion set hai.",
                        "solution": "Ise `Secondary (Observation)` par switch karo.",
                        "fix_type": "SET_SECONDARY",
                        "resource_name": act["resource_name"],
                        "id": act["id"],
                    })
                if act["primary"] and conv_count == 0:
                    issues.append({
                        "severity": "warning",
                        "title": f"0 Conversions (Active Primary): {act['name']}",
                        "desc": f"{start_date} se {end_date} ke beech **0 conversions** record hue hain.",
                        "solution": "GTM / Tag Assistant check karo ya ise Secondary bana do.",
                        "fix_type": "SET_SECONDARY",
                        "resource_name": act["resource_name"],
                        "id": act["id"],
                    })

            if not issues:
                st.markdown(
                    '<div class="health-card health-ok"><div class="hc-title">✅ Conversion Tracking Healthy Hai!</div><div class="hc-desc">Koi major issue nahi mila.</div></div>',
                    unsafe_allow_html=True,
                )
            else:
                st.warning(f"⚠️ **{len(issues)} Tracking Issues Detect Hue Hain.** Kya main inhe theek kar doon?")
                for idx, iss in enumerate(issues):
                    css_cls = "health-critical" if iss["severity"] == "critical" else "health-warning"
                    c_info, c_btn = st.columns([4, 1])
                    with c_info:
                        st.markdown(
                            f'<div class="health-card {css_cls}"><div class="hc-title">{iss["title"]}</div><div class="hc-desc">{iss["desc"]}</div><div class="hc-sol">💡 Solution: {iss["solution"]}</div></div>',
                            unsafe_allow_html=True,
                        )
                    with c_btn:
                        st.write("")
                        if st.button("✅ Apply Fix", key=f"fix_{idx}_{iss['id']}", use_container_width=True):
                            ok, msg = apply_conversion_action_fix(selected_account["customer_id"], iss["resource_name"], iss["fix_type"])
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)

            st.divider()
            if actions:
                ca_df = pd.DataFrame(actions)[["name", "category", "primary", "counting", "type"]]
                ca_df["Conv (Selected Range)"] = ca_df["name"].map(lambda n: perf_map.get(n, 0.0))
                st.dataframe(ca_df, use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"Tracking Health Error: {e}")

# ==================== TAB 4: QUALITY, AD COPY & LP ====================
with t_quality:
    if not selected_account["customer_id"]:
        st.info("Sidebar se client account select karo.")
    else:
        try:
            cp_df = fetch_conv_action_perf(selected_account["customer_id"], str(start_date), str(end_date))
            if not cp_df.empty:
                st.markdown("### 🎯 Conversion Action Mix")
                st.plotly_chart(px.pie(cp_df, names="Conversion Action", values="All Conv", hole=0.45, title="Conversions Breakdown"), use_container_width=True)
                st.dataframe(cp_df, use_container_width=True, hide_index=True)
                st.divider()

            st.markdown("### ⭐ Keyword Quality Score & Landing Page Experience")
            qs_df = fetch_quality_scores(selected_account["customer_id"])
            if not qs_df.empty:
                st.dataframe(qs_df.sort_values("QS (1-10)"), use_container_width=True, hide_index=True)
                low_qs = qs_df[(qs_df["QS (1-10)"] <= 6) | (qs_df["Landing Page Exp"] == "BELOW_AVERAGE") | (qs_df["Ad Relevance"] == "BELOW_AVERAGE")].head(15)
                if not low_qs.empty:
                    if st.button("🚀 Generate Ad Copy & LP Relevancy Action Plan", type="primary"):
                        with st.spinner("Gemini AI naye headlines, descriptions aur LP fixes bana raha hai..."):
                            gemini_client = genai.Client(api_key=get_secret("GEMINI_API_KEY"))
                            fixer_prompt = (
                                f"Account: {selected_account['name']} ({curr_code})\n"
                                f"Low QS Keywords:\n{low_qs.to_string(index=False)}\n\n"
                                "Hinglish mein actionable plan do:\n"
                                "1. Ad Quality improve karne ke liye 5 RSA Headlines (<30 chars) aur 3 Descriptions (<90 chars).\n"
                                "2. Landing Page relevancy badhane ke exact actions (H1 match, CTA, Trust signals, Speed)."
                            )
                            res = gemini_client.models.generate_content(
                                model="gemini-3.5-flash-lite",
                                contents=fixer_prompt,
                                config=types.GenerateContentConfig(temperature=0.3),
                            )
                            st.markdown(res.text)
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
            st.markdown(f"### 🚀 Search Terms Jinhe Keywords Mein Add Karna Chahiye ({start_date} to {end_date})")
            win_df = fetch_winning_search_terms(selected_account["customer_id"], str(start_date), str(end_date))
            if win_df.empty:
                st.info("Is date range mein converting search terms nahi mile.")
            else:
                st.dataframe(win_df, use_container_width=True, hide_index=True)
                st.download_button(
                    "📥 Download Keywords to Add (CSV)",
                    win_df.to_csv(index=False),
                    f"{selected_account['name'].replace(' ', '_')}_add_keywords.csv",
                    "text/csv",
                )

            st.divider()
            st.markdown(f"### 🚫 0-Conversion Search Terms (Negative Candidates) ({start_date} to {end_date})")
            w_df = fetch_wasted_search_terms(selected_account["customer_id"], str(start_date), str(end_date))
            if w_df.empty:
                st.success("✅ Is date range mein koi 0-conversion spending search term nahi mila!")
            else:
                st.error(f"🚨 **Total Wasted Spend (Top 100 0-Conv Terms):** {curr_sym}{w_df['Spend'].sum():,.2f}")
                st.dataframe(w_df, use_container_width=True, hide_index=True)
                st.download_button(
                    "📥 Download 0-Conv Search Terms (CSV)",
                    w_df.to_csv(index=False),
                    f"{selected_account['name'].replace(' ', '_')}_waste.csv",
                    "text/csv",
                )
        except Exception as e:
            st.error(f"Waste Tab Error: {e}")

# ==================== TAB 6: AI ANALYST CHAT ====================
with t_chat:
    try:
        gemini_client = genai.Client(api_key=get_secret("GEMINI_API_KEY"))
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
                quick_prompt = f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke converting search terms nikaalo jinhe keyword mein add karna chahiye."
        with q3:
            if st.button("✨ Ad Copy & LP Audit", use_container_width=True):
                quick_prompt = f"{selected_account['name']} ({selected_account['customer_id']}) ke low QS/CVR keywords check karo. Ad copy aur Landing Page relevancy improve karne ke exact actions batao."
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
                    response = gemini_client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=gemini_contents,
                        config=types.GenerateContentConfig(
                            system_instruction=SYSTEM_PROMPT,
                            tools=[list_mcc_accounts, run_gaql_query],
                            temperature=0.0,
                        ),
                    )
                    answer = response.text or "Response khaali aaya, please dobara try karein."
                    st.markdown(answer)
                    st.session_state.messages.append({"role": "assistant", "content": answer})

        if "last_csv_data" in st.session_state:
            st.download_button(
                "📥 Download Last Raw GAQL Data (CSV)",
                st.session_state["last_csv_data"],
                f"{selected_account['name'].replace(' ', '_')}_gaql.csv",
                "text/csv",
            )
    except Exception as e:
        st.error(f"AI Chat Error: {e}")
