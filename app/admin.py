from flask import Blueprint, flash, redirect, render_template, request, url_for

from . import db
from .models import REQUEST_STATUSES, AdRequest, Campaign, Influencer, Sponsor
from .utils import role_required, safe_next

bp = Blueprint("admin", __name__)


@bp.route("/")
@role_required("admin")
def home():
    campaigns = Campaign.query.all()
    requests = AdRequest.query.all()
    stats = {
        "sponsors": Sponsor.query.count(),
        "influencers": Influencer.query.count(),
        "campaigns": len(campaigns),
        "active": sum(c.state == "active" for c in campaigns),
        "requests": len(requests),
        "deal_value": sum(r.agreed_amount for r in requests if r.status == "accepted"),
        "flagged": (Sponsor.query.filter_by(flagged=True).count() + Influencer.query.filter_by(flagged=True).count()
                    + Campaign.query.filter_by(flagged=True).count()),
    }
    counts = {s: sum(r.status == s for r in requests) for s in REQUEST_STATUSES}
    recent = Campaign.query.order_by(Campaign.created_at.desc()).limit(6).all()
    return render_template("admin/home.html", stats=stats, counts=counts, recent=recent)


@bp.route("/users")
@role_required("admin")
def users():
    tab = request.args.get("tab", "influencers")
    return render_template("admin/users.html", tab=tab,
                           influencers=Influencer.query.order_by(Influencer.flagged.desc(), Influencer.name).all(),
                           sponsors=Sponsor.query.order_by(Sponsor.flagged.desc(), Sponsor.company_name).all())


@bp.route("/campaigns")
@role_required("admin")
def campaigns():
    return render_template("admin/campaigns.html",
                           campaigns=Campaign.query.order_by(Campaign.flagged.desc(), Campaign.start_date.desc()).all())


@bp.route("/campaigns/<int:campaign_id>")
@role_required("admin")
def campaign_detail(campaign_id):
    return render_template("admin/campaign_detail.html", campaign=db.get_or_404(Campaign, campaign_id))


MODELS = {"sponsor": Sponsor, "influencer": Influencer, "campaign": Campaign}


def open_requests_of(kind, item):
    if kind == "sponsor":
        requests = [r for c in item.campaigns for r in c.ad_requests]
    else:  # influencers and campaigns both have .ad_requests
        requests = item.ad_requests
    return [r for r in requests if r.is_open]


@bp.route("/flag/<kind>/<int:item_id>", methods=["POST"])
@role_required("admin")
def toggle_flag(kind, item_id):
    model = MODELS.get(kind)
    if not model:
        return redirect(url_for("admin.home"))
    item = db.get_or_404(model, item_id)
    item.flagged = not item.flagged
    if item.flagged:
        # Flagging closes the open requests that involve this user or campaign, so no deal can be
        # accepted while it is on hold. Restoring does not reopen them.
        for r in open_requests_of(kind, item):
            r.close()
    db.session.commit()
    label = getattr(item, "company_name", None) or getattr(item, "name", None) or item.title
    flash(f"{label} {'flagged' if item.flagged else 'restored'}.")
    return redirect(safe_next(url_for("admin.users")))
