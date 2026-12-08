import streamlit as st
from workspace_ui import workspace_header, apply_workspace

workspace_header('Tutorial', '', 'HOTVILE')

steps = [
    ('01', 'Create a campaign', 'Open Create Campaign. Enter a name, choose a channel and dates, and set a planned budget. Select Create Campaign Assets to get your tracking link, QR code, and promo code.', 'pages/create_campaign.py', 'Create Campaign', ':material/add_circle:'),
    ('02', 'Try a tracked order', 'Open the campaign tracking link, add a sauce to your bag, and complete checkout. After the order is confirmed, submit the optional feedback or select Skip for now.', None, None, None),
    ('03', 'Review the results', 'In the owner view, open Marketing Dashboard and select Refresh dashboard data. Filter by campaign and date to see orders, matched revenue, and budget-based ROAS.', 'pages/marketing_dashboard.py', 'Marketing Dashboard', ':material/bar_chart:'),
]
with st.container(horizontal=True, gap='medium', key='tutorial_cards'):
    for number, title, description, path, label, icon in steps:
        with st.container(border=True, height='stretch', key=f'workspace_panel_overview_step_{number}'):
            st.markdown(f'<span class="overview-step-number">{number}</span>',unsafe_allow_html=True)
            st.subheader(title)
            st.write(description)
            if path:
                st.page_link(path,label=label,icon=icon)

apply_workspace()
