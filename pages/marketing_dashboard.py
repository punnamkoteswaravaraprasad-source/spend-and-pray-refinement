from datetime import date
from textwrap import wrap
from pathlib import Path
import posixpath
import re
import zipfile
import xml.etree.ElementTree as ET

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from attribution_engine import calculate_kpis
from collections import Counter
from campaign_catalog import ALL_CAMPAIGNS, APP_GENERATED, HISTORICAL, campaign_group
from live_data import load_new_orders, load_app_campaigns
from dashboard_charts import revenue_chart
from reporting import amount
from workspace_ui import (
    workspace_header, apply_workspace, chart_style, show_chart,
    RED, BLUE, GREEN, MUTED, CHANNEL_COLORS, metric_tile, progress_panel,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_FILE = BASE_DIR / "data" / "Spend_and_Pray_Dataset_2_2026_REALISTIC_FINAL.xlsx"
KNOWN_SOURCE_CONFIDENCE = {"Verified Campaign", "Self-Reported Source"}
SURVEY_SOURCE_GROUPS = {
    "Instagram": "Paid Social",
    "Facebook": "Paid Social",
    "Organic Social": "Organic Social",
    "Influencer": "Influencer",
    "Farmers Market": "Farmers Market",
    "Word of Mouth": "Word of Mouth",
    "Direct Search": "Direct Search",
    "Other Website": "Other Website",
    "Pop-up Event": "Pop-up Event",
    "Pop-up": "Pop-up Event",
}


def _local_name(tag):
    return tag.rsplit("}", 1)[-1]


def _shared_strings(archive):
    try:
        root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    except KeyError:
        return []

    return [
        "".join(node.text or "" for node in item.iter() if _local_name(node.tag) == "t")
        for item in root.iter()
        if _local_name(item.tag) == "si"
    ]


def _worksheet_records(archive, worksheet_path, shared_strings):
    root = ET.fromstring(archive.read(worksheet_path))
    sheet_data = next(
        (node for node in root.iter() if _local_name(node.tag) == "sheetData"),
        None,
    )
    if sheet_data is None:
        return []

    rows = []
    for row in sheet_data:
        cells = {}
        for cell in row:
            if _local_name(cell.tag) != "c":
                continue
            match = re.match(r"[A-Z]+", cell.get("r", ""))
            if not match:
                continue
            column = match.group(0)
            cell_type = cell.get("t", "")
            value_node = next(
                (node for node in cell if _local_name(node.tag) == "v"),
                None,
            )

            if cell_type == "inlineStr":
                value = "".join(
                    node.text or ""
                    for node in cell.iter()
                    if _local_name(node.tag) == "t"
                )
            elif value_node is None:
                value = ""
            else:
                value = value_node.text or ""
                if cell_type == "s" and value:
                    value = shared_strings[int(value)]

            cells[column] = value
        rows.append(cells)

    if not rows:
        return []

    headers = rows[0]
    records = []
    for cells in rows[1:]:
        record = {
            headers[column]: value
            for column, value in cells.items()
            if headers.get(column)
        }
        if any(value != "" for value in record.values()):
            records.append(record)
    return records


def load_dataset(path):
    with zipfile.ZipFile(path) as archive:
        shared_strings = _shared_strings(archive)
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        relationship_targets = {
            node.get("Id"): node.get("Target")
            for node in relationships.iter()
            if _local_name(node.tag) == "Relationship"
        }

        tables = {}
        for sheet in workbook.iter():
            if _local_name(sheet.tag) != "sheet":
                continue
            name = sheet.get("name")
            if name not in {
                "FACT_ORDER",
                "FACT_ORDER_TRACKING",
                "CAMPAIGN_BUDGET_REFERENCE",
            }:
                continue

            relationship_id = sheet.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
            target = relationship_targets.get(relationship_id)
            if not target:
                raise ValueError(f"Worksheet path is missing for {name}.")
            if target.startswith("/"):
                worksheet_path = target.lstrip("/")
            else:
                worksheet_path = posixpath.normpath(posixpath.join("xl", target))
            tables[name] = _worksheet_records(archive, worksheet_path, shared_strings)

    required = {"FACT_ORDER", "FACT_ORDER_TRACKING", "CAMPAIGN_BUDGET_REFERENCE"}
    missing = required.difference(tables)
    if missing:
        raise ValueError("Required dataset sheets are missing: " + ", ".join(sorted(missing)))
    return tables


def number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def excel_date(value):
    if value in (None, ""):
        return pd.NaT
    try:
        serial = float(value)
    except (TypeError, ValueError):
        return pd.to_datetime(value, errors="coerce", utc=True)
    return pd.Timestamp("1899-12-30", tz="UTC") + pd.to_timedelta(serial, unit="D")


workspace_header(
    "Marketing Dashboard",
    "",
    "HOTVILE",
)
if st.button("Refresh dashboard data", key="refresh_marketing_dashboard"):
    st.rerun()

if not DATASET_FILE.exists():
    st.error(
        "Place Spend_and_Pray_Dataset_2_2026_REALISTIC_FINAL.xlsx "
        "in the project's data folder to load this dashboard."
    )
    st.stop()

try:
    dataset = load_dataset(DATASET_FILE)
except (OSError, KeyError, ValueError, zipfile.BadZipFile, ET.ParseError) as error:
    st.error(f"The dataset could not be loaded: {error}")
    st.stop()

tracking_by_order = {
    row.get("Order_ID", ""): row
    for row in dataset["FACT_ORDER_TRACKING"]
    if row.get("Order_ID")
}
historical_by_id = {}
for row in dataset["CAMPAIGN_BUDGET_REFERENCE"]:
    campaign_id = (row.get("Campaign_ID") or "").strip()
    if not campaign_id or campaign_id in historical_by_id:
        continue
    campaign = {
        "campaign_id": campaign_id,
        "campaign_name": row.get("Campaign_Name") or "Unnamed",
        "channel": row.get("Channel", "Unknown"),
        "budget": number(row.get("Planned_Budget")),
        "source": HISTORICAL,
    }
    campaign["campaign_group"] = campaign_group(campaign)
    historical_by_id[campaign_id] = campaign

campaigns = list(historical_by_id.values())

# Include campaigns created in the app so newly placed orders can be filtered
# and reported against their actual campaign. Existing research campaigns remain intact.
existing_campaign_ids = {row["campaign_id"] for row in campaigns}
for app_campaign in load_app_campaigns():
    app_campaign_id = (app_campaign.get("campaign_id") or "").strip()
    if not app_campaign_id or app_campaign_id in existing_campaign_ids:
        continue
    app_row = {
        "campaign_id": app_campaign_id,
        "campaign_name": app_campaign.get("campaign_name", "Unnamed"),
        "channel": app_campaign.get("channel", "Unknown"),
        "budget": number(app_campaign.get("budget")),
        "source": APP_GENERATED,
    }
    app_row["campaign_group"] = campaign_group(app_row)
    campaigns.append(app_row)
    existing_campaign_ids.add(app_campaign_id)

campaign_by_id = {row["campaign_id"]: row for row in campaigns}

results = []
for order in dataset["FACT_ORDER"]:
    order_id = order.get("Order_ID", "")
    tracking = tracking_by_order.get(order_id, {})
    status = (tracking.get("Match_Status") or "Needs Review").strip()
    campaign_id = (tracking.get("Campaign_ID") or "").strip()
    campaign = campaign_by_id.get(campaign_id, {})
    results.append(
        {
            "order_id": order_id,
            "order_date": excel_date(order.get("Order_Date")),
            "revenue": number(order.get("Net_Revenue")),
            "status": status,
            "campaign_source": campaign.get("source", HISTORICAL) if status == "Matched" else HISTORICAL,
            "campaign_id": campaign_id,
            "campaign_name": campaign.get("campaign_name", "Unattributed"),
            "campaign_group": campaign.get("campaign_group", ""),
            "channel": campaign.get("campaign_group", "Unknown"),
            "source_confidence": (tracking.get("Source_Confidence") or "Unknown").strip(),
            "survey_reported_source": (tracking.get("Survey_Reported_Source") or "").strip(),
            "survey_source_group": SURVEY_SOURCE_GROUPS.get((tracking.get("Survey_Reported_Source") or "").strip(), ""),
            "feedback_response_status": (tracking.get("Feedback_Response_Status") or "").strip(),
        }
    )

frame = pd.DataFrame(
    results,
    columns=[
        "order_id", "order_date", "revenue", "status", "campaign_id", "campaign_source",
        "campaign_name", "campaign_group", "channel", "source_confidence",
        "survey_reported_source", "survey_source_group", "feedback_response_status",
    ],
)
frame["order_date"] = pd.to_datetime(frame["order_date"], errors="coerce", utc=True)

# Append only orders created after the original demo CSV snapshot. The 1,224
# historical research orders remain the baseline and are never rewritten.
new_order_rows = load_new_orders(set(frame["order_id"].astype(str)))
for live_order in new_order_rows:
    campaign = campaign_by_id.get(live_order.get("campaign_id"))
    live_order["campaign_source"] = campaign["source"] if campaign and live_order.get("status") == "Matched" else APP_GENERATED
    if campaign:
        live_order["campaign_group"] = campaign["campaign_group"]
        live_order["channel"] = campaign["campaign_group"]
    reported_group = live_order.get("survey_source_group", "")
    if reported_group in {"Pop-up", "Pop-up Event"}:
        live_order["survey_source_group"] = "Pop-up Event"
if new_order_rows:
    live_frame = pd.DataFrame(new_order_rows)
    live_frame = live_frame.reindex(columns=frame.columns)
    live_frame["order_date"] = pd.to_datetime(live_frame["order_date"], errors="coerce", utc=True)
    frame = pd.concat([frame, live_frame], ignore_index=True)

valid_dates = frame["order_date"].dropna()
min_date, max_date = (
    (valid_dates.min().date(), valid_dates.max().date())
    if not valid_dates.empty
    else (date.today(), date.today())
)

with st.container(border=True, key="workspace_panel_marketing_dashboard_0"):
    f1, f2, f3, f4 = st.columns([1.4, 1.1, 1.4, 1.4])
    with f1:
        source = st.selectbox("Campaign Source", [ALL_CAMPAIGNS, HISTORICAL, APP_GENERATED])
    source_campaigns = [c for c in campaigns if source in (ALL_CAMPAIGNS, c["source"])]
    channel_groups = sorted({c["campaign_group"] for c in source_campaigns})
    with f2:
        selected_group = st.selectbox("Channel group", ["All channels"] + channel_groups)
    channel_campaigns = [
        c for c in source_campaigns if selected_group in ("All channels", c["campaign_group"])
    ]
    name_counts = Counter(c["campaign_name"] for c in channel_campaigns)
    campaign_options = {
        (c["campaign_name"] if name_counts[c["campaign_name"]] == 1
         else f'{c["campaign_name"]} ({c["campaign_id"]})'): c
        for c in channel_campaigns
    }
    scope = (source, selected_group)
    if st.session_state.get("_campaign_filter_group") != scope:
        st.session_state["_campaign_filter_group"] = scope
        st.session_state.pop("marketing_campaign_filter", None)
    with f3:
        selected_names = st.multiselect(
            "Campaign", sorted(campaign_options), placeholder=ALL_CAMPAIGNS,
            key="marketing_campaign_filter",
        )
    with f4:
        dates = st.date_input(
            "Order date range", value=(min_date, max_date),
            min_value=min_date, max_value=max_date,
        )

if isinstance(dates, (tuple, list)) and len(dates) != 2:
    st.info("Choose an end date to apply the range.")
    st.stop()
start, end = dates
if start > end:
    st.error("The start date must be on or before the end date.")
    st.stop()

if source != ALL_CAMPAIGNS:
    frame = frame[frame["campaign_source"].eq(source)]

date_scoped_frame = frame[
    frame["order_date"].dt.normalize().between(
        pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    )
].copy()

selected_campaigns = (
    [campaign_options[name] for name in selected_names] if selected_names else channel_campaigns
)
selected_campaign_ids = {campaign["campaign_id"] for campaign in selected_campaigns}
if selected_names:
    filtered = frame[
        (frame["status"] == "Matched")
        & frame["campaign_id"].isin(selected_campaign_ids)
    ].copy()
elif selected_group != "All channels":
    matched_group = (
        (frame["status"] == "Matched")
        & frame["campaign_group"].eq(selected_group)
    )
    source_reported_group = (
        (frame["status"] == "Unattributed")
        & frame["source_confidence"].eq("Self-Reported Source")
        & frame["survey_source_group"].eq(selected_group)
    )
    filtered = frame[matched_group | source_reported_group].copy()
else:
    filtered = frame.copy()
invalid = int(filtered["order_date"].isna().sum())
if invalid:
    st.warning(f"{invalid} order(s) have missing or invalid dates and are excluded from this date-filtered view.")
filtered = filtered[
    filtered["order_date"].dt.normalize().between(
        pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    )
]
rows = filtered.to_dict("records")
k = calculate_kpis(rows)
if selected_names:
    survey_groups = {campaign["campaign_group"] for campaign in selected_campaigns}
elif selected_group != "All channels":
    survey_groups = {selected_group}
else:
    survey_groups = None
source_only_orders = date_scoped_frame[
    (date_scoped_frame["status"] == "Unattributed")
    & (date_scoped_frame["source_confidence"] == "Self-Reported Source")
].copy()
if survey_groups is not None:
    source_only_orders = source_only_orders[
        source_only_orders["survey_source_group"].isin(survey_groups)
    ]
source_only_count = len(source_only_orders)
total_unattributed_count = int((date_scoped_frame["status"] != "Matched").sum())
unknown_order_count = max(0, total_unattributed_count - int(
    (
        (date_scoped_frame["status"] == "Unattributed")
        & (date_scoped_frame["source_confidence"] == "Self-Reported Source")
        & date_scoped_frame["survey_source_group"].ne("")
    ).sum()
))
known_source_orders = sum(
    row["source_confidence"] in KNOWN_SOURCE_CONFIDENCE
    for row in rows
)
known_source_coverage = known_source_orders / len(rows) * 100 if rows else 0
budget = sum(amount(campaign.get("budget")) for campaign in selected_campaigns)
roas = k["matched_revenue"] / budget if budget else None

with st.container(key="analytics_tiles"):
    a, b, c, d, e, f = st.columns(6)
    metric_tile(a, "Total revenue", f"${k['total_revenue']:,.2f}", "", "analytics_revenue", icon="money")
    metric_tile(b, "Orders", str(k["total_orders"]), "", "analytics_orders", icon="orders")
    metric_tile(c, "Matched orders", str(k["matched_orders"]), "", "analytics_matched", "green", "check")
    campaign_scope = bool(selected_names)
    coverage_label = "N/A" if campaign_scope else f"{k['coverage']:.1f}%"
    known_label = "N/A" if campaign_scope else f"{known_source_coverage:.1f}%"
    metric_tile(d, "Attribution coverage", coverage_label, "", "analytics_coverage", "purple", "chart")
    metric_tile(e, "Known-source coverage", known_label, "", "analytics_known_source", "green", "check")
    metric_tile(f, "Budget-Based ROAS", f"{roas:.2f}x" if roas is not None else "N/A", "", "analytics_budget_roas")
st.caption("Budget-Based ROAS divides matched revenue in the selected dates by the full planned budgets of the selected campaigns.")

matched_count = int((filtered["status"] == "Matched").sum())
evidence_rows = [
    {"Evidence": "Verified campaign matches", "Orders": matched_count},
    {"Evidence": "Self-reported source", "Orders": source_only_count},
]
if selected_group == "All channels" and not selected_names:
    evidence_rows.append({"Evidence": "Unknown source", "Orders": unknown_order_count})
evidence_frame = pd.DataFrame(evidence_rows)
with st.container(border=True, key="workspace_panel_attribution_evidence"):
    st.subheader("Attribution evidence")
    evidence_col, feedback_col = st.columns(2, gap="medium")
    with evidence_col:
        st.markdown("**Known-source coverage**")
        fig = px.bar(
            evidence_frame.sort_values("Orders"),
            x="Orders", y="Evidence", orientation="h",
            color="Evidence",
            color_discrete_map={
                "Verified campaign matches": BLUE,
                "Self-reported source": "#D9A43A",
                "Unknown source": MUTED,
            },
        )
        chart_style(fig, height=290)
        fig.update_traces(texttemplate="%{x:,}", textposition="auto")
        fig.update_xaxes(title="Orders", rangemode="tozero", automargin=True)
        fig.update_yaxes(title="", showgrid=False, automargin=True)
        fig.update_layout(showlegend=False, margin=dict(l=18, r=24, t=14, b=44))
        show_chart(fig, "attribution_evidence")
    with feedback_col:
        st.markdown("**Feedback-reported sources**")
        feedback_counts = (
            source_only_orders.loc[
                source_only_orders["survey_reported_source"].ne(""),
                "survey_reported_source",
            ]
            .value_counts()
            .rename_axis("Source")
            .reset_index(name="Orders")
        )
        if feedback_counts.empty:
            st.info("No customer feedback sources in this selection.")
        else:
            fig = px.bar(
                feedback_counts.sort_values("Orders"),
                x="Orders", y="Source", orientation="h",
                color="Orders",
                color_continuous_scale=["#DDE8D9", "#5F8F6A"],
            )
            chart_style(fig, height=max(270, 52 + 38 * len(feedback_counts)))
            fig.update_traces(texttemplate="%{x:,}", textposition="auto")
            fig.update_xaxes(title="Orders", rangemode="tozero")
            fig.update_yaxes(title="", showgrid=False, automargin=True)
            fig.update_layout(
                showlegend=False,
                coloraxis_showscale=False,
                margin=dict(l=18, r=24, t=14, b=44),
            )
            show_chart(fig, "feedback_reported_sources")

matched = filtered[filtered["status"] == "Matched"]
with st.container(key="dashboard_trend"):
    with st.container(border=True, key="workspace_panel_marketing_dashboard_1"):
        st.subheader("Revenue over time")
        grouping = st.radio("Revenue grouping", ["Daily", "Weekly", "Monthly"], index=1, horizontal=True, label_visibility="collapsed")
        fig, _ = revenue_chart(rows, weekly=grouping == "Weekly", monthly=grouping == "Monthly")
        chart_style(fig, currency=True, height=340)
        fig.update_traces(marker_color=BLUE)
        if fig.data and fig.data[0].type == "scatter":
            fig.update_traces(line_color=BLUE)
        fig.update_layout(title_text="")
        show_chart(fig, "sales_trend")


st.subheader("Channel performance")
channel_budget = {}
for campaign in selected_campaigns:
    group = campaign["campaign_group"]
    channel_budget[group] = channel_budget.get(group, 0) + amount(campaign.get("budget"))
channel_revenue = matched.groupby("channel")["revenue"].sum().to_dict()
channel_names = sorted(set(channel_budget) | set(channel_revenue))
channel_summary = pd.DataFrame([
    {
        "Channel": group,
        "Planned budget": channel_budget.get(group, 0),
        "Matched revenue": channel_revenue.get(group, 0),
    }
    for group in channel_names
]).sort_values(
    ["Matched revenue", "Planned budget", "Channel"],
    ascending=[False, False, True],
    kind="stable",
)
with st.container(border=True, key="workspace_panel_marketing_dashboard_channel_comparison"):
    if channel_summary.empty:
        st.info("Select a channel group to compare its budget and matched revenue.")
    else:
        budget_col, roas_col = st.columns(2, gap="medium")
        with budget_col:
            st.markdown("**Planned budget vs. matched revenue**")
            channel_plot = channel_summary.melt(
                id_vars=["Channel"],
                value_vars=["Planned budget", "Matched revenue"],
                var_name="Measure",
                value_name="Amount",
            )
            fig = px.bar(
                channel_plot,
                x="Amount",
                y="Channel",
                color="Measure",
                orientation="h",
                barmode="group",
                color_discrete_map={"Planned budget": "#D6DDE8", "Matched revenue": BLUE},
            )
            chart_style(fig, height=max(320, len(channel_summary) * 70))
            fig.update_xaxes(title="Amount ($)", tickprefix="$", rangemode="tozero")
            fig.update_yaxes(
                title="",
                showgrid=False,
                categoryorder="array",
                categoryarray=channel_summary["Channel"].tolist(),
                autorange="reversed",
            )
            fig.update_layout(legend_title_text="")
            fig.update_traces(hovertemplate="%{y}<br>$%{x:,.2f}<extra>%{fullData.name}</extra>")
            show_chart(fig, "channel_budget_vs_revenue")

        with roas_col:
            st.markdown("**Budget-Based ROAS by Channel**")
            roas_summary = channel_summary.copy()
            roas_summary["ROAS"] = [
                revenue / planned if planned > 0 else float("nan")
                for revenue, planned in zip(
                    roas_summary["Matched revenue"], roas_summary["Planned budget"]
                )
            ]
            roas_summary = roas_summary.dropna(subset=["ROAS"]).sort_values(
                ["ROAS", "Channel"], ascending=[False, True], kind="stable"
            )
            if roas_summary.empty:
                st.info("No channel has a planned budget for ROAS.")
            else:
                fig = px.bar(
                    roas_summary,
                    x="ROAS",
                    y="Channel",
                    color="ROAS",
                    orientation="h",
                    color_continuous_scale=["#FDE6C8", "#F39A55", "#C7461A"],
                )
                chart_style(fig, height=max(320, len(roas_summary) * 70))
                fig.update_xaxes(title="ROAS", tickformat=".1f", ticksuffix="x", rangemode="tozero")
                fig.update_yaxes(
                    title="",
                    showgrid=False,
                    categoryorder="array",
                    categoryarray=roas_summary["Channel"].tolist(),
                    autorange="reversed",
                )
                fig.update_coloraxes(showscale=False)
                fig.update_traces(hovertemplate="%{y}<br>%{x:.2f}x ROAS<extra></extra>")
                show_chart(fig, "channel_roas")
st.subheader("Campaign performance")
revenue_by_id = matched.groupby("campaign_id")["revenue"].sum().to_dict()
order_counts = matched.groupby("campaign_id").size().to_dict()
campaign_rows = []
for campaign in selected_campaigns:
    revenue = revenue_by_id.get(campaign["campaign_id"], 0)
    planned = amount(campaign.get("budget"))
    campaign_rows.append({
        "Campaign": campaign["campaign_name"], "Channel": campaign["campaign_group"],
        "Matched revenue": revenue, "Planned budget": planned,
        "Orders": order_counts.get(campaign["campaign_id"], 0),
        "ROAS": revenue / planned if planned > 0 else None,
    })
performance = pd.DataFrame(campaign_rows, columns=["Campaign", "Channel", "Matched revenue", "Planned budget", "Orders", "ROAS"])
top_campaigns = performance.sort_values("Matched revenue", ascending=False).head(5)
with st.container(border=True, key="workspace_panel_marketing_dashboard_top_campaigns"):
    st.subheader("Top 5 campaigns by matched revenue")
    if top_campaigns.empty:
        st.info("No campaigns match the selected filters.")
    else:
        top_campaign_plot = top_campaigns.sort_values("Matched revenue").melt(
            id_vars=["Campaign"],
            value_vars=["Planned budget", "Matched revenue"],
            var_name="Measure",
            value_name="Amount",
        )
        fig = px.bar(
            top_campaign_plot,
            x="Amount",
            y="Campaign",
            color="Measure",
            orientation="h",
            barmode="group",
            color_discrete_map={"Planned budget": "#D6DDE8", "Matched revenue": BLUE},
        )
        chart_style(fig, height=max(330, len(top_campaigns) * 68))
        fig.update_xaxes(title="Amount ($)", tickprefix="$", rangemode="tozero")
        fig.update_yaxes(
            title="",
            showgrid=False,
            tickfont_size=13,
            tickmode="array",
            tickvals=top_campaigns["Campaign"].tolist(),
            ticktext=["<br>".join(wrap(name, 24)) for name in top_campaigns["Campaign"]],
        )
        fig.update_layout(legend_title_text="")
        fig.update_traces(hovertemplate="%{y}<br>$%{x:,.2f}<extra>%{fullData.name}</extra>")
        show_chart(fig, "top_campaign_budget_vs_revenue")
st.subheader("Tracking quality")
left, right = st.columns(2, gap="medium")
with left:
    progress_panel("Attribution quality", "", [
        ("Matched", k["coverage"], f"{k['coverage']:.1f}%", BLUE),
        ("Unattributed", k["unattributed_rate"], f"{k['unattributed_rate']:.1f}%", "#D9A43A"),
    ], "analytics_rates")
with right:
    revenue_share = k["matched_revenue"] / k["total_revenue"] * 100 if k["total_revenue"] else 0
    progress_panel("Revenue distribution", "", [
        ("Matched revenue", revenue_share, f"${k['matched_revenue']:,.2f}", BLUE),
        ("Unverified revenue", 100 - revenue_share if k["total_revenue"] else 0, f"${k['total_revenue'] - k['matched_revenue']:,.2f}", "#D9A43A"),
    ], "analytics_revenue_split")

apply_workspace()

