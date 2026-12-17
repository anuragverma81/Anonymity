import os
from flask import Flask
from flask_socketio import SocketIO
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from authlib.integrations.flask_client import OAuth
from dotenv import load_dotenv
load_dotenv()
socketio = SocketIO(async_mode="threading")
limiter = Limiter(key_func=get_remote_address, default_limits=[os.getenv("RATELIMIT_DEFAULT","60 per minute")])
oauth = OAuth()
def create_app():
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.update(
      SECRET_KEY=os.getenv("SECRET_KEY","dev-only-change-me"),
      DATABASE_PATH=os.getenv("DATABASE_PATH","chat_app.db"),
      COMMUNITY_HISTORY_LIMIT=int(os.getenv("COMMUNITY_HISTORY_LIMIT","50")),
      MAX_MESSAGE_LENGTH=1000, SESSION_COOKIE_HTTPONLY=True,
      SESSION_COOKIE_SAMESITE="Lax",
      SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE","false").lower()=="true")
    oauth.init_app(app)
    oauth.register(name="google", client_id=os.getenv("GOOGLE_CLIENT_ID"),
      client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
      server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
      client_kwargs={"scope":"openid email profile"})
    from .db import init_db, close_db
    from .routes import bp
    from . import sockets
    with app.app_context(): init_db()
    app.register_blueprint(bp)
    app.teardown_appcontext(close_db)
    socketio.init_app(app)
    limiter.init_app(app)
    return app
