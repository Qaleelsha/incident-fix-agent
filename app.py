import difflib
import os

import requests
import streamlit as st

st.set_page_config(page_title="Incident Fix Agent", page_icon="🛠️", layout="wide")

BROKEN_CODE_PATH = "broken_lambda/lambda_function.py"
SEVERITY_COLORS = {"low": "green", "medium": "orange", "high": "red"}

st.title("Incident Fix Agent")
st.caption(
    "Reads CloudWatch logs from a failing Lambda, asks Gemini for the root cause, "
    "and proposes a fix."
)

with st.sidebar:
    agent_url = st.text_input("Agent URL", value=os.environ.get("AGENT_URL", ""))
    st.markdown("Watching: `orders-processor`")
    st.markdown("Model: Google Gemini API")

if st.button("Diagnose latest failure", type="primary"):
    if not agent_url:
        st.error("Paste the agent URL in the sidebar first.")
        st.stop()
    with st.spinner("Pulling logs and asking Gemini..."):
        try:
            response = requests.post(agent_url, json={}, timeout=60)
            response.raise_for_status()
            st.session_state["result"] = response.json()
        except Exception as error:
            st.error(f"Agent call failed: {error}")
            st.stop()

result = st.session_state.get("result")

if result:
    if result.get("status") == "no errors found":
        st.success("No errors in the last hour.")
    else:
        severity = result["severity"].lower()
        color = SEVERITY_COLORS.get(severity, "gray")
        st.markdown(f"### Severity: :{color}[{severity.upper()}]")

        st.subheader("Root cause")
        st.write(result["root_cause"])

        st.subheader("Fix steps")
        for number, step in enumerate(result["fix_steps"], start=1):
            st.markdown(f"{number}. {step}")

        code_tab, diff_tab = st.tabs(["Corrected code", "Diff vs. deployed"])
        with code_tab:
            st.code(result["corrected_code"], language="python")
        with diff_tab:
            if os.path.exists(BROKEN_CODE_PATH):
                with open(BROKEN_CODE_PATH) as original_file:
                    original = original_file.read()
                diff = difflib.unified_diff(
                    original.splitlines(),
                    result["corrected_code"].splitlines(),
                    fromfile="deployed",
                    tofile="suggested",
                    lineterm="",
                )
                st.code("\n".join(diff), language="diff")
            else:
                st.info("Run the app from the repo root to see the diff.")
