from datetime import datetime
from functools import wraps
from urllib.parse import urlparse

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import CSRFError

from . import db
from .models import REQUEST_STATUSES

# Upper limit for money and follower counts (₹100 crore); stops absurd input before it reaches SQLite.
MAX_NUMBER = 1_000_000_000


def role_required(role):
    """Allow only logged-in users with this role; flagged users see a blocked page."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user.role != role:
                abort(403)
            if current_user.is_flagged:
                return render_template("blocked.html"), 403
            return view(*args, **kwargs)
        return wrapper
    return decorator


def group_digits(n):
    """12345678 -> '1,23,45,678' (Indian digit grouping: last 3 digits, then groups of 2)."""
    sign, s = ("-" if n < 0 else ""), str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups) + "," + tail
    return sign + s


def format_inr(value):
    """12345678 -> '₹1,23,45,678'."""
    n = int(round(float(value or 0)))
    return ("-₹" + group_digits(-n)) if n < 0 else "₹" + group_digits(n)


def compact(value):
    """52000 -> '52K', 1250000 -> '1.3M' for follower counts."""
    n = float(value or 0)
    for unit, size in (("M", 1_000_000), ("K", 1_000)):
        if n >= size:
            text = f"{n / size:.1f}".rstrip("0").rstrip(".")
            return text + unit
    return str(int(n))


def status_counts(requests):
    """Number of ad requests per status, in the fixed REQUEST_STATUSES order (used for tabs and pipelines)."""
    counts = {s: 0 for s in REQUEST_STATUSES}
    for r in requests:
        counts[r.status] += 1
    return counts


def parse_int(raw, field, errors, minimum=0, maximum=MAX_NUMBER):
    try:
        value = int(str(raw).replace(",", "").strip())
    except (TypeError, ValueError):
        errors.append(f"{field} must be a whole number.")
        return None
    if value < minimum:
        errors.append(f"{field} must be at least {minimum}.")
    elif value > maximum:
        errors.append(f"{field} must be at most {group_digits(maximum)}.")
    return value


def parse_text(raw, field, errors, max_len, required=True):
    """Trimmed text from a form field, with a required check and a length limit."""
    value = str(raw or "").strip()  # str(): JSON bodies may send numbers
    if required and not value:
        errors.append(f"{field} is required.")
    elif len(value) > max_len:
        errors.append(f"{field} must be at most {max_len} characters.")
    return value


def parse_date(raw, field, errors):
    try:
        return datetime.strptime(raw or "", "%Y-%m-%d").date()
    except ValueError:
        errors.append(f"{field} is required.")
        return None


def register_template_helpers(app):
    app.jinja_env.filters["inr"] = format_inr
    app.jinja_env.filters["compact"] = compact
    app.jinja_env.filters["avatar_color"] = lambda name: f"c{sum(map(ord, name or '?')) % 6}"

    @app.context_processor
    def inject_globals():
        return {"app_name": app.config["APP_NAME"],
                "ai_enabled": bool(current_app.config.get("GEMINI_API_KEY"))}

    @app.errorhandler(403)
    def forbidden(_):
        return render_template("error.html", code=403, message="You don't have access to this page."), 403

    @app.errorhandler(404)
    def not_found(_):
        return render_template("error.html", code=404, message="We couldn't find that page."), 404

    @app.errorhandler(500)
    def server_error(_):
        db.session.rollback()  # the failed request may have left the session half-written
        return render_template("error.html", code=500, message="Something went wrong on our side."), 500

    @app.errorhandler(CSRFError)
    def csrf_expired(_):
        # Usually the page was open too long. Send the user back to it instead of showing a bare 400.
        if request.is_json:  # fetch() calls (the AI draft box) get JSON, not a redirect to a page
            return jsonify(error="This page expired. Reload it and try again."), 400
        flash("This form expired, please try again.", "error")
        back = request.referrer
        if back and urlparse(back).netloc == request.host:
            return redirect(back)
        return redirect(url_for("auth.index"))


def safe_next(default):
    """Redirect target from the form or the query string (?next=), limited to paths on this site."""
    target = request.form.get("next") or request.args.get("next") or ""
    return target if target.startswith("/") and not target.startswith("//") else default
