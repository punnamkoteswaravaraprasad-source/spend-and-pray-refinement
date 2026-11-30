from workspace_ui import workspace_header, apply_workspace
import csv
import io
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from campaign_links import campaign_link
from urllib.parse import urlsplit
from data_store import append_unique
from reporting import amount
from campaign_catalog import APP_GENERATED, HISTORICAL, campaign_group
from live_data import DATASET_FILE

import pandas as pd
import qrcode
import streamlit as st

from ui import apply_theme, hero, page_steps, section_label



# Page-specific HotVile dark theme. This intentionally overrides the generic
# light theme so the campaign builder matches the branded sidebar/storefront.


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
CAMPAIGNS_FILE = DATA_DIR / "campaigns.csv"

CAMPAIGN_FIELDS = [
    "campaign_id",
    "campaign_name",
    "channel",
    "start_date",
    "end_date",
    "budget",
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "tracking_url",
    "promo_code",
    "created_at",
]

def configured_app_url():
    """Return the public app URL when configured, otherwise the current browser URL."""
    configured = os.getenv("APP_BASE_URL", "").strip()
    if not configured:
        try:
            configured = str(st.secrets.get("APP_BASE_URL", "")).strip()
        except Exception:
            configured = ""
    return configured.rstrip("/") if configured else (st.context.url or "")


def current_campaign_link(campaign):
    return campaign_link(campaign, configured_app_url())


CHANNEL_DETAILS = {
    "Paid Social": ("", "Track a paid social advertisement or promoted post."),
    "Influencer": ("", "Track a creator partnership or influencer promotion."),
    "Farmers Market": ("", "Use a QR code or promo code at an in-person market."),
    "Pop-up Event": ("", "Track a temporary retail event or product activation."),
}


def load_campaigns():
    if not CAMPAIGNS_FILE.exists():
        return []
    with open(CAMPAIGNS_FILE, "r", newline="", encoding="utf-8-sig") as file:
        campaigns_by_id = {}
        for campaign in csv.DictReader(file):
            campaign_id = (campaign.get("campaign_id") or "").strip()
            if campaign_id:
                campaigns_by_id.setdefault(campaign_id, campaign)
        return list(campaigns_by_id.values())


def save_campaign(campaign):
    return append_unique(CAMPAIGNS_FILE, CAMPAIGN_FIELDS, campaign, 'campaign_id')



def generate_qr_code(url):
    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#251b18", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def campaign_status(campaign):
    try:
        start = date.fromisoformat(campaign.get("start_date") or "")
        end = date.fromisoformat(campaign.get("end_date") or "")
    except ValueError:
        return "Date unavailable"
    today = date.today()
    if today < start:
        return "Upcoming"
    if today > end:
        return "Completed"
    return "Active"


campaigns = load_campaigns()
try:
    historical_campaigns = pd.read_excel(
        DATASET_FILE, sheet_name="CAMPAIGN_BUDGET_REFERENCE",
        usecols=["Campaign_ID", "Campaign_Name", "Channel", "Planned_Budget"],
        engine="openpyxl",
    ).dropna(subset=["Campaign_ID"]).drop_duplicates(subset=["Campaign_ID"])
except (OSError, ValueError, ImportError):
    historical_campaigns = None
historical_records = [] if historical_campaigns is None else historical_campaigns.to_dict("records")
historical_ids = {str(row["Campaign_ID"]).strip() for row in historical_records}
campaigns = [c for c in campaigns if c["campaign_id"].strip() not in historical_ids]
historical_count = f"{len(historical_campaigns):,}" if historical_campaigns is not None else "Unavailable"
total_budget = 0.0
for saved_campaign in campaigns:
    try:
        total_budget += float(saved_campaign.get("budget") or 0)
    except (ValueError, TypeError):
        pass

active_campaigns = sum(
    1 for saved_campaign in campaigns
    if campaign_status(saved_campaign) == "Active"
)

workspace_header('Create Campaign', 'Plan a campaign, then share a trackable link, promo code, or QR code.', 'CAMPAIGN MANAGEMENT')


st.markdown(
    f"""
    <div class="campaign-portfolio-grid">
      <div class="campaign-portfolio-card">
        <div class="campaign-portfolio-label">Saved App Campaigns</div>
        <div class="campaign-portfolio-value">{len(campaigns)}</div>
      </div>
      <div class="campaign-portfolio-card">
        <div class="campaign-portfolio-label">Active App Campaigns</div>
        <div class="campaign-portfolio-value">{active_campaigns}</div>
      </div>
      <div class="campaign-portfolio-card">
        <div class="campaign-portfolio-label">App Planned Budget</div>
        <div class="campaign-portfolio-value">${total_budget:,.2f}</div>
      </div>
      <div class="campaign-portfolio-card">
        <div class="campaign-portfolio-label">Historical / Simulated Campaigns</div>
        <div class="campaign-portfolio-value">{historical_count}</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

active_app_url = configured_app_url()
current_host = urlsplit(active_app_url).hostname


create_tab, saved_tab, historical_tab = st.tabs(["Create Campaign", "Saved Campaigns", "Historical / Simulated Campaigns"])

with create_tab:
    st.markdown("### Campaign details")

    templates = {
        f'{APP_GENERATED} | {c["campaign_name"]} ({c["campaign_id"]})': c
        for c in campaigns
    }
    templates.update({
        f'{HISTORICAL} | {row["Campaign_Name"]} ({row["Campaign_ID"]})': {
            "campaign_id": row["Campaign_ID"],
            "campaign_name": row["Campaign_Name"],
            "channel": row["Channel"],
            "budget": row["Planned_Budget"],
        }
        for row in historical_records
    })
    choice = st.selectbox("Base this campaign on", ["Start from scratch", *sorted(templates)])
    template = templates.get(choice)
    channels = list(CHANNEL_DETAILS)
    template_channel = campaign_group(template) if template else channels[0]
    channel_index = channels.index(template_channel) if template_channel in channels else None

    with st.form(f"create_campaign_form_{choice}"):
            campaign_name = st.text_input(
                "Campaign Name",
                value=f'{template["campaign_name"]} (new campaign)' if template else "",
                placeholder="Fall Farmers Market Promotion",
            )
            channel = st.selectbox(
                "Marketing Channel",
                channels,
                index=channel_index,
            )

            date_col1, date_col2 = st.columns(2)
            with date_col1:
                start_date = st.date_input("Start Date", value=date.today())
            with date_col2:
                end_date = st.date_input("End Date", value=date.today())

            budget = st.number_input(
                "Planned Campaign Budget ($)",
                min_value=0.0,
                value=max(0.0, amount(template["budget"])) if template else 50.0,
                step=10.0,
                help="Enter the planned or allocated budget. This is not confirmed advertising expenditure.",
            )

            create_button = st.form_submit_button(
                "Create Campaign Assets",
                type="primary",
                width="stretch",
            )

    if create_button:
        if not campaign_name.strip():
            st.error("Enter a campaign name.")
        elif not channel:
            st.error("Choose a marketing channel.")
        elif any((c.get('campaign_name') or '').strip().casefold() == campaign_name.strip().casefold()
                 and c.get('channel') == channel and c.get('start_date') == str(start_date)
                 and c.get('end_date') == str(end_date) and amount(c.get('budget')) == budget
                 for c in campaigns):
            st.error('This campaign already exists. Open Saved Campaigns to use its sharing assets.')
        elif end_date < start_date:
            st.error("The end date cannot be before the start date.")
        else:
            used_ids = historical_ids | {c["campaign_id"].strip() for c in campaigns}
            campaign_id = "CMP-" + uuid.uuid4().hex.upper()
            while campaign_id in used_ids:
                campaign_id = "CMP-" + uuid.uuid4().hex.upper()
            source_mapping = {
                "Paid Social": "paid_social",
                "Influencer": "influencer",
                "Farmers Market": "farmers_market",
                "Pop-up Event": "popup_event",
            }
            medium_mapping = {
                "Paid Social": "paid_social",
                "Influencer": "influencer",
                "Farmers Market": "qr",
                "Pop-up Event": "qr",
            }
            utm_source = source_mapping[channel]
            utm_medium = medium_mapping[channel]
            utm_campaign = "_".join(campaign_name.strip().lower().split())
            promo_code = "HOT" + campaign_id.removeprefix("CMP-")[:12]
            used_codes = {c.get("promo_code", "").strip().upper() for c in campaigns}
            while promo_code in used_codes:
                promo_code = "HOT" + uuid.uuid4().hex[:12].upper()
            tracking_params = {
                "campaign_id": campaign_id,
                "utm_source": utm_source,
                "utm_medium": utm_medium,
                "utm_campaign": utm_campaign,
            }
            tracking_url = current_campaign_link(tracking_params)

            campaign = {
                "campaign_id": campaign_id,
                "campaign_name": campaign_name.strip(),
                "channel": channel,
                "start_date": str(start_date),
                "end_date": str(end_date),
                "budget": round(budget, 2),
                "utm_source": utm_source,
                "utm_medium": utm_medium,
                "utm_campaign": utm_campaign,
                "tracking_url": tracking_url,
                "promo_code": promo_code,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            if save_campaign(campaign) is campaign:
                st.session_state.last_campaign = campaign
                st.rerun()
            st.error("That campaign ID is already in use. Submit again to create a fresh ID.")

    if st.session_state.get("last_campaign"):
        campaign = st.session_state.last_campaign
        st.markdown("### Ready to share")

        share_url = current_campaign_link(campaign)
        details_col, qr_col = st.columns([1.45, 1], gap="large")

        with details_col:
            with st.container(border=True, key="workspace_panel_create_campaign_1"):
                st.markdown(f"**{campaign['campaign_name']}**")

                st.markdown(
                    f"""
                    <div class="share-summary-grid">
                      <div class="share-summary-card">
                        <div class="share-summary-label">Marketing Channel</div>
                        <div class="share-summary-value">{campaign['channel']}</div>
                      </div>
                      <div class="share-summary-card">
                        <div class="share-summary-label">Planned Budget</div>
                        <div class="share-summary-value">${float(campaign['budget']):,.2f}</div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                with st.expander("Internal reference"):
                    st.code(campaign["campaign_id"], language=None)

                st.markdown('<div class="share-asset-label">Customer Promo Code</div>', unsafe_allow_html=True)
                st.code(campaign["promo_code"], language=None)

                st.markdown('<div class="share-asset-label">Customer Tracking Link</div>', unsafe_allow_html=True)
                st.code(share_url, language=None)

                st.link_button(
                    "Open Customer Store",
                    share_url,
                    width="stretch",
                )

        with qr_col:
            with st.container(border=True, key="workspace_panel_create_campaign_2"):
                st.markdown("**Campaign QR Code**")
                qr_bytes = generate_qr_code(share_url)
                st.image(qr_bytes, width=200)
                st.download_button(
                    "Download QR Code",
                    data=qr_bytes,
                    file_name=f"{campaign['campaign_id']}.png",
                    mime="image/png",
                    width="stretch",
                    type="primary",
                )

        if current_host in ("127.0.0.1", "localhost", "::1"):
            st.warning(
                "This QR code currently points to localhost and will only work on this computer. "
                "Configure APP_BASE_URL with your public HTTPS Streamlit URL before sharing it."
            )

with saved_tab:
    st.markdown("### Campaign portfolio")

    if not campaigns:
        st.info("No campaigns have been created yet.")
    else:
        for saved_campaign in reversed(campaigns):
            status = campaign_status(saved_campaign)
            with st.container(border=True, key=f"workspace_panel_create_campaign_3_{saved_campaign['campaign_id']}"):
                name_col, channel_col, budget_col, status_col = st.columns(
                    [2.6, 1.5, 1.2, 1.2]
                )
                name_col.write(f"**{saved_campaign.get('campaign_name', 'Unnamed')}**")
                channel_col.write(saved_campaign.get("channel", "—"))
                try:
                    display_budget = float(saved_campaign.get("budget") or 0)
                except (ValueError, TypeError):
                    display_budget = 0
                budget_col.write(f"${display_budget:,.2f}")
                status_col.write(status)

                with st.expander("View sharing assets"):
                    st.write(f"Promo Code: `{saved_campaign.get('promo_code', '')}`")
                    st.code(current_campaign_link(saved_campaign), language=None)
                    st.image(generate_qr_code(current_campaign_link(saved_campaign)), width=180)
                    st.download_button('Download QR', generate_qr_code(current_campaign_link(saved_campaign)),
                                       file_name=f"{saved_campaign['campaign_id']}.png", mime='image/png', key=f"qr_{saved_campaign['campaign_id']}")
                    st.link_button(
                        "Open Store",
                        current_campaign_link(saved_campaign),
                    )

with historical_tab:
    if historical_campaigns is None:
        st.info("Historical campaign data is unavailable.")
    else:
        st.dataframe(
            historical_campaigns.rename(columns={
                "Campaign_ID": "Campaign ID", "Campaign_Name": "Campaign",
                "Planned_Budget": "Planned budget",
            }),
            hide_index=True,
            width="stretch",
            column_config={"Planned budget": st.column_config.NumberColumn(format="dollar")},
        )

from interaction_ui import apply_interactions
apply_interactions()

apply_workspace()
