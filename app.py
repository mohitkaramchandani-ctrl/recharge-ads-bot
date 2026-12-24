import os
import json
from datetime import date, timedelta
import pandas as pd
import plotly.express as px
import streamlit as st
from google import genai
from google.genai import types
from google.ads.googleads.client import GoogleAdsClient

st.set_page_config(
    page_title="Recharge Trendd Setter - Ads Command Center",
    page_icon="📊",
    layout="wide",
)

# Clean Light-Mode styling for crisp KPI cards
st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E5E7EB;
        padding: 14px 16px;
        border-radius: 12px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
    }
    div[data-testid="stMetricLabel"] p {
        color: #6B7280 !important;
        font-weight: 600 !important;
    }
    div[data-testid="stMetricValue"] {
        color: #111827 !important;
        font-weight: 700 !important;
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
    st.title("🔐 Recharge Trendd Setter - Ads Command Center")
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
    return CURRENCY_SYMBOLS.get(code.upper(), f"{code} ")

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
            metrics.conversions_value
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
                "Conv Value": conv_val,
                "ROAS": roas,
            })
    return pd.DataFrame(rows)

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
                    row_dict = type(row).to_dict(row)
                    csv_rows.append(flatten_dict(row_dict))
                except Exception:
                    csv_rows.append({"raw_data": str(row)})

        if csv_rows:
            st.session_state["last_csv_data"] = pd.DataFrame(csv_rows).to_csv(index=False)

        return "\n".join(rows_text[:200]) if rows_text else "No data found for this query."
    except Exception as e:
        return f"GAQL Error: {str(e)}"

# ---------------- SIDEBAR CONTROLS ----------------
with st.sidebar:
    st.markdown("### ⚙️ Command Controls")
    selected_account = {"name": "All", "customer_id": "", "currency_code": "INR"}
    try:
        mcc_accounts = fetch_mcc_accounts()
        if mcc_accounts:
            account_options = {
                f"{acc['name']} ({acc['customer_id']})": acc for acc in mcc_accounts
            }
            selected_label = st.selectbox("Client Account:", list(account_options.keys()))
            selected_account = account_options[selected_label]
        else:
            st.warning("Koi active client account nahi mila.")
    except Exception as e:
        st.error(f"Accounts load error: {e}")

    curr_code = selected_account.get("currency_code", "INR")
    curr_sym = get_currency_symbol(curr_code)
    st.caption(f"Account Currency: **{curr_code}** ({curr_sym.strip()})")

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
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input("Start", today - timedelta(days=30))
        with col2:
            end_date = st.date_input("End", today)

    st.caption(f"Active Range: **{start_date}** to **{end_date}**")
    st.divider()

    if st.button("🔄 Refresh Live Data", use_container_width=True):
        fetch_campaign_metrics.clear()
        st.rerun()

    if st.button("🗑️ Clear AI Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pop("last_csv_data", None)
        st.rerun()

# ---------------- MAIN HEADER ----------------
st.title("📊 Recharge Ads Command Center")
st.caption(f"**{selected_account['name']}** (`{selected_account['customer_id']}`)  •  {start_date} to {end_date}  •  Currency: **{curr_code}**")

tab_dash, tab_chat = st.tabs(["📊 Live Interactive Dashboard", "🤖 AI Analyst Chat"])

# ==================== TAB 1: INTERACTIVE DASHBOARD ====================
with tab_dash:
    if not selected_account["customer_id"]:
        st.info("Sidebar se ek client account select karo.")
    else:
        with st.spinner("Live campaign metrics load ho rahe hain..."):
            try:
                df = fetch_campaign_metrics(
                    selected_account["customer_id"],
                    str(start_date),
                    str(end_date),
                )
            except Exception as e:
                st.error(f"Dashboard load error: {e}")
                df = pd.DataFrame()

        if df.empty:
            st.warning("Is date range mein koi impressions/spend data nahi mila.")
        else:
            # --- Top KPI Scorecards ---
            total_spend = df["Spend"].sum()
            total_impr = int(df["Impressions"].sum())
            total_clicks = int(df["Clicks"].sum())
            total_conv = df["Conversions"].sum()
            avg_ctr = (total_clicks / total_impr * 100) if total_impr > 0 else 0.0
            avg_cpa = (total_spend / total_conv) if total_conv > 0 else 0.0

            k1, k2, k3, k4, k5 = st.columns(5)
            k1.metric("Total Spend", f"{curr_sym}{total_spend:,.2f}")
            k2.metric("Clicks", f"{total_clicks:,}")
            k3.metric("Avg CTR", f"{avg_ctr:.2f}%")
            k4.metric("Conversions", f"{total_conv:,.2f}")
            k5.metric("Avg CPA", f"{curr_sym}{avg_cpa:,.2f}" if total_conv > 0 else "N/A")

            st.divider()

            # --- Interactive Plotly Charts ---
            c1, c2 = st.columns(2)
            with c1:
                top_df = df.head(10).sort_values("Spend", ascending=True)
                fig_spend = px.bar(
                    top_df,
                    x="Spend",
                    y="Campaign",
                    orientation="h",
                    color="Conversions",
                    color_continuous_scale="Teal",
                    title=f"Top 10 Campaigns: Spend ({curr_code}) vs Conversions",
                    hover_data=["Clicks", "CTR (%)", "CPA", "CVR (%)"],
                )
                fig_spend.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig_spend, use_container_width=True)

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
                    hover_data=["Spend", "Clicks", "CVR (%)"],
                    title="Efficiency Matrix: CTR (%) vs CPA (Smaller CPA = Better)",
                    color_continuous_scale="Plasma",
                )
                fig_eff.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig_eff, use_container_width=True)

            # --- Smart Performance Badges ---
            b1, b2, b3 = st.columns(3)
            with_conv = df[df["Conversions"] > 0]
            with b1:
                if not with_conv.empty:
                    best = with_conv.sort_values("CPA").iloc[0]
                    st.success(f"🏆 **Lowest CPA Winner:** {best['Campaign']}\n\nCPA: **{curr_sym}{best['CPA']:,.2f}** ({best['Conversions']:.2f} conv)")
                else:
                    st.info("🏆 Koi conversion record nahi hua.")
            with b2:
                waste = df[(df["Conversions"] == 0) & (df["Spend"] > 0)].sort_values("Spend", ascending=False)
                if not waste.empty:
                    w = waste.iloc[0]
                    st.error(f"🚨 **Top 0-Conv Spend:** {w['Campaign']}\n\nWasted: **{curr_sym}{w['Spend']:,.2f}** ({w['Clicks']} clicks)")
                else:
                    st.success("✅ Koi 0-conversion spending campaign nahi!")
            with b3:
                top_ctr = df.sort_values("CTR (%)", ascending=False).iloc[0]
                st.warning(f"⚡ **Highest CTR:** {top_ctr['Campaign']}\n\nCTR: **{top_ctr['CTR (%)']:.2f}%** | CVR: **{top_ctr['CVR (%)']:.2f}%**")

            st.divider()

            # --- Sortable & Searchable Table ---
            st.markdown("### 📋 All Active Campaigns (Sortable)")
            search_q = st.text_input("Campaign search karein:", placeholder="e.g., Earwax, Fat Freezing, Melasma...")
            display_df = df[df["Campaign"].str.contains(search_q, case=False, na=False)] if search_q else df
            st.dataframe(display_df, use_container_width=True, hide_index=True)

            st.download_button(
                label="📥 Download Campaign Dashboard (CSV)",
                data=display_df.to_csv(index=False),
                file_name=f"{selected_account['name'].replace(' ', '_')}_campaigns_{start_date}_to_{end_date}.csv",
                mime="text/csv",
            )

# ==================== TAB 2: AI ANALYST CHAT ====================
with tab_chat:
    gemini_client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    SYSTEM_PROMPT = f"""
You are a senior Performance Marketing Analyst for Recharge Trendd setter.
You have access to two tools:
1. list_mcc_accounts: to discover child account IDs and names under the MCC.
2. run_gaql_query: to run Google Ads Query Language (GAQL) queries for spend, clicks, impressions, conversions, search terms, keywords, etc.

CURRENTLY SELECTED CONTEXT (Use this by default unless the user explicitly names another account/date):
- Account Name: {selected_account['name']}
- Customer ID: {selected_account['customer_id']}
- Exact Account Currency: {curr_code} (Symbol: {curr_sym})
- Date Range: {start_date} to {end_date}

STRICT RULES:
1. EXACT CURRENCY: ALWAYS use {curr_sym} ({curr_code}) for this account. NEVER use ₹ for non-INR accounts.
2. CONTEXT MEMORY: Always remember the account ID, campaign name, and date range from earlier messages and the selected context above.
3. EXACT DATA ONLY: Never invent, guess, or contradict numbers from your GAQL results. If a search term has 0 conversions in the data, NEVER call it high-converting in your insights.
4. COST CONVERSION: Always divide cost_micros by 1,000,000.
5. Respond concisely in Hinglish with clean Markdown tables and actionable optimization insights.
"""

    if "messages" not in st.session_state:
        st.session_state.messages = []

    st.markdown("**Quick AI Actions:**")
    q1, q2, q3, q4 = st.columns(4)
    quick_prompt = None

    with q1:
        if st.button("🔍 Wasted Spend Audit", use_container_width=True):
            quick_prompt = (
                f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke "
                f"top 15 search terms dikhao jinhone sabse zyada spend ({curr_code}) kiya ho par 0 conversions aaye hon."
            )
    with q2:
        if st.button("🚫 Negative Keywords List", use_container_width=True):
            quick_prompt = (
                f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke "
                "search terms analyze karke irrelevant/0-conversion keywords ki copy-paste ready Negative Keywords list do (Phrase/Exact format mein)."
            )
    with q3:
        if st.button("📉 Deep Anomaly Check", use_container_width=True):
            quick_prompt = (
                f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke "
                "high CPA campaigns, low CVR landing page issues, aur scaling opportunities ka breakdown do."
            )
    with q4:
        if st.button("📝 Client Report (WhatsApp)", use_container_width=True):
            quick_prompt = (
                f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke "
                f"live data ({curr_code}) ke basis par ek crisp, professional English client-ready WhatsApp update likho "
                "(Highlights, What Worked, What Needs Attention, Next Steps)."
            )

    st.divider()

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_input = st.chat_input("e.g., Specific campaign ka naam likh kar search terms ya ad group detail maango...")
    active_prompt = quick_prompt or user_input

    if active_prompt:
        st.session_state.messages.append({"role": "user", "content": active_prompt})
        with st.chat_message("user"):
            st.markdown(active_prompt)

        gemini_contents = []
        for msg in st.session_state.messages:
            role = "user" if msg["role"] == "user" else "model"
            gemini_contents.append(
                types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])])
            )

        with st.chat_message("assistant"):
            with st.spinner("Google Ads data fetch aur analyze ho raha hai..."):
                try:
                    response = gemini_client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=gemini_contents,
                        config=types.GenerateContentConfig(
                            system_instruction=SYSTEM_PROMPT,
                            tools=[list_mcc_accounts, run_gaql_query],
                            temperature=0.0,
                        ),
                    )
                    answer = response.text or "Response khaali aaya, please query dobara try karein."
                except Exception as e:
                    answer = f"⚠️ Error aa gaya: `{str(e)}`"

                st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})

    if "last_csv_data" in st.session_state:
        safe_name = selected_account["name"].replace(" ", "_").replace("/", "_")
        st.download_button(
            label="📥 Download Last Raw GAQL Data (CSV)",
            data=st.session_state["last_csv_data"],
            file_name=f"{safe_name}_gaql_{start_date}_to_{end_date}.csv",
            mime="text/csv",
        )
