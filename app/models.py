from datetime import date, datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from . import db

REQUEST_STATUSES = ("pending", "negotiating", "accepted", "rejected", "closed")  # closed = closed by admin
NICHES = ["Fashion", "Beauty", "Food", "Travel", "Fitness", "Tech", "Gaming", "Finance", "Education", "Lifestyle"]
PLATFORMS = ["Instagram", "YouTube", "X", "LinkedIn"]


def utcnow():
    """Current UTC time without tzinfo. SQLite drops the timezone on save, so stored and new values
    stay comparable (sorting a mix of aware and naive datetimes raises TypeError)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    sponsor = db.relationship("Sponsor", back_populates="user", uselist=False, cascade="all, delete-orphan")
    influencer = db.relationship("Influencer", back_populates="user", uselist=False, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def profile(self):
        return self.sponsor if self.role == "sponsor" else self.influencer if self.role == "influencer" else None

    @property
    def is_flagged(self):
        return bool(self.profile and self.profile.flagged)

    @property
    def display_name(self):
        if self.role == "sponsor" and self.sponsor:
            return self.sponsor.company_name
        if self.role == "influencer" and self.influencer:
            return self.influencer.name
        return "Platform admin"


class Sponsor(db.Model):
    __tablename__ = "sponsors"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    company_name = db.Column(db.String(120), nullable=False)
    industry = db.Column(db.String(80), nullable=False)
    budget = db.Column(db.Integer, nullable=False, default=0)  # annual marketing budget, INR
    flagged = db.Column(db.Boolean, default=False, nullable=False)

    user = db.relationship("User", back_populates="sponsor")
    campaigns = db.relationship("Campaign", back_populates="sponsor", cascade="all, delete-orphan",
                                order_by="Campaign.start_date.desc()")


class Influencer(db.Model):
    __tablename__ = "influencers"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    name = db.Column(db.String(120), nullable=False)
    platform = db.Column(db.String(30), nullable=False, default="Instagram")
    category = db.Column(db.String(80), nullable=False)
    niche = db.Column(db.String(80), nullable=False)
    reach = db.Column(db.Integer, nullable=False, default=0)  # followers / subscribers
    bio = db.Column(db.String(500), default="")
    flagged = db.Column(db.Boolean, default=False, nullable=False)

    user = db.relationship("User", back_populates="influencer")
    ad_requests = db.relationship("AdRequest", back_populates="influencer", cascade="all, delete-orphan")


class Campaign(db.Model):
    __tablename__ = "campaigns"
    id = db.Column(db.Integer, primary_key=True)
    sponsor_id = db.Column(db.Integer, db.ForeignKey("sponsors.id"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    niche = db.Column(db.String(80), nullable=False)
    goals = db.Column(db.String(300), nullable=False)
    budget = db.Column(db.Integer, nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    visibility = db.Column(db.String(10), nullable=False, default="public")  # public / private
    flagged = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    sponsor = db.relationship("Sponsor", back_populates="campaigns")
    ad_requests = db.relationship("AdRequest", back_populates="campaign", cascade="all, delete-orphan",
                                  order_by="AdRequest.created_at.desc()")

    @property
    def state(self):
        today = date.today()
        if today < self.start_date:
            return "upcoming"
        return "active" if today <= self.end_date else "completed"

    @property
    def progress(self):
        """Share of the campaign period that has passed, 0-100."""
        total = (self.end_date - self.start_date).days
        if total <= 0:
            return 100 if date.today() >= self.end_date else 0
        passed = (date.today() - self.start_date).days
        return max(0, min(100, round(100 * passed / total)))

    @property
    def accepts_requests(self):
        """New requests and replies are allowed only while the campaign and its sponsor are in good standing."""
        return not self.flagged and not self.sponsor.flagged and self.state != "completed"

    @property
    def closed_reason(self):
        """Short hint shown instead of the reply buttons when accepts_requests is False."""
        return "Campaign on hold" if self.flagged or self.sponsor.flagged else "Campaign ended"

    @property
    def committed(self):
        return sum(r.agreed_amount for r in self.ad_requests if r.status == "accepted")

    @property
    def accepted_count(self):
        """Accepted deals; a campaign with any can't be deleted, so both sides keep the record."""
        return sum(r.status == "accepted" for r in self.ad_requests)


class AdRequest(db.Model):
    __tablename__ = "ad_requests"
    # one request per influencer per campaign, enforced by the database as well as the views
    __table_args__ = (db.UniqueConstraint("campaign_id", "influencer_id", name="uq_request_campaign_influencer"),)
    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey("campaigns.id"), nullable=False)
    influencer_id = db.Column(db.Integer, db.ForeignKey("influencers.id"), nullable=False)
    message = db.Column(db.Text, nullable=False)
    requirements = db.Column(db.Text, nullable=False)
    payment_amount = db.Column(db.Integer, nullable=False)       # offered amount, INR
    counter_amount = db.Column(db.Integer)                         # set when someone counters
    status = db.Column(db.String(20), nullable=False, default="pending")
    created_by = db.Column(db.String(20), nullable=False)          # "sponsor" or "influencer"
    awaiting = db.Column(db.String(20), nullable=False)            # whose reply is pending
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    campaign = db.relationship("Campaign", back_populates="ad_requests")
    influencer = db.relationship("Influencer", back_populates="ad_requests")

    @property
    def agreed_amount(self):
        return self.counter_amount if self.counter_amount is not None else self.payment_amount

    @property
    def is_open(self):
        return self.status in ("pending", "negotiating")

    def respond(self, side, action, amount=None):
        """side = 'sponsor' or 'influencer'. Only the side whose reply is awaited can act."""
        if not self.is_open or self.awaiting != side:
            raise ValueError("It isn't your turn to respond to this request.")
        if not self.campaign.accepts_requests:
            raise ValueError("This campaign is no longer taking requests.")
        if action == "accept":
            self.status = "accepted"
        elif action == "reject":
            self.status = "rejected"
        elif action == "counter":
            if amount is None or amount <= 0:
                raise ValueError("Enter a counter-offer amount above zero.")
            self.counter_amount = amount
            self.status = "negotiating"
            self.awaiting = "influencer" if side == "sponsor" else "sponsor"
        else:
            raise ValueError("Unknown action.")

    def close(self):
        """Used by the admin when flagging: open requests end as 'closed' (not 'rejected')."""
        if self.is_open:
            self.status = "closed"
