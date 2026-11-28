import pandas as pd
import streamlit as st

from attribution_engine import (
    calculate_kpis,
    process_orders,
    save_review
)

from workspace_ui import (
    workspace_header,
    apply_workspace
)


workspace_header(
    'Order Matching',
    'Campaign attribution and order performance.',
    'HOTVILE'
)

# Load orders and campaigns
results, campaigns = process_orders()

# Attribution status filter
status = st.selectbox(
    'Attribution status',
    [
        'All',
        'Needs attention',
        'Needs Review',
        'Unattributed',
        'Matched'
    ]
)

selected = [
    r for r in results
    if (
        status == 'All'
        or r['status'] == status
        or (
            status == 'Needs attention'
            and r['status'] != 'Matched'
        )
    )
]

# KPI calculations
k = calculate_kpis(selected)

# KPI cards
with st.container(key="workspace_metrics"):
    a, b, c = st.columns(3)

    a.metric(
        'Total Orders',
        k['total_orders']
    )

    b.metric(
        'Matched',
        k['matched_orders']
    )

    c.metric(
        'Attribution Coverage',
        f"{k['coverage']:.1f}%"
    )

st.caption(
    f"{len(selected)} of {len(results)} orders selected"
)

# Review confirmation
if st.session_state.pop('review_saved', None):
    st.success('Review saved. Dashboard totals are updated.')


# --------------------------------------------------
# ORDER SUMMARY
# --------------------------------------------------

st.subheader('Order Summary')

if selected:

    summary_rows = []

    for r in selected:

        campaign_name = (
            r['campaign_name']
            if r['status'] == 'Matched'
            else 'Unattributed'
        )

        summary_rows.append({
            'Campaign': campaign_name,
            'Channel': r.get('channel', 'Unknown'),
            'Status': r['status'],
            'Revenue': r['revenue'],
            'Orders': 1
        })

    summary_df = pd.DataFrame(summary_rows)

    campaign_summary = (
        summary_df
        .groupby(
            ['Campaign', 'Channel', 'Status'],
            as_index=False
        )
        .agg(
            Orders=('Orders', 'sum'),
            Revenue=('Revenue', 'sum')
        )
        .sort_values(
            by='Revenue',
            ascending=False
        )
    )

    campaign_summary['Revenue'] = campaign_summary[
        'Revenue'
    ].apply(lambda x: f"${x:,.2f}")

    st.dataframe(
        campaign_summary,
        hide_index=True,
        width='stretch'
    )

else:
    st.info('No orders found for this selection.')


# --------------------------------------------------
# ORDER REVIEW TOOLS
# --------------------------------------------------

with st.expander('View individual orders and review attribution'):

    search = st.text_input(
        'Search orders',
        placeholder='Customer, campaign, or order reference'
    ).strip().casefold()

    rows = [
        r for r in selected
        if not search
        or search in ' '.join(
            str(r.get(key, ''))
            for key in [
                'customer_name',
                'campaign_name',
                'order_id'
            ]
        ).casefold()
    ]

    def day(value):
        parsed = pd.to_datetime(
            value,
            errors='coerce',
            utc=True
        )

        return (
            parsed.strftime('%b %d, %Y')
            if pd.notna(parsed)
            else 'Unavailable'
        )

    table = pd.DataFrame(
        [
            {
                'Customer': r['customer_name'],
                'Date': day(r.get('order_date')),
                'Total': f"${r['revenue']:,.2f}",
                'Status': r['status'],
                'Campaign': (
                    r['campaign_name']
                    if r['status'] == 'Matched'
                    else 'Not verified'
                ),
                'Channel': r['channel']
            }
            for r in rows
        ],
        columns=[
            'Customer',
            'Date',
            'Total',
            'Status',
            'Campaign',
            'Channel'
        ]
    )

    st.dataframe(
        table,
        hide_index=True,
        width='stretch',
        height=380
    )

    # --------------------------------------------------
    # REVIEW AN ORDER
    # --------------------------------------------------

    st.subheader('Review an Order')

    if not rows:

        st.info('No orders match your search.')

    else:

        by_id = {
            r['order_id']: r
            for r in rows
        }

        chosen = st.selectbox(
            'Select an order',
            list(by_id),
            format_func=lambda key: (
                f"{by_id[key]['customer_name']} · "
                f"{key[-8:]} · "
                f"${by_id[key]['revenue']:,.2f}"
            )
        )

        order = by_id[chosen]

        left, right = st.columns(
            [1, 1.3],
            gap='medium'
        )

        with left:

            with st.container(
                border=True,
                key="workspace_panel_order_matching_1"
            ):

                st.subheader('Order Details')

                st.write(order['customer_name'])

                st.caption(
                    f"{day(order.get('order_date'))} · "
                    f"{order['order_id']}"
                )

                st.write(
                    order.get('items')
                    or 'No item details recorded'
                )

                st.metric(
                    'Order Total',
                    f"${order['revenue']:,.2f}"
                )

                st.write(
                    f"Status: {order['status']}"
                )

                st.caption(order['reason'])

        with right:

            with st.form(
                f"review_{order['order_id']}"
            ):

                st.subheader('Attribution Decision')

                decision = st.selectbox(
                    'Review decision',
                    [
                        'Assign to campaign',
                        'Keep unattributed',
                        'Restore automatic matching'
                    ]
                )

                options = {
                    c['campaign_id']: c
                    for c in campaigns
                }

                campaign_id = (
                    st.selectbox(
                        'Campaign to assign',
                        list(options),
                        format_func=lambda key:
                            options[key]['campaign_name']
                    )
                    if options
                    else None
                )

                note = st.text_input(
                    'Review note',
                    placeholder='Add a reason for this decision',
                    help='Original tracking is preserved in the order record.'
                )

                if st.form_submit_button(
                    'Save Review',
                    type='primary'
                ):

                    action = {
                        'Assign to campaign': 'Matched',
                        'Keep unattributed': 'Unattributed',
                        'Restore automatic matching': 'Automatic'
                    }[decision]

                    try:

                        save_review(
                            order['order_id'],
                            action,
                            campaign_id,
                            note
                        )

                    except ValueError as error:

                        st.error(str(error))

                    else:

                        st.session_state['review_saved'] = (
                            order['order_id']
                        )

                        st.rerun()


# --------------------------------------------------
# STATUS DEFINITIONS
# --------------------------------------------------

with st.expander('Status definitions'):

    st.write(
        '**Matched:** Verified campaign ID or promo code.'
    )

    st.write(
        '**Unattributed:** No campaign tracking information.'
    )

    st.write(
        '**Needs Review:** Invalid or conflicting tracking information.'
    )

    st.caption(
        'Campaign attribution shows tracked associations, '
        'not proof that a campaign caused a sale.'
    )


apply_workspace()