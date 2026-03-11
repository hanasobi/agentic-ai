"""
dashboard.py -- Streamlit dashboard for LangSmith run data

Loads runs from LangSmith and displays:
  - Metrics: runs, error rate, latency, estimated cost
  - Token usage (input / output)
  - Latency chart per run
  - Runs table with status filter
  - Comparison: successful vs. failed runs

Start:
  streamlit run dashboard.py

Block: Phase 4, Block 4.1 -- Observability & Tracing
"""

import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from langsmith import Client

load_dotenv()

PROJECT_NAME = os.getenv("LANGSMITH_PROJECT", "block-4-1-observability")

# Estimated cost for Claude Haiku (USD per 1M tokens)
INPUT_COST_PER_1M = 0.80
OUTPUT_COST_PER_1M = 4.00


# =============================================================================
# Load data
# =============================================================================

def fetch_runs(project: str) -> list:
    """Load all top-level chain runs from LangSmith."""
    client = Client()
    # run_type="chain" = graph runs (not the individual LLM sub-calls)
    return list(client.list_runs(project_name=project, run_type="chain", limit=100))


def runs_to_dataframe(runs: list) -> pd.DataFrame:
    """Convert LangSmith run objects into a DataFrame."""
    rows = []
    for r in runs:
        latency = None
        if r.end_time and r.start_time:
            latency = (r.end_time - r.start_time).total_seconds()

        input_tok = getattr(r, "prompt_tokens", None) or 0
        output_tok = getattr(r, "completion_tokens", None) or 0
        cost = (input_tok * INPUT_COST_PER_1M + output_tok * OUTPUT_COST_PER_1M) / 1_000_000

        meta = r.metadata or {}
        rows.append({
            "name": r.name or r.id,
            "status": "FEHLER" if r.error else "OK",
            "latency_s": round(latency, 2) if latency else None,
            "input_tokens": input_tok,
            "output_tokens": output_tok,
            "cost_usd": round(cost, 5),
            "expected_category": meta.get("expected_category", ""),
            "test_id": meta.get("test_id", ""),
            "tags": ", ".join(r.tags or []),
            "start": r.start_time,
        })
    return pd.DataFrame(rows)


# =============================================================================
# UI
# =============================================================================

st.set_page_config(page_title="Agent Observability", page_icon="🔭", layout="wide")
st.title("Agent Observability Dashboard")
st.caption(f"LangSmith-Projekt: `{PROJECT_NAME}`")

if st.button("Daten laden / aktualisieren", type="primary"):
    with st.spinner("Lade Runs aus LangSmith..."):
        st.session_state["runs"] = fetch_runs(PROJECT_NAME)

if "runs" not in st.session_state:
    st.info("Klicke auf 'Daten laden', um die LangSmith-Runs abzurufen.")
    st.stop()

runs = st.session_state["runs"]
df = runs_to_dataframe(runs)

if df.empty:
    st.warning("Keine Runs gefunden. Wurde `python main.py` bereits ausgefuehrt?")
    st.stop()

# --- Metrics ---
st.subheader("Kennzahlen")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Runs gesamt", len(df))
c2.metric("Fehlerrate", f"{(df['status'] == 'FEHLER').mean() * 100:.0f}%")
c3.metric("Ø Latenz", f"{df['latency_s'].mean():.1f}s" if df["latency_s"].notna().any() else "—")
c4.metric("Input-Tokens", f"{df['input_tokens'].sum():,}")
c5.metric("Geschätzte Kosten", f"${df['cost_usd'].sum():.4f}")

st.divider()

# --- Latency chart ---
if df["latency_s"].notna().any():
    st.subheader("Latenz pro Run (Sekunden)")
    chart_df = (
        df[df["latency_s"].notna()]
        .sort_values("start")
        .set_index("name")["latency_s"]
    )
    st.bar_chart(chart_df)

st.divider()

# --- Runs table ---
st.subheader("Runs")
col_filter, col_tag = st.columns(2)
status_filter = col_filter.selectbox("Status", ["Alle", "OK", "FEHLER"])
tag_filter = col_tag.text_input("Tag-Filter (leer = alle)", placeholder="z.B. oom")

filtered = df.copy()
if status_filter != "Alle":
    filtered = filtered[filtered["status"] == status_filter]
if tag_filter:
    filtered = filtered[filtered["tags"].str.contains(tag_filter, na=False)]

st.dataframe(
    filtered[[
        "name", "status", "latency_s",
        "input_tokens", "output_tokens", "cost_usd",
        "expected_category", "tags",
    ]].sort_values("name"),
    use_container_width=True,
)

st.divider()

# --- Comparison OK vs. ERROR ---
st.subheader("Vergleich: OK vs. FEHLER")
compare = (
    df.groupby("status")[["latency_s", "input_tokens", "output_tokens", "cost_usd"]]
    .mean()
    .round(3)
)
st.dataframe(compare, use_container_width=True)
