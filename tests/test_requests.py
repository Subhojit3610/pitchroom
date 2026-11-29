"""Ad request negotiation (AdRequest.respond) and what flagging does to campaigns."""
import pytest

from app import db
from app.models import AdRequest, Influencer
from tests.conftest import make_user


def test_only_the_side_whose_turn_it_is_can_respond(data):
    request = data.request  # sent by the sponsor, so the influencer must reply
    with pytest.raises(ValueError, match="isn't your turn"):
        request.respond("sponsor", "accept")
    assert request.status == "pending"


def test_counter_offer_passes_the_turn_and_sets_the_agreed_amount(data):
    request = data.request
    request.respond("influencer", "counter", 30_000)
    assert request.status == "negotiating"
    assert request.awaiting == "sponsor"
    assert request.agreed_amount == 30_000  # the counter replaces the original ₹25,000

    request.respond("sponsor", "accept")
    assert request.status == "accepted"


def test_flagging_a_campaign_closes_open_requests_but_keeps_accepted_ones(client, data, login):
    other = Influencer(user=make_user("creator2", "influencer"), name="Second Creator",
                       category="Fashion", niche="Fashion", reach=5_000)
    accepted = AdRequest(campaign=data.campaign_a, influencer=other, message="Deal", requirements="1 post",
                         payment_amount=10_000, created_by="influencer", awaiting="sponsor", status="accepted")
    db.session.add_all([other, accepted])
    db.session.commit()

    login("admin")
    client.post(f"/admin/flag/campaign/{data.campaign_a.id}")

    assert data.campaign_a.flagged
    assert data.request.status == "closed"  # was pending
    assert accepted.status == "accepted"    # a finished deal is kept


def test_flagged_campaign_is_hidden_from_influencers(client, data, login):
    data.campaign_b.flagged = True
    db.session.commit()
    login("creator")
    assert "Campaign B" not in client.get("/influencer/campaigns").get_data(as_text=True)
    assert client.get(f"/influencer/campaigns/{data.campaign_b.id}").status_code == 404
