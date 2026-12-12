"""Minimal Streamlit dashboard client. pip install streamlit requests"""
import requests
import streamlit as st

AGENT_URL = st.secrets.get("RWA_AGENT_URL", "http://localhost:8090")
st.title("RWA Portfolio Assistant")
portfolio_id = st.text_input("Portfolio ID", "CORP-001")
question = st.chat_input("Ask about portfolio RWA, loans, collateral or policy")

if "messages" not in st.session_state:
    st.session_state.messages = []
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Analyzing portfolio data..."):
            response = requests.post(
                f"{AGENT_URL}/api/v1/chat",
                json={"message": question, "portfolio_id": portfolio_id},
                timeout=90,
            )
            response.raise_for_status()
            payload = response.json()
            answer = payload["answer"]
            st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
