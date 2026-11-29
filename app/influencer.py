from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from . import db
from .auth import NICHES, PLATFORMS
from .models import AdRequest, Campaign, Sponsor
from .utils import parse_int, role_required, safe_next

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
    needs_reply = [r for r in reqs if r.is_open and r.awaiting == "influencer"]
    pitched = {r.campaign_id for r in reqs}
    suggested = [c for c in open_campaigns().filter(Campaign.niche == inf.niche)
                 .order_by(Campaign.budget.desc()).limit(8) if c.id not in pitched][:4]
    stats = {
        "earnings": sum(r.agreed_amount for r in accepted),
        "active": sum(r.campaign.state == "active" for r in accepted),
        "needs_reply": len(needs_reply),
        "acceptance": round(100 * len(accepted) / sum(r.status in ("accepted", "rejected") for r in reqs))
                      if any(r.status in ("accepted", "rejected") for r in reqs) else None,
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
    campaign = open_campaigns().filter(Campaign.id == campaign_id).first_or_404()
    existing = next((r for r in me().ad_requests if r.campaign_id == campaign.id), None)
    errors = []
    if request.method == "POST" and not existing:
        f = request.form
        amount = parse_int(f.get("payment_amount"), "Your fee", errors, minimum=1)
        if not f.get("message", "").strip():
            errors.append("Tell the sponsor why you're a good fit.")
        if not errors:
            db.session.add(AdRequest(campaign_id=campaign.id, influencer_id=me().id, message=f["message"].strip(),
                                     requirements=f.get("requirements", "").strip() or "To be agreed",
                                     payment_amount=amount, created_by="influencer", awaiting="sponsor"))
            db.session.commit()
            flash(f"Pitch sent to {campaign.sponsor.company_name.rstrip('.')}.")
            return redirect(url_for("influencer.requests"))
    return render_template("influencer/campaign_detail.html", campaign=campaign, existing=existing,
                           errors=errors, form=request.form)


@bp.route("/requests")
@role_required("influencer")
def requests():
    status = request.args.get("status", "all")
    items = sorted(me().ad_requests, key=lambda r: r.updated_at, reverse=True)
    counts = {s: sum(r.status == s for r in items) for s in ("pending", "negotiating", "accepted", "rejected")}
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
               "negotiating": "Counter-offer sent."}[req.status])
    except ValueError as e:
        flash(str(e))
    return redirect(safe_next(url_for("influencer.requests")))


@bp.route("/requests/<int:request_id>/withdraw", methods=["POST"])
@role_required("influencer")
def request_withdraw(request_id):
    req = own_request(request_id)
    if req.created_by != "influencer" or req.status != "pending":
        flash("Only your own pitches that are still pending can be withdrawn.")
    else:
        db.session.delete(req)
        db.session.commit()
        flash("Pitch withdrawn.")
    return redirect(url_for("influencer.requests"))


@bp.route("/profile", methods=["GET", "POST"])
@role_required("influencer")
def profile():
    inf = me()
    errors = []
    if request.method == "POST":
        f = request.form
        reach = parse_int(f.get("reach"), "Followers", errors)
        if not f.get("name", "").strip():
            errors.append("Display name is required.")
        if f.get("niche") not in NICHES or f.get("platform") not in PLATFORMS:
            errors.append("Choose a niche and a platform.")
        if not errors:
            inf.name, inf.niche, inf.platform = f["name"].strip(), f["niche"], f["platform"]
            inf.category = f.get("category", "").strip() or f["niche"]
            inf.reach, inf.bio = reach, f.get("bio", "").strip()[:500]
            db.session.commit()
            flash("Profile saved.")
            return redirect(url_for("influencer.profile"))
    return render_template("influencer/profile.html", inf=inf, errors=errors, niches=NICHES, platforms=PLATFORMS)
