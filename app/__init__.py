
import os

from flask import Flask
from flask_socketio import SocketIO
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from authlib.integrations.flask_client import OAuth
from dotenv import load_dotenv
from werkzeug.middleware.proxy_fix import ProxyFix

load_dotenv()

socketio = SocketIO(async_mode="threading")

# No global rate limit. Individual write routes
# will have their own limits.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[]
)

oauth = OAuth()


def create_app():

    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static"
    )

    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY"),
        DATABASE_PATH=os.getenv("DATABASE_PATH", "chat_app.db"),
        COMMUNITY_HISTORY_LIMIT=int(
            os.getenv("COMMUNITY_HISTORY_LIMIT", "50")
        ),
        MAX_MESSAGE_LENGTH=1000,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=True
    )

    # Render HTTPS reverse proxy configuration
    app.wsgi_app = ProxyFix(
        app.wsgi_app,
        x_proto=1,
        x_host=1
    )

    # Google OAuth configuration
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")

    if not client_id or not client_secret:
        app.logger.error(
            "GOOGLE_CLIENT_ID or GOOGLE_CLIENT_SECRET is missing!"
        )

    oauth.init_app(app)

    oauth.register(
        name="google",
        client_id=client_id,
        client_secret=client_secret,
        server_metadata_url=(
            "https://accounts.google.com/.well-known/openid-configuration"
        ),
        client_kwargs={
            "scope": "openid email profile"
        }
    )

    from .db import init_db, close_db
    from .routes import bp
    from . import sockets

    with app.app_context():
        init_db()

    app.register_blueprint(bp)

    app.teardown_appcontext(close_db)

    socketio.init_app(app)
    limiter.init_app(app)

    return app
