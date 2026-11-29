import re

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from . import db
from .models import Influencer, Sponsor, User
from .utils import parse_int

bp = Blueprint("auth", __name__)

NICHES = ["Fashion", "Beauty", "Food", "Travel", "Fitness", "Tech", "Gaming", "Finance", "Education", "Lifestyle"]
PLATFORMS = ["Instagram", "YouTube", "X", "LinkedIn"]


def home_for(user):
    return url_for({"admin": "admin.home", "sponsor": "sponsor.home", "influencer": "influencer.home"}[user.role])


@bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(home_for(current_user))
    return redirect(url_for("auth.login"))


def _login(allowed_roles, template):
    errors = []
    if request.method == "POST":
        user = User.query.filter_by(username=request.form.get("username", "").strip()).first()
        if not user or not user.check_password(request.form.get("password", "")):
            errors.append("Incorrect username or password.")
        elif user.role not in allowed_roles:
            errors.append("This login page is not for your account type.")
        else:
            login_user(user)
            return redirect(home_for(user))
    return render_template(template, errors=errors)


@bp.route("/login", methods=["GET", "POST"])
def login():
    return _login(("sponsor", "influencer"), "auth/login.html")


@bp.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    return _login(("admin",), "auth/admin_login.html")


@bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))


def _validate_account(form, errors):
    username = form.get("username", "").strip()
    password = form.get("password", "")
    if not re.fullmatch(r"[A-Za-z0-9_.]{4,30}", username):
        errors.append("Username must be 4–30 letters, digits, dots or underscores.")
    elif User.query.filter_by(username=username).first():
        errors.append("That username is taken.")
    if len(password) < 8 or not re.search(r"\d", password) or not re.search(r"[^A-Za-z0-9]", password):
        errors.append("Password needs at least 8 characters, including a number and a symbol.")
    if password != form.get("confirm", ""):
        errors.append("Passwords don't match.")
    return username, password


def _create_user(username, password, role):
    user = User(username=username, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    return user


@bp.route("/register/sponsor", methods=["GET", "POST"])
def register_sponsor():
    errors = []
    if request.method == "POST":
        f = request.form
        username, password = _validate_account(f, errors)
        company = f.get("company_name", "").strip()
        industry = f.get("industry", "").strip()
        budget = parse_int(f.get("budget"), "Budget", errors)
        if not company:
            errors.append("Company name is required.")
        if not industry:
            errors.append("Industry is required.")
        if not errors:
            user = _create_user(username, password, "sponsor")
            db.session.add(Sponsor(user_id=user.id, company_name=company, industry=industry, budget=budget))
            db.session.commit()
            login_user(user)
            flash(f"Welcome to {current_app.config['APP_NAME']}. Create your first campaign to get started.")
            return redirect(url_for("sponsor.home"))
    return render_template("auth/register_sponsor.html", errors=errors, form=request.form)


@bp.route("/register/influencer", methods=["GET", "POST"])
def register_influencer():
    errors = []
    if request.method == "POST":
        f = request.form
        username, password = _validate_account(f, errors)
        name = f.get("name", "").strip()
        reach = parse_int(f.get("reach"), "Followers", errors)
        if not name:
            errors.append("Display name is required.")
        if f.get("niche") not in NICHES:
            errors.append("Choose a niche.")
        if f.get("platform") not in PLATFORMS:
            errors.append("Choose a platform.")
        if not errors:
            user = _create_user(username, password, "influencer")
            db.session.add(Influencer(user_id=user.id, name=name, platform=f["platform"], niche=f["niche"],
                                      category=f.get("category", "").strip() or f["niche"], reach=reach,
                                      bio=f.get("bio", "").strip()[:500]))
            db.session.commit()
            login_user(user)
            flash(f"Welcome to {current_app.config['APP_NAME']}. Browse public campaigns to send your first pitch.")
            return redirect(url_for("influencer.home"))
    return render_template("auth/register_influencer.html", errors=errors, form=request.form,
                           niches=NICHES, platforms=PLATFORMS)
