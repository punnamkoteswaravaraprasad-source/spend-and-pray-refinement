
import streamlit as st
import csv
import uuid

from pathlib import Path
from datetime import datetime, timezone


# ==================================================
# 1. FILE CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

DATA_DIR.mkdir(parents=True, exist_ok=True)

FEEDBACK_FILE = DATA_DIR / "customer_feedback.csv"


# ==================================================
# 2. FEEDBACK DATA STRUCTURE
# ==================================================

FEEDBACK_FIELDS = [
    "feedback_id",
    "order_id",
    "submitted_at",
    "reported_source",
    "source_details",
    "shopping_rating",
    "customer_feedback"
]


# ==================================================
# 3. MARKETING SOURCE OPTIONS
# ==================================================

SOURCE_LABELS = {
    "Instagram / Facebook": "Instagram / Facebook Advertisement",
    "Influencer": "Influencer / Content Creator",
    "Farmers market": "Farmers Market",
    "Pop-up": "Pop-up Event",
    "Friends / family": "Friend / Family Recommendation",
    "Google search": "Google / Online Search"
}


# ==================================================
# 4. CHECK EXISTING FEEDBACK
# ==================================================

def feedback_exists(order_id):

    if not FEEDBACK_FILE.exists():
        return False

    with open(
        FEEDBACK_FILE,
        mode="r",
        encoding="utf-8",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        return any(
            row.get("order_id") == order_id
            for row in reader
        )


# ==================================================
# 5. SAVE CUSTOMER FEEDBACK
# ==================================================

def save_feedback(
    order_id,
    reported_source,
    source_details,
    shopping_rating,
    customer_feedback
):

    if feedback_exists(order_id):
        return False

    feedback_record = {
        "feedback_id": (
            "FB-" + uuid.uuid4().hex[:8].upper()
        ),

        "order_id": order_id,

        "submitted_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "reported_source": reported_source,

        "source_details": source_details.strip(),

        "shopping_rating": (
            shopping_rating
            if shopping_rating is not None
            else ""
        ),

        "customer_feedback": customer_feedback.strip()
    }

    write_header = (
        not FEEDBACK_FILE.exists()
        or FEEDBACK_FILE.stat().st_size == 0
    )

    with open(
        FEEDBACK_FILE,
        mode="a",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=FEEDBACK_FIELDS
        )

        if write_header:
            writer.writeheader()

        writer.writerow(feedback_record)

    return True


# ==================================================
# 6. DISPLAY CUSTOMER FEEDBACK FORM
# ==================================================

def display_customer_feedback(order_id):
    if not order_id:
        return
    skipped_key = f"feedback_skipped_{order_id}"
    if st.session_state.get(skipped_key, False):
        return
    if feedback_exists(order_id):
        if st.session_state.get(f"feedback_submitted_{order_id}", False):
            _show_feedback_thank_you(order_id)
        return
    _show_customer_feedback_dialog(order_id)


@st.dialog("How was your HotVile experience?", width="large")
def _show_customer_feedback_dialog(order_id):
    skipped_key = f"feedback_skipped_{order_id}"

    st.markdown("""
<div class="feedback-heading">
<div class="eyebrow">QUICK QUESTION</div>
</div>
""", unsafe_allow_html=True)

    with st.form(
        key=f"customer_feedback_form_{order_id}"
    ):

        # ------------------------------------------
        # MARKETING DISCOVERY SOURCE
        # ------------------------------------------

        selected_source = st.radio(
            "Where did you hear about us?",
            options=list(SOURCE_LABELS.keys()),
            index=None,
            horizontal=True
        )
        reported_source = (
            SOURCE_LABELS[selected_source]
            if selected_source
            else None
        )

        # ------------------------------------------
        # ADDITIONAL MARKETING DETAILS
        # ------------------------------------------

        source_details = st.text_input(
            "Anything specific? (Optional)",
            placeholder="e.g. an event or creator name"
        )

        # ------------------------------------------
        # CUSTOMER SHOPPING EXPERIENCE
        # ------------------------------------------

        shopping_rating = st.radio(
            "How was your experience? (Optional)",
            options=[1, 2, 3, 4, 5],
            format_func=lambda rating: f"{rating} / 5",
            index=None,
            horizontal=True
        )

        # ------------------------------------------
        # GENERAL CUSTOMER FEEDBACK
        # ------------------------------------------

        customer_feedback = st.text_area(
            "Any comments? (Optional)",
            placeholder="Leave a comment...",
            height=100
        )

        submit_button = st.form_submit_button(
            "Submit",
            width="stretch"
        )

    # ----------------------------------------------
    # HANDLE SUBMISSION
    # ----------------------------------------------

    if submit_button:

        has_response = (
            reported_source is not None
            or bool(source_details.strip())
            or shopping_rating is not None
            or bool(customer_feedback.strip())
        )

        if not has_response:

            st.warning(
                "Please answer at least one question "
                "or skip the survey."
            )

        else:

            try:

                save_feedback(
                    order_id=order_id,
                    reported_source=reported_source or "",
                    source_details=source_details,
                    shopping_rating=shopping_rating,
                    customer_feedback=customer_feedback
                )
                st.session_state[f"feedback_submitted_{order_id}"] = True
                st.rerun()

            except OSError:

                st.error(
                    "We couldn't save your feedback. "
                    "Please try again."
                )

    # ----------------------------------------------
    # OPTIONAL SKIP BUTTON
    # ----------------------------------------------

    if st.button(
        "Skip for now",
        key=f"skip_feedback_{order_id}",
        width="stretch"
    ):

        st.session_state[skipped_key] = True

        st.rerun()


@st.dialog("Thank you!", width="small")
def _show_feedback_thank_you(order_id):
    st.success("Thank you for sharing your feedback!")
    if st.button("Done", key=f"close_feedback_thanks_{order_id}", width="stretch"):
        st.session_state[f"feedback_submitted_{order_id}"] = False
        st.rerun()
