"""Shared test setup: a fresh in-memory app per test, a little demo data, and no network.

Nothing here reads .env or seed.py: every value the tests rely on is set below.
"""
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app import ai, create_app, db
from app.models import AdRequest, Campaign, Influencer, Sponsor, User
from config import Config

PASSWORD = "Test@1234"


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"  # in memory, so each test starts with an empty database
    WTF_CSRF_ENABLED = False
    GEMINI_API_KEY = "test-key"  # fake key so the AI code runs; Gemini itself is always mocked
    GEMINI_MODEL = "test-model"


@pytest.fixture(autouse=True)
def no_real_gemini(monkeypatch):
    """Fail any test that would create a real Gemini client (and so make a network call)."""
    def refuse(*args, **kwargs):
        raise AssertionError("A test tried to call the real Gemini API.")
    monkeypatch.setattr(ai.genai, "Client", refuse)


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        yield app


@pytest.fixture
def client(app):
    return app.test_client()


def make_user(username, role):
    user = User(username=username, role=role)
    user.set_password(PASSWORD)
    db.session.add(user)
    return user


def make_campaign(sponsor, title):
    today = date.today()
    campaign = Campaign(sponsor=sponsor, title=title, description="A test campaign.", niche="Fashion",
                        goals="10K views", budget=50_000, visibility="public",
                        start_date=today - timedelta(days=5), end_date=today + timedelta(days=25))
    db.session.add(campaign)
    return campaign


@pytest.fixture
def data(app):
    """Admin, two sponsors with one active campaign each, one influencer, and one pending request
    from sponsor A to the influencer (so it is the influencer's turn to reply)."""
    make_user("admin", "admin")
    sponsor_a = Sponsor(user=make_user("sponsora", "sponsor"), company_name="Sponsor A", industry="Fashion")
    sponsor_b = Sponsor(user=make_user("sponsorb", "sponsor"), company_name="Sponsor B", industry="Food")
    influencer = Influencer(user=make_user("creator", "influencer"), name="Test Creator",
                            category="Fashion", niche="Fashion", reach=20_000)
    db.session.add_all([sponsor_a, sponsor_b, influencer])
    campaign_a = make_campaign(sponsor_a, "Campaign A")
    campaign_b = make_campaign(sponsor_b, "Campaign B")
    request = AdRequest(campaign=campaign_a, influencer=influencer, message="Join us?", requirements="1 reel",
                        payment_amount=25_000, created_by="sponsor", awaiting="influencer")
    db.session.add(request)
    db.session.commit()
    return SimpleNamespace(sponsor_a=sponsor_a, sponsor_b=sponsor_b, influencer=influencer,
                           campaign_a=campaign_a, campaign_b=campaign_b, request=request)


@pytest.fixture
def login(client):
    """login("sponsora") logs that user in on the test client (admin uses the admin login page)."""
    def do_login(username, password=PASSWORD):
        url = "/admin/login" if username == "admin" else "/login"
        return client.post(url, data={"username": username, "password": password})
    return do_login


@pytest.fixture
def fake_gemini(monkeypatch):
    """Replace Gemini with a fake. Call it with reply="..." (the text Gemini sends back)
    or error=<exception> (raised instead of replying)."""
    def install(reply=None, error=None):
        class FakeModels:
            def generate_content(self, **kwargs):
                if error:
                    raise error
                return SimpleNamespace(text=reply)

        class FakeClient:
            def __init__(self, **kwargs):
                self.models = FakeModels()

        monkeypatch.setattr(ai.genai, "Client", FakeClient)
    return install
