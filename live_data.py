"""Read the authoritative research workbook and append only newly-created app activity.

The pre-existing demo CSV rows are snapshotted in data/legacy_demo_ids.json and are
intentionally excluded from the research dashboard. The CSV files themselves are
never rewritten by this module.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pandas as pd

from attribution_engine import process_orders

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATASET_FILE = DATA_DIR / "Spend_and_Pray_Dataset_2_2026_REALISTIC_FINAL.xlsx"
LEGACY_IDS_FILE = DATA_DIR / "legacy_demo_ids.json"
ORDERS_FILE = DATA_DIR / "demo_orders.csv"
FEEDBACK_FILE = DATA_DIR / "customer_feedback.csv"
CAMPAIGNS_FILE = DATA_DIR / "campaigns.csv"

FEEDBACK_SOURCE_NORMALIZATION = {
    "Instagram / Facebook Advertisement": "Instagram",
    "Organic Social Media": "Organic Social",
    "Influencer / Content Creator": "Influencer",
    "Farmers Market": "Farmers Market",
    "Pop-up Event": "Pop-up Event",
    "Friend / Family Recommendation": "Word of Mouth",
    "Google / Online Search": "Direct Search",
    "Returning Customer": "",
    "Other": "Other Website",
    "I don't remember": "",
}


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def legacy_ids() -> tuple[set[str], set[str]]:
    if not LEGACY_IDS_FILE.exists():
        return set(), set()
    payload = json.loads(LEGACY_IDS_FILE.read_text(encoding="utf-8"))
    return (
        set(payload.get("legacy_demo_order_ids", [])),
        set(payload.get("legacy_demo_feedback_ids", [])),
    )


def load_baseline_tables() -> dict[str, pd.DataFrame]:
    if not DATASET_FILE.exists():
        raise FileNotFoundError(
            f"Authoritative dataset not found: {DATASET_FILE.name}"
        )
    required = ["FACT_ORDER", "FACT_ORDER_TRACKING", "CAMPAIGN_BUDGET_REFERENCE"]
    return pd.read_excel(DATASET_FILE, sheet_name=required, engine="openpyxl")


def load_new_orders(baseline_order_ids: set[str] | None = None) -> list[dict]:
    """Return only orders created after the legacy demo snapshot."""
    legacy_order_ids, _ = legacy_ids()
    baseline_order_ids = baseline_order_ids or set()
    processed, _ = process_orders(scope="Customer orders")
    raw_by_id = {row.get("order_id"): row for row in read_csv(ORDERS_FILE)}
    feedback_by_order = {
        row.get("order_id"): row
        for row in load_new_feedback()
        if row.get("order_id")
    }

    new_rows = []
    seen = set()
    for row in processed:
        order_id = (row.get("order_id") or "").strip()
        if not order_id or order_id in legacy_order_ids or order_id in baseline_order_ids or order_id in seen:
            continue
        seen.add(order_id)
        raw = raw_by_id.get(order_id, {})
        feedback = feedback_by_order.get(order_id, {})
        reported_source = (feedback.get("reported_source") or "").strip()
        normalized_source = FEEDBACK_SOURCE_NORMALIZATION.get(reported_source, "")
        confidence = (
            "Self-Reported Source"
            if normalized_source in {
                "Instagram", "Organic Social", "Influencer", "Farmers Market",
                "Pop-up Event", "Word of Mouth", "Direct Search",
            }
            else "Unknown"
        )
        new_rows.append({
            "order_id": order_id,
            "order_date": row.get("order_date", ""),
            "revenue": float(row.get("revenue") or 0),
            "status": row.get("status", "Unattributed"),
            "campaign_id": row.get("campaign_id", ""),
            "campaign_name": row.get("campaign_name", "Unattributed"),
            "campaign_group": row.get("channel", "Unknown") or "Unknown",
            "channel": row.get("channel", "Unknown") or "Unknown",
            "source_confidence": confidence,
            "survey_reported_source": normalized_source,
            "survey_source_group": normalized_source,
            "feedback_response_status": "Responded" if feedback else "No Response",
            "data_source": "New customer order",
        })
    return new_rows


def load_new_feedback() -> list[dict]:
    """Return feedback submitted after the original demo CSV snapshot."""
    _, legacy_feedback_ids = legacy_ids()
    legacy_order_ids, _ = legacy_ids()
    rows = read_csv(FEEDBACK_FILE)
    return [
        row for row in rows
        if row.get("feedback_id")
        and row.get("feedback_id") not in legacy_feedback_ids
        and row.get("order_id")
        and row.get("order_id") not in legacy_order_ids
    ]


def load_feedback_context() -> tuple[list[dict], list[dict]]:
    """Build baseline order/response context plus only genuinely new app records."""
    tables = load_baseline_tables()
    baseline_orders = tables["FACT_ORDER"].fillna("")
    baseline_tracking = tables["FACT_ORDER_TRACKING"].fillna("")
    tracking_by_id = {
        str(row["Order_ID"]): row
        for _, row in baseline_tracking.iterrows()
        if str(row.get("Order_ID", "")).strip()
    }

    orders: list[dict] = []
    historical_feedback: list[dict] = []
    for _, row in baseline_orders.iterrows():
        order_id = str(row.get("Order_ID", "")).strip()
        if not order_id:
            continue
        tracking = tracking_by_id.get(order_id, {})
        orders.append({
            "order_id": order_id,
            "order_total": row.get("Net_Revenue", 0),
            "match_status": str(tracking.get("Match_Status", "Unattributed")),
            "data_source": "Research dataset",
        })
        if str(tracking.get("Feedback_Response_Status", "")).strip() == "Responded":
            historical_feedback.append({
                "feedback_id": f"HIST-{order_id}",
                "order_id": order_id,
                "submitted_at": "",
                "reported_source": str(tracking.get("Survey_Reported_Source", "")),
                "source_details": "",
                "shopping_rating": "",
                "customer_feedback": "",
                "data_source": "Research dataset",
            })

    new_orders = load_new_orders({row["order_id"] for row in orders})
    for row in new_orders:
        orders.append({
            "order_id": row["order_id"],
            "order_total": row["revenue"],
            "match_status": row["status"],
            "data_source": "New customer order",
        })

    feedback = historical_feedback + load_new_feedback()
    return orders, feedback


def load_app_campaigns() -> list[dict]:
    """Campaigns created in the app, used only to evaluate newly-entered orders."""
    return read_csv(CAMPAIGNS_FILE)
