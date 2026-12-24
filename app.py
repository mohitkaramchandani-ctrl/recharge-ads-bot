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

# ---------------- CLEAN SAFE CSS ----------------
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
def fetch_device_breakdown(customer_id: str, start_str: str, end_str: str):
    clean_id = customer_id.replace("-", "").strip()
    if not clean_id.isdigit():
        return pd.DataFrame()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    query = f"""
        SELECT
            segments.device,
            metrics.cost_micros,
            metrics.clicks,
            metrics.conversions
        FROM customer
        WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    """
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

# ---------------- AUTO-FIX MUTATION ----------------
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

# ---------------- 5 MODULAR TABS ----------------
t_overview, t_health, t_quality, t_waste, t_chat = st.tabs([
    "📊 Overview",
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
                df = fetch_campaign_metrics(selected_account["customer_id"], str(start_date), str(end_date))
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
                            height=400,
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
                    fig_eff.update_layout(height=400, margin=dict(l=10, r=10, t=40, b=10))
                    st.plotly_chart(fig_eff, use_container_width=True)

                st.markdown(f"### 📋 Campaigns Breakdown ({start_date} to {end_date})")
                search_q = st.text_input("Campaign search karein:", placeholder="e.g., Earwax, Fat Freezing, Melasma...")
                display_df = df[df["Campaign"].str.contains(search_q, case=False, na=False)] if search_q else df
                st.dataframe(display_df, use_container_width=True, hide_index=True)

                st.download_button(
                    label="📥 Download Campaign Table (CSV)",
                    data=display_df.to_csv(index=False),
                    file_name=f"{selected_account['name'].replace(' ', '_')}_campaigns_{start_date}_to_{end_date}.csv",
                    mime="text/csv",
                )
        except Exception as e:
            st.error(f"Overview Error: {e}")

# ==================== TAB 2: TRACKING HEALTH & AUTO-FIX ====================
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

# ==================== TAB 3: QUALITY, AD COPY & LP ====================
with t_quality:
    if not selected_account["customer_id"]:
        st.info("Sidebar se client account select karo.")
    else:
        try:
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown("### 📱 Device Breakdown")
                dev_df = fetch_device_breakdown(selected_account["customer_id"], str(start_date), str(end_date))
                if not dev_df.empty:
                    st.plotly_chart(px.bar(dev_df, x="Device", y="Spend", color="Conversions", text_auto=True, title=f"Spend ({curr_code}) by Device"), use_container_width=True)
                    st.dataframe(dev_df, use_container_width=True, hide_index=True)
                else:
                    st.info("Device data available nahi hai.")
            with col_b:
                st.markdown("### 🎯 Conversion Action Mix")
                cp_df = fetch_conv_action_perf(selected_account["customer_id"], str(start_date), str(end_date))
                if not cp_df.empty:
                    st.plotly_chart(px.pie(cp_df, names="Conversion Action", values="All Conv", hole=0.45, title="Conversions Breakdown"), use_container_width=True)
                    st.dataframe(cp_df, use_container_width=True, hide_index=True)
                else:
                    st.info("Conversion breakdown data available nahi hai.")

            st.divider()
            st.markdown("### ⭐ Keyword Quality Score & Landing Page Experience")
            qs_df = fetch_quality_scores(selected_account["customer_id"])
            if not qs_df.empty:
                st.dataframe(qs_df.sort_values("QS (1-10)"), use_container_width=True, hide_index=True)
                low_qs = qs_df[(qs_df["QS (1-10)"] <= 6) | (qs_df["Landing Page Exp"] == "BELOW_AVERAGE") | (qs_df["Ad Relevance"] == "BELOW_AVERAGE")].head(15)
                if not low_qs.empty:
                    if st.button("🚀 Generate Ad Copy & LP Relevancy Action Plan", type="primary"):
                        with st.spinner("Gemini AI naye headlines, descriptions aur LP fixes bana raha hai..."):
                            api_key = get_secret("GEMINI_API_KEY")
                            gemini_client = genai.Client(api_key=api_key)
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

# ==================== TAB 4: KEYWORDS, WASTE & NEGATIVES ====================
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

# ==================== TAB 5: AI ANALYST CHAT ====================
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

        user_input = st.chat_input("e.g., Specific campaign ka naam likh kar detail maango...")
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
