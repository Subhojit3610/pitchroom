"""Login, roles, flagged users and ownership."""
from app import db


def test_wrong_password_does_not_log_in(client, data, login):
    response = login("sponsora", password="wrong-password")
    assert "Incorrect username or password." in response.get_data(as_text=True)
    # still logged out: a sponsor page sends us to the login page
    assert client.get("/sponsor/").headers["Location"].startswith("/login")


def test_influencer_cannot_open_sponsor_pages(client, data, login):
    login("creator")
    assert client.get("/sponsor/").status_code == 403


def test_flagged_sponsor_sees_the_blocked_page(client, data, login):
    data.sponsor_a.flagged = True
    db.session.commit()
    login("sponsora")
    response = client.get("/sponsor/")
    assert response.status_code == 403
    assert "Account on hold" in response.get_data(as_text=True)


def test_sponsor_cannot_open_another_sponsors_campaign(client, data, login):
    login("sponsorb")
    assert client.get(f"/sponsor/campaigns/{data.campaign_a.id}").status_code == 403
