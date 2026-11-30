"""Shared campaign sources and channel grouping."""

HISTORICAL = "Historical / Simulated campaigns"
APP_GENERATED = "App-generated campaigns"
ALL_CAMPAIGNS = "All campaigns"


def campaign_group(campaign):
    channel = (campaign.get("channel") or "Unknown").strip()
    if channel.casefold() in {"pop-up", "popup", "pop-up event", "popup event"}:
        return "Pop-up Event"
    if channel.casefold() == "offline event":
        name = (campaign.get("campaign_name") or "").casefold()
        if "farmers market" in name:
            return "Farmers Market"
        if "pop-up" in name or "popup" in name:
            return "Pop-up Event"
        return "Other Offline Event"
    return channel
