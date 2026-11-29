"""The two AI features with Gemini replaced by a fake (see fake_gemini in conftest.py)."""
import json

import pytest
from google.genai import errors

from app.ai import AIError, check_campaign, draft_campaign_brief


def test_brief_writer_returns_a_validated_draft(app, fake_gemini):
    fake_gemini(reply=json.dumps({"title": "Monsoon sneakers", "description": "Show them in the rain.",
                                  "goals": "50K views, 500 site visits", "niche": "Fashion"}))
    brief = draft_campaign_brief("Canvas sneakers", "College students", "Launch")
    assert brief.title == "Monsoon sneakers"
    assert brief.niche == "Fashion"


def test_gemini_rate_limit_becomes_a_friendly_error(app, fake_gemini):
    fake_gemini(error=errors.ClientError(429, {"error": {"message": "Resource exhausted"}}))
    with pytest.raises(AIError, match="rate limit was reached"):
        draft_campaign_brief("Canvas sneakers", "College students", "Launch")


@pytest.mark.parametrize("reply", [
    "Sorry, I can't help with that.",                       # not JSON at all
    json.dumps({"risk": "maybe", "reasons": ["Unclear"]}),  # JSON, but not an allowed risk level
])
def test_moderation_check_rejects_an_unusable_reply(data, fake_gemini, reply):
    fake_gemini(reply=reply)
    with pytest.raises(AIError, match="wasn't usable"):
        check_campaign(data.campaign_a)


def test_moderation_check_route_returns_the_suggestion_and_saves_nothing(client, data, login, fake_gemini):
    fake_gemini(reply=json.dumps({"risk": "high", "reasons": ["Promises guaranteed returns."]}))
    login("admin")
    response = client.post(f"/admin/campaigns/{data.campaign_a.id}/ai-check", json={})
    assert response.status_code == 200
    assert response.get_json() == {"risk": "high", "reasons": ["Promises guaranteed returns."]}
    assert not data.campaign_a.flagged  # only a suggestion: the admin still decides
