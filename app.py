import os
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
        "login_customer_id": os.environ["GOOGLE_ADS_LOGIN_CUSTOMER_ID"], # MCC ID bina dashes ke
        "use_proto_plus": True,
    }
    return GoogleAdsClient.load_from_dict(config)

# Tool 1: List all child accounts under MCC
def list_mcc_accounts() -> str:
    """Returns all client accounts linked under the Recharge Trendd setter MCC."""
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
    """
    rows = []
    for batch in ga_service.search_stream(customer_id=login_id, query=query):
        for row in batch.results:
            cc = row.customer_client
            rows.append({
                "customer_id": str(cc.id),
                "name": cc.descriptive_name,
                "status": cc.status.name,
            })
    return pd.DataFrame(rows).to_json(orient="records")

# Tool 2: Run GAQL query on any specific account
def run_gaql_query(customer_id: str, query: str) -> str:
    """Executes a GAQL query on a specific Google Ads customer_id (digits only) and returns JSON rows."""
    clean_id = customer_id.replace("-", "").strip()
    client = get_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    try:
        results = []
        for batch in ga_service.search_stream(customer_id=clean_id, query=query):
            for row in batch.results:
                results.append(str(row))
        return "\n".join(results[:200]) if results else "No data found for this query."
    except Exception as e:
        return f"GAQL Error: {str(e)}"

# Initialize Gemini Client
gemini_client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

SYSTEM_PROMPT = """
You are a senior Performance Marketing Analyst for Recharge Trendd setter.
You have access to two tools:
1. list_mcc_accounts: to discover child account IDs and names under the MCC.
2. run_gaql_query: to run Google Ads Query Language (GAQL) queries for spend, clicks, impressions, conversions, search terms, keywords, etc.

Always convert cost_micros by dividing by 1,000,000 to show actual currency amounts.
Respond concisely in Hinglish with clean Markdown tables and actionable optimization insights.
"""

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("e.g., Avana ka last 30 days ka spend, conversions aur top search terms batao"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Google Ads data fetch aur analyze ho raha hai..."):
            response = gemini_client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    tools=[list_mcc_accounts, run_gaql_query],
                    temperature=0.2,
                ),
            )
            answer = response.text
            st.markdown(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})
