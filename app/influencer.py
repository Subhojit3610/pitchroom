from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

from . import db
from .models import NICHES, PLATFORMS, AdRequest, Campaign, Sponsor
from .utils import parse_int, parse_text, role_required, safe_next, status_counts

bp = Blueprint("influencer", __name__)


def me():
    return current_user.influencer


def open_campaigns():
    """Public, unflagged campaigns of unflagged sponsors that haven't ended."""
    return (Campaign.query.join(Sponsor)
            .filter(Campaign.visibility == "public", Campaign.flagged.is_(False),
                    Sponsor.flagged.is_(False), Campaign.end_date >= date.today()))


def own_request(request_id):
    req = db.get_or_404(AdRequest, request_id)
    if req.influencer_id != me().id:
        abort(403)
    return req


@bp.route("/")
@role_required("influencer")
def home():
    inf = me()
    reqs = inf.ad_requests
    accepted = [r for r in reqs if r.status == "accepted"]
    needs_reply = [r for r in reqs if r.is_open and r.awaiting == "influencer" and r.campaign.accepts_requests]
    # acceptance rate = accepted / (accepted + rejected); open and admin-closed requests don't count
    decided = [r for r in reqs if r.status in ("accepted", "rejected")]
    pitched = {r.campaign_id for r in reqs}
    suggested = [c for c in open_campaigns().filter(Campaign.niche == inf.niche)
                 .order_by(Campaign.budget.desc()).limit(8) if c.id not in pitched][:4]
    stats = {
        "earnings": sum(r.agreed_amount for r in accepted),
        "active": sum(r.campaign.state == "active" for r in accepted),
        "needs_reply": len(needs_reply),
        "acceptance": round(100 * len(accepted) / len(decided)) if decided else None,
    }
    return render_template("influencer/home.html", inf=inf, stats=stats, needs_reply=needs_reply,
                           suggested=suggested, deals=accepted[:5])


@bp.route("/campaigns")
@role_required("influencer")
def campaigns():
    q = request.args.get("q", "").strip()
    niche = request.args.get("niche", "")
    min_budget = request.args.get("min_budget", type=int) or 0
    sort = request.args.get("sort", "newest")
    query = open_campaigns().filter(Campaign.budget >= min_budget)
    if niche:
        query = query.filter(Campaign.niche == niche)
    if q:
        query = query.filter(Campaign.title.ilike(f"%{q}%") | Campaign.description.ilike(f"%{q}%"))
    order = {"budget": Campaign.budget.desc(), "ending": Campaign.end_date.asc()}.get(sort, Campaign.created_at.desc())
    pitched = {r.campaign_id: r for r in me().ad_requests}
    return render_template("influencer/campaigns.html", campaigns=query.order_by(order).all(), pitched=pitched,
                           niches=NICHES, q=q, niche=niche, min_budget=min_budget, sort=sort)


@bp.route("/campaigns/<int:campaign_id>", methods=["GET", "POST"])
@role_required("influencer")
def campaign_detail(campaign_id):
    campaign = db.get_or_404(Campaign, campaign_id)
    existing = next((r for r in me().ad_requests if r.campaign_id == campaign.id), None)
    is_open = open_campaigns().filter(Campaign.id == campaign.id).first() is not None
    # Open campaigns are visible to everyone. Others (private or ended) only to influencers who
    # already have a request on them, so an invited influencer can read the brief. Flagged never.
    visible = is_open or (existing and not campaign.flagged and not campaign.sponsor.flagged)
    if not visible:
        abort(404)
    can_pitch = is_open and not existing
    errors = []
    if request.method == "POST" and can_pitch:
        f = request.form
        amount = parse_int(f.get("payment_amount"), "Your fee", errors, minimum=1)
        message = parse_text(f.get("message"), "Message", errors, 2000)
        requirements = parse_text(f.get("requirements"), "Deliverables", errors, 1000, required=False)
        if not errors:
            db.session.add(AdRequest(campaign_id=campaign.id, influencer_id=me().id, message=message,
                                     requirements=requirements or "To be agreed",
                                     payment_amount=amount, created_by="influencer", awaiting="sponsor"))
            try:
                db.session.commit()
                flash(f"Pitch sent to {campaign.sponsor.company_name.rstrip('.')}.", "success")
            except IntegrityError:  # unique (campaign, influencer): e.g. the form was submitted twice
                db.session.rollback()
                flash("You already have a request for this campaign.", "error")
            return redirect(url_for("influencer.request_list"))
    return render_template("influencer/campaign_detail.html", campaign=campaign, existing=existing,
                           can_pitch=can_pitch, errors=errors, form=request.form)


@bp.route("/requests")
@role_required("influencer")
def request_list():
    status = request.args.get("status", "all")
    items = sorted(me().ad_requests, key=lambda r: r.updated_at, reverse=True)
    counts = status_counts(items)
    shown = [r for r in items if status == "all" or r.status == status]
    return render_template("influencer/requests.html", requests=shown, status=status, counts=counts, total=len(items))


@bp.route("/requests/<int:request_id>/respond", methods=["POST"])
@role_required("influencer")
def request_respond(request_id):
    req = own_request(request_id)
    errors = []
    amount = parse_int(request.form.get("amount"), "Counter-offer", errors, 1) if request.form.get("action") == "counter" else None
    try:
        if errors:
            raise ValueError(errors[0])
        req.respond("influencer", request.form.get("action"), amount)
        db.session.commit()
        flash({"accepted": "Deal accepted. The sponsor has been notified.", "rejected": "Request declined.",
               "negotiating": "Counter-offer sent."}[req.status], "success")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(safe_next(url_for("influencer.request_list")))


@bp.route("/requests/<int:request_id>/withdraw", methods=["POST"])
@role_required("influencer")
def request_withdraw(request_id):
    req = own_request(request_id)
    if req.created_by != "influencer" or req.status != "pending":
        flash("Only your own pitches that are still pending can be withdrawn.", "error")
    else:
        db.session.delete(req)
        db.session.commit()
        flash("Pitch withdrawn.", "success")
    return redirect(url_for("influencer.request_list"))


@bp.route("/profile", methods=["GET", "POST"])
@role_required("influencer")
def profile():
    inf = me()
    errors = []
    if request.method == "POST":
        f = request.form
        name = parse_text(f.get("name"), "Display name", errors, 120)
        category = parse_text(f.get("category"), "Content focus", errors, 80, required=False)
        bio = parse_text(f.get("bio"), "Bio", errors, 500, required=False)
        reach = parse_int(f.get("reach"), "Followers", errors)
        if f.get("niche") not in NICHES or f.get("platform") not in PLATFORMS:
            errors.append("Choose a niche and a platform.")
        if not errors:
            inf.name, inf.niche, inf.platform = name, f["niche"], f["platform"]
            inf.category = category or f["niche"]
            inf.reach, inf.bio = reach, bio
            db.session.commit()
            flash("Profile saved.", "success")
            return redirect(url_for("influencer.profile"))
    return render_template("influencer/profile.html", inf=inf, errors=errors, niches=NICHES, platforms=PLATFORMS)
