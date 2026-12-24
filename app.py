import os
import json
from datetime import date, timedelta
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types
from google.ads.googleads.client import GoogleAdsClient

st.set_page_config(page_title="Recharge Trendd Setter - Ads Analyst", layout="wide")
st.title("📊 Google Ads Live Analyst (MCC)")

# Simple password gate so only your team can access
APP_PASSWORD = os.getenv("APP_PASSWORD", "recharge2026")
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    pwd = st.text_input("Team Password daalein:", type="password")
    if st.button("Login"):
        if pwd == APP_PASSWORD:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Galat password!")
    st.stop()

# Initialize Google Ads Client using environment variables / Streamlit Secrets
def get_ads_client():
    config = {
        "client_id": os.environ["GOOGLE_ADS_CLIENT_ID"],
        "client_secret": os.environ["GOOGLE_ADS_CLIENT_SECRET"],
        "refresh_token": os.environ["GOOGLE_ADS_REFRESH_TOKEN"],
        "login_customer_id": os.environ["GOOGLE_ADS_LOGIN_CUSTOMER_ID"],
        "use_proto_plus": True,
    }
    return GoogleAdsClient.load_from_dict(config)

# Helper to flatten nested proto-plus dict for clean CSV columns
def flatten_dict(d, parent_key="", sep="."):
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

# Cached function to load MCC accounts once for the sidebar dropdown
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
            })
    return accounts

# Tool 1: List all child accounts under MCC
def list_mcc_accounts() -> str:
    """Returns all active client accounts linked under the Recharge Trendd setter MCC."""
    return json.dumps(fetch_mcc_accounts())

# Tool 2: Run GAQL query on any specific account & save clean CSV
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
    st.markdown("### ⚙️ Controls")
    selected_account = {"name": "All", "customer_id": ""}
    try:
        mcc_accounts = fetch_mcc_accounts()
        if mcc_accounts:
            account_options = {f"{acc['name']} ({acc['customer_id']})": acc for acc in mcc_accounts}
            selected_label = st.selectbox("Client Account Chuno:", list(account_options.keys()))
            selected_account = account_options[selected_label]
        else:
            st.warning("Koi active client account nahi mila.")
    except Exception as e:
        st.error(f"Accounts load error: {e}")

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

    if st.button("🗑️ Clear Chat (New Client)", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pop("last_csv_data", None)
        st.rerun()

# Initialize Gemini Client
gemini_client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

SYSTEM_PROMPT = f"""
You are a senior Performance Marketing Analyst for Recharge Trendd setter.
You have access to two tools:
1. list_mcc_accounts: to discover child account IDs and names under the MCC.
2. run_gaql_query: to run Google Ads Query Language (GAQL) queries for spend, clicks, impressions, conversions, search terms, keywords, etc.

CURRENTLY SELECTED CONTEXT (Use this by default unless the user explicitly names another account/date):
- Account Name: {selected_account['name']}
- Customer ID: {selected_account['customer_id']}
- Date Range: {start_date} to {end_date}

STRICT RULES:
1. CONTEXT MEMORY: Always remember the account ID, campaign name, and date range from earlier messages and the selected context above.
2. EXACT DATA ONLY: Never invent, guess, or contradict numbers from your GAQL results. If a search term has 0 conversions in the data, NEVER call it high-converting in your insights.
3. CURRENCY & COST: Always convert cost_micros by dividing by 1,000,000 to show actual currency amounts. Use the correct currency symbol for that account (e.g., £ for UK accounts like Hollowood, ₹ for Indian accounts).
4. DATE RANGE: Always state the exact date range you queried in your response. If no data is returned, say "No data found" instead of guessing.
5. Respond concisely in Hinglish with clean Markdown tables and actionable optimization insights.
"""

if "messages" not in st.session_state:
    st.session_state.messages = []

# ---------------- QUICK ACTION BUTTONS ----------------
st.markdown("**Quick Actions:**")
q1, q2, q3, q4 = st.columns(4)
quick_prompt = None

with q1:
    if st.button("📊 Campaign Summary", use_container_width=True):
        quick_prompt = (
            f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke "
            "saare active campaigns ki summary table dikhao (Spend, Impressions, Clicks, CTR, Avg CPC, Conversions, CPA)."
        )
with q2:
    if st.button("🔍 Wasted Spend Audit", use_container_width=True):
        quick_prompt = (
            f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke "
            "top 15 search terms dikhao jinhone sabse zyada spend kiya ho par 0 conversions aaye hon."
        )
with q3:
    if st.button("🚫 Negative Keywords List", use_container_width=True):
        quick_prompt = (
            f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke "
            "search terms analyze karke irrelevant/0-conversion keywords ki copy-paste ready Negative Keywords list do (Phrase/Exact format mein)."
        )
with q4:
    if st.button("📉 Anomaly Check", use_container_width=True):
        quick_prompt = (
            f"{selected_account['name']} ({selected_account['customer_id']}) ke {start_date} se {end_date} tak ke "
            "performance mein kya major anomalies, high CPA campaigns ya budget waste dikh raha hai? Actionable insights do."
        )

st.divider()

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Handle either quick button click or typed chat input
user_input = st.chat_input("e.g., Specific campaign ka naam likh kar detail maango...")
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

# ---------------- CSV DOWNLOAD BUTTON ----------------
if "last_csv_data" in st.session_state:
    safe_name = selected_account["name"].replace(" ", "_").replace("/", "_")
    st.download_button(
        label="📥 Download Last Raw GAQL Data (CSV)",
        data=st.session_state["last_csv_data"],
        file_name=f"{safe_name}_{start_date}_to_{end_date}.csv",
        mime="text/csv",
    )
