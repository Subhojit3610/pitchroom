from datetime import datetime
from functools import wraps

from flask import abort, current_app, render_template
from flask_login import current_user, login_required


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


def format_inr(value):
    """12345678 -> '₹1,23,45,678' (Indian digit grouping)."""
    n = int(round(float(value or 0)))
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
    return f"{sign}₹{s}"


def compact(value):
    """52000 -> '52K', 1250000 -> '1.3M' for follower counts."""
    n = float(value or 0)
    for unit, size in (("M", 1_000_000), ("K", 1_000)):
        if n >= size:
            text = f"{n / size:.1f}".rstrip("0").rstrip(".")
            return text + unit
    return str(int(n))


def parse_int(raw, field, errors, minimum=0):
    try:
        value = int(str(raw).replace(",", "").strip())
    except (TypeError, ValueError):
        errors.append(f"{field} must be a whole number.")
        return None
    if value < minimum:
        errors.append(f"{field} must be at least {minimum}.")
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


def safe_next(default):
    """Redirect target from a form field, limited to paths on this site."""
    from flask import request
    target = request.form.get("next", "")
    return target if target.startswith("/") and not target.startswith("//") else default
