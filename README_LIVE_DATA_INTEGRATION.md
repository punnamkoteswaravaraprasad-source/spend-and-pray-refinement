# Live order and feedback integration

## Authoritative historical source

The dashboard uses `data/Spend_and_Pray_Dataset_2_2026_REALISTIC_FINAL.xlsx` as the historical research baseline. It contains 1,224 orders and 490 historical survey responses. The workbook is read-only in the app.

## Live additions

New store checkouts continue to append to `data/demo_orders.csv`. New post-purchase feedback continues to append to `data/customer_feedback.csv`. The dashboard reads those files at runtime and adds only records not present in `data/legacy_demo_ids.json` and not already represented in the research workbook.

The legacy ID manifest was created from the existing CSV files when this integration was built. It excludes the 161 existing demo orders and 65 existing demo feedback rows from the research dashboard without editing either CSV file. New IDs created after this point are included.

## Feedback reporting detail

The historical workbook records survey response status and reported source, but does not contain star ratings or written comments. Therefore the dashboard adds its 490 historical responses to live feedback response/source totals. Average rating, rating distribution, and written customer comments use only live app submissions that actually contain those values.

## Refresh

Open Business Owner View → Marketing Dashboard and click **Refresh dashboard data** after a new checkout or feedback submission. The dashboard also reads the current CSV contents on each rerun.

## Verification performed

- Confirmed the supplied workbook is bundled byte-for-byte unchanged.
- Confirmed the existing order, feedback, campaign, and attribution-review CSV files are byte-for-byte unchanged.
- Confirmed the workbook loads as 1,224 orders, 1,224 tracking rows, and 34 campaign budget rows.
- Confirmed the historical workbook contains 490 survey responses.
- Integration test added one new order and one new feedback response in a temporary copy; dashboard data became 1,225 orders and 491 responses, and the order matched its saved campaign.
