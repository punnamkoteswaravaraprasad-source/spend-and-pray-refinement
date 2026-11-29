import csv
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import attribution_engine
import live_data


class LiveDataIntegrationTests(unittest.TestCase):
    def test_research_baseline_and_new_order_feedback_are_combined_without_seed_duplicates(self):
        project = Path(__file__).resolve().parents[1]
        source_data = project / "data"
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            for filename in ("demo_orders.csv", "customer_feedback.csv", "campaigns.csv", "attribution_reviews.csv"):
                source = source_data / filename
                if source.exists():
                    shutil.copy2(source, temp / filename)

            with (temp / "campaigns.csv").open(encoding="utf-8-sig", newline="") as campaign_file:
                campaign = next(csv.DictReader(campaign_file))
            order = {
                "order_id": "TEST-LIVE-ORDER-001",
                "order_date": "2026-11-28T20:00:00+00:00",
                "customer_name": "Test Customer",
                "customer_email": "",
                "items": "Classic Red x1",
                "order_total": "12.50",
                "promo_code": campaign["promo_code"],
                "campaign_id": campaign["campaign_id"],
                "utm_source": campaign.get("utm_source", ""),
                "utm_medium": campaign.get("utm_medium", ""),
                "utm_campaign": campaign.get("utm_campaign", ""),
                "match_status": "Pending",
            }
            with (temp / "demo_orders.csv").open("a", newline="", encoding="utf-8") as handle:
                csv.DictWriter(handle, fieldnames=list(order)).writerow(order)

            feedback = {
                "feedback_id": "TEST-LIVE-FEEDBACK-001",
                "order_id": order["order_id"],
                "submitted_at": "2026-11-28T20:05:00+00:00",
                "reported_source": "Influencer / Content Creator",
                "source_details": "Test source",
                "shopping_rating": "5",
                "customer_feedback": "Great sauce",
            }
            with (temp / "customer_feedback.csv").open("a", newline="", encoding="utf-8") as handle:
                csv.DictWriter(handle, fieldnames=list(feedback)).writerow(feedback)

            patches = (
                patch.object(live_data, "ORDERS_FILE", temp / "demo_orders.csv"),
                patch.object(live_data, "FEEDBACK_FILE", temp / "customer_feedback.csv"),
                patch.object(live_data, "CAMPAIGNS_FILE", temp / "campaigns.csv"),
                patch.object(attribution_engine, "ORDERS_FILE", temp / "demo_orders.csv"),
                patch.object(attribution_engine, "CAMPAIGNS_FILE", temp / "campaigns.csv"),
                patch.object(attribution_engine, "DATA_DIR", temp),
            )
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
                tables = live_data.load_baseline_tables()
                baseline_ids = set(tables["FACT_ORDER"]["Order_ID"].astype(str))
                new_orders = live_data.load_new_orders(baseline_ids)
                orders, responses = live_data.load_feedback_context()

            self.assertEqual(len(tables["FACT_ORDER"]), 1224)
            self.assertEqual(len(new_orders), 1)
            self.assertEqual(new_orders[0]["order_id"], order["order_id"])
            self.assertEqual(new_orders[0]["status"], "Matched")
            self.assertEqual(len(orders), 1225)
            self.assertEqual(len(responses), 491)
            self.assertIn(feedback["feedback_id"], {row.get("feedback_id") for row in responses})


if __name__ == "__main__":
    unittest.main()
