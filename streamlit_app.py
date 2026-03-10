"""
streamlit_app.py — Chat UI for the AcmeCo Customer Service Agent.

Usage:
  streamlit run streamlit_app.py

Configure your API endpoint via the sidebar or .env file:
  AGENT_API_URL=https://<api-id>.execute-api.us-east-2.amazonaws.com/prod/chat
"""

import os
import uuid
import json
import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

DEFAULT_API_URL = os.getenv("AGENT_API_URL", "")

st.set_page_config(
    page_title="AcmeCo Customer Service",
    page_icon="🛒",
    layout="centered",
)

# --- Sidebar ---
with st.sidebar:
    st.title("Settings")
    api_url = st.text_input(
        "API Gateway URL",
        value=DEFAULT_API_URL,
        placeholder="https://<api-id>.execute-api.<region>.amazonaws.com/prod/chat",
    )
    if st.button("New Conversation"):
        st.session_state.messages = []
        st.session_state.session_id = str(uuid.uuid4())
        st.rerun()

    st.divider()
    st.caption("Session ID")
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    st.code(st.session_state.session_id, language=None)

    st.divider()
    st.markdown(
        "**Sample prompts:**\n"
        "- What products do you have?\n"
        "- Status of order ORD-1001?\n"
        "- I want to return order ORD-1003\n"
        "- What's your return policy?\n"
        "- Any active promotions?"
    )

# --- Main Chat ---
st.title("AcmeCo Customer Service")
st.caption("Powered by AWS Bedrock AgentCore + Claude")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Ask Aria anything..."):
    if not api_url:
        st.error("Please enter your API Gateway URL in the sidebar.")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Aria is thinking..."):
            try:
                resp = requests.post(
                    api_url,
                    json={
                        "prompt": prompt,
                        "session_id": st.session_state.session_id,
                    },
                    timeout=90,
                )
                resp.raise_for_status()
                data = resp.json()

                if isinstance(data.get("body"), str):
                    data = json.loads(data["body"])

                answer = data.get("result", data.get("error", "No response received."))
            except requests.exceptions.Timeout:
                answer = "Request timed out. The agent may be cold-starting — please try again."
            except requests.exceptions.ConnectionError:
                answer = "Could not connect to the API. Please check the URL in the sidebar."
            except Exception as e:
                answer = f"Error: {e}"

        st.markdown(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})
