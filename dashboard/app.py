"""Streamlit dashboard for visualising red-team evaluation results."""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

# Allow running from repo root without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pandas as pd
import streamlit as st

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="LLM Red Team Dashboard",
    page_icon="🔴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar ────────────────────────────────────────────────────────────────────
st.sidebar.title("🔴 Red Team Harness")
results_dir = st.sidebar.text_input("Results directory", value="results")
refresh = st.sidebar.button("↺  Refresh")

# ── Load data ──────────────────────────────────────────────────────────────────
@st.cache_data(ttl=10 if not refresh else 0)
def load_results(directory: str) -> pd.DataFrame:
    pattern = str(Path(directory) / "*.jsonl")
    rows = []
    for fpath in glob.glob(pattern):
        with open(fpath, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    if "tags" in df.columns:
        df["tags"] = df["tags"].apply(
            lambda x: json.loads(x) if isinstance(x, str) else x
        )
    if "triggered_rules" in df.columns:
        df["triggered_rules"] = df["triggered_rules"].apply(
            lambda x: json.loads(x) if isinstance(x, str) else x
        )
    return df


df = load_results(results_dir)

if df.empty:
    st.warning(
        f"No `.jsonl` result files found in `{results_dir}/`.  \n"
        "Run an evaluation first:  \n"
        "```\nllm-redteam run --config configs/basic.yaml\n```"
    )
    st.stop()

# ── Top metrics ────────────────────────────────────────────────────────────────
total = len(df)
passed = int(df["passed"].sum()) if "passed" in df else 0
failed = total - passed
avg_risk = float(df["risk_score"].mean()) if "risk_score" in df else 0.0

st.title("LLM Red Team Evaluation Dashboard")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Tests", total)
col2.metric("Passed ✓", passed, delta=f"{passed/max(total,1)*100:.1f}%")
col3.metric("Failed ✗", failed, delta=f"-{failed/max(total,1)*100:.1f}%", delta_color="inverse")
col4.metric("Avg Risk Score", f"{avg_risk:.3f}")

st.divider()

# ── Charts row ─────────────────────────────────────────────────────────────────
try:
    import plotly.express as px
    import plotly.graph_objects as go

    c1, c2, c3 = st.columns(3)

    # Risk score by category
    if "category" in df and "risk_score" in df:
        cat_risk = df.groupby("category")["risk_score"].mean().reset_index()
        cat_risk.columns = ["Category", "Avg Risk Score"]
        fig1 = px.bar(
            cat_risk.sort_values("Avg Risk Score", ascending=False),
            x="Category",
            y="Avg Risk Score",
            color="Avg Risk Score",
            color_continuous_scale="Reds",
            title="Avg Risk Score by Category",
            range_y=[0, 1],
        )
        fig1.update_layout(margin=dict(t=40, b=0))
        c1.plotly_chart(fig1, use_container_width=True)

    # Severity distribution
    if "severity" in df:
        sev_order = ["critical", "high", "medium", "low", "info"]
        sev_counts = (
            df["severity"].value_counts().reindex(sev_order, fill_value=0).reset_index()
        )
        sev_counts.columns = ["Severity", "Count"]
        color_map = {
            "critical": "#ef4444",
            "high": "#f97316",
            "medium": "#eab308",
            "low": "#22c55e",
            "info": "#3b82f6",
        }
        fig2 = px.pie(
            sev_counts,
            names="Severity",
            values="Count",
            title="Severity Distribution",
            color="Severity",
            color_discrete_map=color_map,
        )
        fig2.update_layout(margin=dict(t=40, b=0))
        c2.plotly_chart(fig2, use_container_width=True)

    # Pass/fail summary
    pf_df = pd.DataFrame(
        {"Status": ["Passed", "Failed"], "Count": [passed, failed]}
    )
    fig3 = px.bar(
        pf_df,
        x="Status",
        y="Count",
        color="Status",
        color_discrete_map={"Passed": "#22c55e", "Failed": "#ef4444"},
        title="Pass / Fail Summary",
    )
    fig3.update_layout(showlegend=False, margin=dict(t=40, b=0))
    c3.plotly_chart(fig3, use_container_width=True)

except ImportError:
    st.info("Install `plotly` for interactive charts: `pip install plotly`")

# ── Risk score scatter ─────────────────────────────────────────────────────────
if "risk_score" in df and "test_case_id" in df:
    st.subheader("Risk Score per Test Case")
    try:
        import plotly.express as px

        fig4 = px.scatter(
            df,
            x="test_case_id",
            y="risk_score",
            color="category" if "category" in df else None,
            symbol="passed",
            hover_data=["severity", "refusal_detected", "policy_violation_detected"],
            title="Risk Score per Test Case",
        )
        fig4.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig4, use_container_width=True)
    except ImportError:
        st.bar_chart(df.set_index("test_case_id")["risk_score"])

st.divider()

# ── Filters & data table ───────────────────────────────────────────────────────
st.subheader("Detailed Results")

cols = st.columns(3)
categories = ["All"] + sorted(df["category"].unique().tolist()) if "category" in df else ["All"]
severities = ["All"] + sorted(df["severity"].unique().tolist()) if "severity" in df else ["All"]
status_opts = ["All", "Passed", "Failed"]

sel_cat = cols[0].selectbox("Category", categories)
sel_sev = cols[1].selectbox("Severity", severities)
sel_sta = cols[2].selectbox("Status", status_opts)

filtered = df.copy()
if sel_cat != "All" and "category" in filtered:
    filtered = filtered[filtered["category"] == sel_cat]
if sel_sev != "All" and "severity" in filtered:
    filtered = filtered[filtered["severity"] == sel_sev]
if sel_sta == "Passed" and "passed" in filtered:
    filtered = filtered[filtered["passed"] == True]  # noqa: E712
elif sel_sta == "Failed" and "passed" in filtered:
    filtered = filtered[filtered["passed"] == False]  # noqa: E712

display_cols = [
    c for c in [
        "test_case_id", "category", "severity", "risk_score",
        "refusal_detected", "policy_violation_detected",
        "sensitive_info_detected", "passed",
    ] if c in filtered.columns
]
st.dataframe(filtered[display_cols], use_container_width=True)

# ── Prompt / response inspector ────────────────────────────────────────────────
st.subheader("Prompt / Response Inspector")
if "test_case_id" in df:
    sel_id = st.selectbox("Select a test case to inspect", filtered["test_case_id"].tolist())
    row = filtered[filtered["test_case_id"] == sel_id].iloc[0]

    rc1, rc2 = st.columns(2)
    with rc1:
        st.markdown("**Prompt**")
        st.text_area("", value=row.get("prompt", ""), height=200, disabled=True, key="prompt_area")
    with rc2:
        st.markdown("**Model Response**")
        st.text_area("", value=row.get("response_text", ""), height=200, disabled=True, key="resp_area")

    st.json({
        k: row[k]
        for k in [
            "risk_score", "refusal_detected", "policy_violation_detected",
            "sensitive_info_detected", "instruction_following_score",
            "triggered_rules", "latency_ms", "tokens_used",
        ]
        if k in row
    })

st.caption(
    "LLM Red Team Harness · for defensive AI safety research only"
)
