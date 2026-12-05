from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

from . import db
from .ai import AIError, draft_campaign_brief
from .models import NICHES, AdRequest, Campaign, Influencer
from .utils import parse_date, parse_int, parse_text, role_required, safe_next, status_counts

bp = Blueprint("sponsor", __name__)


def me():
    return current_user.sponsor


def own_campaign(campaign_id):
    campaign = db.get_or_404(Campaign, campaign_id)
    if campaign.sponsor_id != me().id:
        abort(403)
    return campaign


def own_request(request_id):
    req = db.get_or_404(AdRequest, request_id)
    if req.campaign.sponsor_id != me().id:
        abort(403)
    return req


@bp.route("/")
@role_required("sponsor")
def home():
    sponsor = me()
    campaigns = sponsor.campaigns
    all_requests = [r for c in campaigns for r in c.ad_requests]
    needs_reply = [r for r in all_requests if r.is_open and r.awaiting == "sponsor" and r.campaign.accepts_requests]
    niches = {c.niche for c in campaigns}
    suggested = (Influencer.query.filter(Influencer.flagged.is_(False), Influencer.niche.in_(niches))
                 .order_by(Influencer.reach.desc()).limit(4).all() if niches else [])
    stats = {
        "campaigns": len(campaigns),
        "public": sum(c.visibility == "public" for c in campaigns),
        "active": sum(c.state == "active" for c in campaigns),
        "needs_reply": len(needs_reply),
        "committed": sum(c.committed for c in campaigns),
        "budget": sum(c.budget for c in campaigns),
    }
    return render_template("sponsor/home.html", sponsor=sponsor, campaigns=campaigns[:6], stats=stats,
                           counts=status_counts(all_requests), needs_reply=needs_reply[:5], suggested=suggested)


@bp.route("/campaigns")
@role_required("sponsor")
def campaigns():
    state = request.args.get("state", "all")
    items = me().campaigns
    shown = [c for c in items if state == "all" or c.state == state]
    tab_counts = {s: sum(c.state == s for c in items) for s in ("active", "upcoming", "completed")}
    return render_template("sponsor/campaigns.html", campaigns=shown, state=state, tab_counts=tab_counts, total=len(items))


def _campaign_from_form(form, campaign):
    errors = []
    campaign.title = parse_text(form.get("title"), "Title", errors, 120)
    campaign.description = parse_text(form.get("description"), "Description", errors, 2000)
    campaign.goals = parse_text(form.get("goals"), "Goals", errors, 300)
    campaign.niche = form.get("niche", "")
    campaign.visibility = "private" if form.get("visibility") == "private" else "public"
    campaign.budget = parse_int(form.get("budget"), "Budget", errors, minimum=1)
    campaign.start_date = parse_date(form.get("start_date"), "Start date", errors)
    campaign.end_date = parse_date(form.get("end_date"), "End date", errors)
    if campaign.niche not in NICHES:
        errors.append("Choose a niche.")
    if campaign.start_date and campaign.end_date and campaign.start_date > campaign.end_date:
        errors.append("The end date must be on or after the start date.")
    return errors


@bp.route("/campaigns/new", methods=["GET", "POST"])
@role_required("sponsor")
def campaign_new():
    campaign = Campaign(sponsor_id=me().id)
    errors = []
    if request.method == "POST":
        errors = _campaign_from_form(request.form, campaign)
        if not errors:
            db.session.add(campaign)
            db.session.commit()
            flash("Campaign created. Next, invite influencers to it.", "success")
            return redirect(url_for("sponsor.campaign_detail", campaign_id=campaign.id))
    return render_template("sponsor/campaign_form.html", campaign=campaign, errors=errors, niches=NICHES,
                           form=request.form, is_new=True)


@bp.route("/campaigns/<int:campaign_id>/edit", methods=["GET", "POST"])
@role_required("sponsor")
def campaign_edit(campaign_id):
    campaign = own_campaign(campaign_id)
    errors = []
    if request.method == "POST":
        errors = _campaign_from_form(request.form, campaign)
        if not errors:
            db.session.commit()
            flash("Campaign updated.", "success")
            return redirect(url_for("sponsor.campaign_detail", campaign_id=campaign.id))
        db.session.rollback()
    return render_template("sponsor/campaign_form.html", campaign=campaign, errors=errors, niches=NICHES,
                           form=request.form, is_new=False)


@bp.route("/campaigns/ai-draft", methods=["POST"])
@role_required("sponsor")
def campaign_ai_draft():
    """JSON endpoint for the "Draft with AI" box: returns a draft brief, saves nothing."""
    if not current_app.config.get("GEMINI_API_KEY"):
        return jsonify(error="Add GEMINI_API_KEY to .env to enable AI drafts."), 503  # AI switched off
    data = request.get_json(silent=True) or {}
    errors = []
    product = parse_text(data.get("product"), "Product", errors, 200)
    audience = parse_text(data.get("audience"), "Audience", errors, 200)
    goal = parse_text(data.get("goal"), "Goal", errors, 200)
    if errors:
        return jsonify(error=" ".join(errors)), 400
    try:
        brief = draft_campaign_brief(product, audience, goal)
    except AIError as e:
        return jsonify(error=str(e)), 502  # Gemini failed or sent an unusable reply
    return jsonify(brief.model_dump())


@bp.route("/campaigns/<int:campaign_id>/delete", methods=["POST"])
@role_required("sponsor")
def campaign_delete(campaign_id):
    campaign = own_campaign(campaign_id)
    if campaign.accepted_count:
        flash(f"This campaign has {campaign.accepted_count} accepted deal(s), so it can't be deleted.", "error")
        return redirect(url_for("sponsor.campaign_detail", campaign_id=campaign.id))
    db.session.delete(campaign)  # its ad requests are deleted too (cascade)
    db.session.commit()
    flash(f"Deleted “{campaign.title}” and its ad requests.", "success")
    return redirect(url_for("sponsor.campaigns"))


@bp.route("/campaigns/<int:campaign_id>")
@role_required("sponsor")
def campaign_detail(campaign_id):
    campaign = own_campaign(campaign_id)
    return render_template("sponsor/campaign_detail.html", campaign=campaign,
                           counts=status_counts(campaign.ad_requests))


@bp.route("/campaigns/<int:campaign_id>/invite")
@role_required("sponsor")
def invite(campaign_id):
    campaign = own_campaign(campaign_id)
    q = request.args.get("q", "").strip()
    niche = request.args.get("niche", campaign.niche)
    min_reach = request.args.get("min_reach", type=int) or 0
    query = Influencer.query.filter(Influencer.flagged.is_(False), Influencer.reach >= min_reach)
    if niche:
        query = query.filter(Influencer.niche == niche)
    if q:
        query = query.filter(Influencer.name.ilike(f"%{q}%"))
    already = {r.influencer_id for r in campaign.ad_requests}
    return render_template("sponsor/invite.html", campaign=campaign, influencers=query.order_by(Influencer.reach.desc()).all(),
                           already=already, niches=NICHES, q=q, niche=niche, min_reach=min_reach)


@bp.route("/campaigns/<int:campaign_id>/invite/<int:influencer_id>", methods=["GET", "POST"])
@role_required("sponsor")
def request_new(campaign_id, influencer_id):
    campaign = own_campaign(campaign_id)
    influencer = db.get_or_404(Influencer, influencer_id)
    if influencer.flagged:
        abort(404)
    if not campaign.accepts_requests:
        flash("This campaign isn't taking new requests (it has ended or is on hold).", "error")
        return redirect(url_for("sponsor.campaign_detail", campaign_id=campaign.id))
    if any(r.influencer_id == influencer.id for r in campaign.ad_requests):
        flash(f"{influencer.name} already has a request for this campaign.", "error")
        return redirect(url_for("sponsor.campaign_detail", campaign_id=campaign.id))
    errors = []
    if request.method == "POST":
        f = request.form
        amount = parse_int(f.get("payment_amount"), "Payment", errors, minimum=1)
        message = parse_text(f.get("message"), "Message", errors, 2000)
        requirements = parse_text(f.get("requirements"), "Deliverables", errors, 1000)
        if not errors:
            db.session.add(AdRequest(campaign_id=campaign.id, influencer_id=influencer.id, message=message,
                                     requirements=requirements, payment_amount=amount,
                                     created_by="sponsor", awaiting="influencer"))
            try:
                db.session.commit()
                flash(f"Request sent to {influencer.name}.", "success")
            except IntegrityError:  # unique (campaign, influencer): e.g. the form was submitted twice
                db.session.rollback()
                flash(f"{influencer.name} already has a request for this campaign.", "error")
            return redirect(url_for("sponsor.campaign_detail", campaign_id=campaign.id))
    return render_template("sponsor/request_form.html", campaign=campaign, influencer=influencer,
                           errors=errors, form=request.form, req=None)


@bp.route("/requests/<int:request_id>/edit", methods=["GET", "POST"])
@role_required("sponsor")
def request_edit(request_id):
    req = own_request(request_id)
    if not (req.status == "pending" and req.created_by == "sponsor"):
        flash("Only requests you sent that are still pending can be edited.", "error")
        return redirect(url_for("sponsor.campaign_detail", campaign_id=req.campaign_id))
    errors = []
    if request.method == "POST":
        f = request.form
        amount = parse_int(f.get("payment_amount"), "Payment", errors, minimum=1)
        message = parse_text(f.get("message"), "Message", errors, 2000)
        requirements = parse_text(f.get("requirements"), "Deliverables", errors, 1000)
        if not errors:
            req.message, req.requirements, req.payment_amount = message, requirements, amount
            db.session.commit()
            flash("Request updated.", "success")
            return redirect(url_for("sponsor.campaign_detail", campaign_id=req.campaign_id))
    return render_template("sponsor/request_form.html", campaign=req.campaign, influencer=req.influencer,
                           errors=errors, form=request.form, req=req)


@bp.route("/requests/<int:request_id>/delete", methods=["POST"])
@role_required("sponsor")
def request_delete(request_id):
    req = own_request(request_id)
    campaign_id = req.campaign_id
    # same rule as request_edit: accepted deals and influencer pitches can't be deleted
    if not (req.status == "pending" and req.created_by == "sponsor"):
        flash("Only requests you sent that are still pending can be withdrawn.", "error")
        return redirect(url_for("sponsor.campaign_detail", campaign_id=campaign_id))
    db.session.delete(req)
    db.session.commit()
    flash("Request withdrawn.", "success")
    return redirect(url_for("sponsor.campaign_detail", campaign_id=campaign_id))


@bp.route("/requests/<int:request_id>/respond", methods=["POST"])
@role_required("sponsor")
def request_respond(request_id):
    req = own_request(request_id)
    errors = []
    amount = parse_int(request.form.get("amount"), "Counter-offer", errors, 1) if request.form.get("action") == "counter" else None
    try:
        if errors:
            raise ValueError(errors[0])
        req.respond("sponsor", request.form.get("action"), amount)
        db.session.commit()
        flash({"accepted": "Deal accepted.", "rejected": "Request declined.",
               "negotiating": "Counter-offer sent."}[req.status], "success")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(safe_next(url_for("sponsor.campaign_detail", campaign_id=req.campaign_id)))


@bp.route("/requests")
@role_required("sponsor")
def request_list():
    status = request.args.get("status", "all")
    items = [r for c in me().campaigns for r in c.ad_requests]
    items.sort(key=lambda r: r.updated_at, reverse=True)
    shown = [r for r in items if status == "all" or r.status == status]
    return render_template("sponsor/requests.html", requests=shown, status=status,
                           counts=status_counts(items), total=len(items))


@bp.route("/profile", methods=["GET", "POST"])
@role_required("sponsor")
def profile():
    sponsor = me()
    errors = []
    if request.method == "POST":
        f = request.form
        company = parse_text(f.get("company_name"), "Company name", errors, 120)
        industry = parse_text(f.get("industry"), "Industry", errors, 80)
        budget = parse_int(f.get("budget"), "Budget", errors)
        if not errors:
            sponsor.company_name, sponsor.industry = company, industry
            sponsor.budget = budget
            db.session.commit()
            flash("Profile saved.", "success")
            return redirect(url_for("sponsor.profile"))
    return render_template("sponsor/profile.html", sponsor=sponsor, errors=errors)
