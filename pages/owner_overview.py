import streamlit as st
from workspace_ui import workspace_header, apply_workspace

workspace_header('Business Process', 'From campaign setup to performance review.', 'HOTVILE')

st.markdown('<div class="overview-route"><span>Campaign setup</span><b>→</b><span>Customer checkout</span><b>→</b><span>Performance review</span></div>',unsafe_allow_html=True)
steps = [
    ('01', 'Set up a campaign', 'Choose a channel, schedule, and budget. Share its tracking link, promo code, or QR code.', 'pages/create_campaign.py', 'Create Campaign', ':material/add_circle:'),
    ('02', 'Receive customer orders', 'Customers shop the HotVile store and complete demo checkout. Available campaign signals are saved with each order.', None, None, None),
    ('03', 'Review performance', 'Compare revenue, orders, and channel results. See matched revenue against planned campaign budgets.', 'pages/marketing_dashboard.py', 'Marketing Dashboard', ':material/bar_chart:'),
]
columns = st.columns(3, gap='medium')
for column,(number,title,description,path,label,icon) in zip(columns,steps):
    with column:
        with st.container(border=True,key=f'workspace_panel_overview_step_{number}'):
            st.markdown(f'<span class="overview-step-number">{number}</span>',unsafe_allow_html=True)
            st.subheader(title)
            st.write(description)
            if path:
                st.page_link(path,label=label,icon=icon)

with st.expander('About this demo'):
    st.write('Fictional seed data and demonstration orders only. Attribution indicates association, not causation. Planned budget is not actual advertising spend or profit. Demo access has no authentication; use fictional customer details.')
apply_workspace()
