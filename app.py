from branding import logo_html
import streamlit as st
from attribution_engine import process_orders, calculate_kpis
from ui import apply_theme, image_data_uri
from interaction_ui import apply_interactions

st.set_page_config(page_title="HotVile | Hot Sauce Co.", page_icon="H", layout="wide", initial_sidebar_state="auto")
apply_theme()
apply_interactions()
st.session_state.setdefault("user_role", None)
st.session_state.setdefault("campaign_tracking", {})
keys = ("campaign_id", "utm_source", "utm_medium", "utm_campaign")
if any(k in st.query_params for k in keys):
    incoming = {k: st.query_params.get(k, "") for k in keys}
    signature = tuple(incoming.values())
    if st.session_state.get("last_campaign_signature") != signature:
        st.session_state.user_role = "Customer"
        st.session_state.last_campaign_signature = signature
    st.session_state.campaign_tracking = incoming

def enter(role):
    st.session_state.user_role = role
    st.rerun()

if st.session_state.user_role is None:
    # Keep the welcome route active while presenting a clean landing page.
    st.navigation([st.Page(lambda: None, title="Welcome", default=True)], position="hidden").run()
    lifestyle_photo = image_data_uri("images/storefront-peppers.jpg")
    st.markdown('<span class="hotvile-landing-marker"></span><div class="landing-announcement">SMALL BATCH. BIG FLAVOR. THIS IS HOTVILE.</div>', unsafe_allow_html=True)

    brand, owner_entry = st.columns([3, 1], vertical_alignment="center")
    with brand:
        st.markdown(logo_html(), unsafe_allow_html=True)
    with owner_entry:
        if st.button("Business Owner View →", width="stretch"):
            enter("Business Owner")

    with st.container(key="hotvile_landing_hero"):
        story, visual = st.columns([1.05, 1], gap="large", vertical_alignment="center")
        with story:
            st.markdown(
                '<div class="landing-eyebrow">HOTVILE HOT SAUCE CO.</div>'
                '<h1 class="landing-headline">Small batch.<br>'
                '<span class="flavor-orange">Big flavor.</span></h1>'
                '<p class="landing-intro">Six signature sauces. Find your heat.</p>',
                unsafe_allow_html=True,
            )
            if st.button("Shop sauces →", type="primary", key="landing_shop_sauces"):
                enter("Customer")
            st.markdown('<div class="landing-hero-notes">MILD TO EXTRA HOT · SMALL BATCH</div>', unsafe_allow_html=True)
        with visual:
            st.markdown(
                f'<div class="landing-lifestyle-frame"><img src="{lifestyle_photo}" alt="A warm, natural still life of dried red peppers" loading="eager"></div>',
                unsafe_allow_html=True,
            )

    st.caption("Academic demonstration · No real payments · Use fictional details")
else:
    if st.session_state.user_role == "Business Owner":
        pages=[st.Page("pages/owner_overview.py",title="Business Process",default=True),
               st.Page("pages/marketing_dashboard.py",title="Marketing Dashboard"),
               st.Page("pages/create_campaign.py",title="Create Campaign")]
    else:
        pages=[st.Page("pages/hot_sauce_store.py",title="HotVile Store",url_path="hot_sauce_store",default=True)]
    navigation = st.navigation(pages, position="hidden")
    if st.session_state.user_role == "Business Owner":
        with st.sidebar:
            st.markdown(logo_html(),unsafe_allow_html=True)
            st.divider()
            st.page_link(pages[0],label="Business Process",icon=":material/route:")
            st.page_link(pages[2],label="Create Campaign",icon=":material/campaign:")
            st.page_link(pages[1],label="Marketing Dashboard",icon=":material/bar_chart:")
            st.divider()
            st.markdown('<div class="sidebar-role">Business Owner</div>',unsafe_allow_html=True)
            if st.button("Customer Experience",width="stretch"):
                st.session_state.user_role="Customer"
                st.session_state.campaign_tracking={}
                st.session_state.last_campaign_signature=None
                st.query_params.clear()
                st.rerun()
    navigation.run()
    if st.session_state.user_role == "Customer":
        with st.expander("Customer Experience"):
            if st.button("Business Owner",width="stretch"):
                st.session_state.user_role="Business Owner"
                st.session_state.campaign_tracking={}
                st.session_state.last_campaign_signature=None
                st.query_params.clear()
                st.rerun()
    apply_interactions()

