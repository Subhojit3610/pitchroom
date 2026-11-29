import os

from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


def _check_secret_key(app):
    """Refuse to start with no SECRET_KEY or the example one: anyone knowing it could forge a login cookie.
    Tests set TESTING=True and their own key, so they skip this check."""
    from config import PLACEHOLDER_SECRET
    if app.config.get("TESTING"):
        return
    if not app.config.get("SECRET_KEY") or app.config["SECRET_KEY"] == PLACEHOLDER_SECRET:
        raise RuntimeError("SECRET_KEY is not set. Copy .env.example to .env and set SECRET_KEY "
                           "(e.g. python -c \"import secrets; print(secrets.token_hex(32))\").")


def create_app(config_object="config.Config"):
    app = Flask(__name__)
    app.config.from_object(config_object)
    _check_secret_key(app)
    os.makedirs(app.instance_path, exist_ok=True)  # <project>/instance, where the SQLite file lives

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to continue."

    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from .utils import register_template_helpers
    register_template_helpers(app)

    from .auth import bp as auth_bp
    from .sponsor import bp as sponsor_bp
    from .influencer import bp as influencer_bp
    from .admin import bp as admin_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(sponsor_bp, url_prefix="/sponsor")
    app.register_blueprint(influencer_bp, url_prefix="/influencer")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    with app.app_context():
        db.create_all()

    return app
