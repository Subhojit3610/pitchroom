"""Form input handling."""
from datetime import date, timedelta

from app.models import Campaign


def test_budget_typed_with_indian_commas_is_saved_as_a_number(client, data, login):
    login("sponsora")
    today = date.today()
    client.post("/sponsor/campaigns/new", data={
        "title": "Winter jackets", "description": "Show the jackets outdoors.", "goals": "20K views",
        "niche": "Fashion", "visibility": "public", "budget": "3,00,000",
        "start_date": today.isoformat(), "end_date": (today + timedelta(days=30)).isoformat(),
    })
    campaign = Campaign.query.filter_by(title="Winter jackets").one()
    assert campaign.budget == 300_000
