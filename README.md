# Spend & Pray — Professor feedback refinement

Independent HotVile classroom demo, based on the supplied professor-feedback ZIP. The original prototype repository is unchanged.

## Prototype scope

HotVile is a classroom demonstration. Production authentication and role-based access control are future enhancements.

## Run locally

Install `requirements.txt`, then run `streamlit run app.py`.

## Connected data

`data/Spend_and_Pray_Dataset_2_2026_REALISTIC_FINAL.xlsx` is the authoritative historical research dataset. The dashboard starts with its 1,224 `FACT_ORDER` records and 490 historical survey responses. The workbook is read-only in the application.

The original `data/demo_orders.csv` and `data/customer_feedback.csv` files are preserved. Their pre-existing illustrative rows are snapshotted in `data/legacy_demo_ids.json` and excluded from the research dashboard so they are not added to the 1,224-order baseline. Orders and feedback submitted after this integration are picked up from those same CSV files and added to the dashboard on refresh. New order matching uses campaigns saved in `data/campaigns.csv`; campaign records from the research workbook remain available for historical reporting.

Historical survey responses in the workbook include source/status information but do not contain star ratings or written comments. Therefore the total response count and source charts include the 490 historical responses plus new live feedback, while rating averages and written reviews reflect only actual app feedback that contains those fields.

## Interaction update

The split welcome screen, focused action cards, form spacing and focus feedback are inspired by the public InsurAI login page. HotVile branding is retained. Demo role access is explicitly labeled; this is not an authentication system. The owner workspace opens directly into a professional analytics dashboard with neutral panels, four primary KPIs, a chart grid, and visible filters. Campaign creation uses a focused form beside sharing guidance. Order Matching uses a searchable table and one review form; all three attribution statuses remain distinct. Navigation is initially collapsed and cards stack on phones.

## KPI definitions

- Attribution coverage: matched orders / all selected orders × 100 (%).
- Unattributed order rate: unattributed orders / all selected orders × 100 (%).
- Needs Review Rate: review orders / all selected orders × 100 (%).
- Revenue: sum of order totals ($); attributed revenue includes verified matched orders only.
- Average order value: revenue / order count ($).
- Planned budget: sum of selected campaign budgets ($).
- Budget-based ROAS: matched revenue / planned budget (x); N/A if budget is zero. This is not profit or actual advertising spend.

Dashboard campaign and channel filters narrow verified matches while retaining unmatched orders for context; an explicit caption explains this. Date filters exclude invalid dates. Feedback follows the same selected order IDs. The donut includes all three attribution statuses. Single-date revenue uses a bar and explains why there is no trend.

## Limitations

No authentication, payments, inventory, shipping calculation, tax calculation, actual ad-platform spend, or causal attribution. Promo codes identify campaigns; they do not apply discounts. CSV writes are serialized within one process only. Streamlit Cloud local writes are ephemeral and may reset on redeployment; use an external database and authentication before collecting real customer details. Feedback is self-reported and is never treated as a verified campaign match. Seed order totals are illustrative historic values, not a price audit against today's catalog.

## Verification

Run `python -m unittest discover -s tests -v` and `python scripts/verify_interfaces.py`. Integration checks work in temporary copies and do not create records in the deployed dataset. See `PROFESSOR_UPDATE_VERIFICATION.md` for final results.

## Internal workspace refinement

Owner screens share `workspace_ui.py` and `workspace.css`. The dashboard includes revenue trends, attribution breakdown, channel revenue and order comparisons, campaign budget/revenue comparisons, budget-based ROAS ranking, order volume, and filtered customer feedback. Order status filters use the same denominator for every chart and KPI. Product cards use restrained borders and no glow effects. The welcome screen was left unchanged during this internal-layout revision.


## Supplied design references

The owner workspace now follows the supplied InsurAI screenshots: navy grouped navigation, a dedicated overview with a dark hero and calculated tracking briefing, larger KPI cards with descriptions, and a separate Analytics page with filters, rate/revenue bars, and chart comparisons. Customer shopping has a separate orange-and-cream product-led storefront, inspired by the supplied sauce-store screenshot. No newsletter signup or discount offer is implemented. Technical explanations remain in expandable sections. Graphs and KPI totals share the same selected orders; the integration checklist verifies channel and campaign changes together.


## HotVile brand alignment

The current shared palette is white, charcoal/black and flame orange. Owner navigation, page headers, KPI accents, graph colors and controls use HotVile's palette. The copied navy treatment and duplicate hero summary were removed. The landing page introduces HotVile's sauce collection, heat range and product imagery first; Spend & Pray is described as the supporting owner workspace beneath the collection preview. The customer storefront layout is retained. Analytics filters still update graphs and totals together.

The current landing page uses the exact six catalog bottle photographs with cream labels, replacing the dark-label collection banner. Landing and owner surfaces use light cream/white backgrounds with orange accents, including the owner sidebar and tracking briefing.

The owner navigation follows Business Process → Create Campaign → Order Matching → Marketing Dashboard. Business Process explains the workflow and links directly to Create Campaign. The campaign builder retains portfolio cards, campaign validation, saved campaigns, tracking links, promo codes and QR downloads. The Marketing intelligence tagline and Analytics display names are removed.

## Approved Teal & Tang design — November 25, 2026

The landing page and store share the red HotVile wordmark and flame icon. The six supplied bottle images are used in the product catalog with transparent backgrounds. Source and asset mapping are in `DESIGN_ASSETS.md`.

The store uses a three-column, two-row catalog on desktop and stacked cards on phones. The owner workspace has compact navigation, wider content margins, value-only KPI cards, a full-width revenue chart and consistent channel colors. Order volume is available in an expander; campaign comparisons, tracking rates, and customer satisfaction remain available. Existing seed data, pricing, checkout storage, attribution rules and KPI formulas are unchanged.


## Professor checklist completion

Larger control, caption and chart text; one reusable SVG header logo across landing/store/owner pages; numeric survey ratings; plain QR download labels; shorter repeated captions; and Order Matching summaries/graphs by default. Individual order information is not rendered until "Open order review tools" is enabled. The evidence-based review workflow remains available for investigations. Customer satisfaction retains its metric cards and charts with written reviews collapsed. Presentation timing requires a team rehearsal and is outside the website implementation.

