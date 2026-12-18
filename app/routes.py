
from flask import (
    Blueprint, render_template, redirect, url_for,
    session, current_app, flash, request, abort
)

from . import models, oauth, limiter
from .services import sanitize_message

bp = Blueprint('routes', __name__)


def gate():
    if not session.get('user_id') or not session.get('identity_code'):
        return redirect(url_for('routes.home'))
    return None


@bp.route('/')
def home():
    return (
        redirect(url_for('routes.community'))
        if session.get('user_id')
        else render_template('home.html')
    )


# ---------------- GOOGLE AUTHENTICATION ----------------

@bp.route('/login')
def login():
    try:
        if not current_app.config.get('SECRET_KEY'):
            raise RuntimeError("Flask SECRET_KEY is missing.")

        redirect_uri = url_for(
            'routes.auth_callback',
            _external=True
        )

        current_app.logger.info(
            "Starting Google OAuth login."
        )

        return oauth.google.authorize_redirect(redirect_uri)

    except Exception:
        current_app.logger.exception(
            "Could not start Google OAuth login."
        )

        flash('Google sign-in could not be started.', 'danger')
        return redirect(url_for('routes.home'))


@bp.route('/auth/callback')
def auth_callback():

    current_app.logger.info(
        "Google OAuth callback endpoint reached."
    )

    try:
        token = oauth.google.authorize_access_token()

        info = token.get('userinfo') or oauth.google.userinfo()

        sub = info.get('sub') if info else None

        if not sub:
            current_app.logger.error(
                "Google userinfo did not contain a subject ID."
            )

            flash(
                'Google did not return a verified account ID.',
                'danger'
            )

            return redirect(url_for('routes.home'))

        member = models.get_or_create_google_user(
            sub,
            info.get('name'),
            info.get('picture')
        )

        session.clear()

        session.update(
            user_id=member['id'],
            identity_code=member['identity_code'],
            room=models.COMMUNITY_CODE
        )

        current_app.logger.info(
            "Google OAuth authentication successful."
        )

        return redirect(url_for('routes.community'))

    except Exception:
        current_app.logger.exception(
            "Google authentication callback failed."
        )

        flash('Google sign-in failed. Please try again.', 'danger')

        return redirect(url_for('routes.home'))


# ---------------- LOGOUT ----------------

@bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('routes.home'))


# ---------------- COMMUNITY ----------------

@bp.route('/community')
def community():
    g = gate()
    if g:
        return g

    return render_template(
        'community.html',
        identity_code=session['identity_code'],
        posts=models.get_feed()
    )


# ---------------- POSTS ----------------

@bp.route('/posts', methods=['POST'])
@limiter.limit("10 per minute")
def create_post():
    g = gate()
    if g:
        return g

    c = sanitize_message(
        request.form.get('content', ''),
        2000
    )

    if c:
        models.create_post(session['user_id'], c)
    else:
        flash('Write something before publishing.', 'warning')

    return redirect(url_for('routes.community'))


@bp.route('/posts/<int:pid>')
def post_detail(pid):
    g = gate()
    if g:
        return g

    p = models.get_post(pid)

    if not p:
        abort(404)

    return render_template(
        'post_detail.html',
        post=p,
        comments=models.get_comments(pid),
        current_user_id=session['user_id']
    )


# ---------------- COMMENTS ----------------

@bp.route('/posts/<int:pid>/comment', methods=['POST'])
@limiter.limit("15 per minute")
def comment(pid):
    g = gate()
    if g:
        return g

    if not models.get_post(pid):
        abort(404)

    c = sanitize_message(
        request.form.get('content', ''),
        1000
    )

    if c:
        models.add_comment(
            pid,
            session['user_id'],
            c
        )

    return redirect(
        url_for('routes.post_detail', pid=pid)
    )


# ---------------- USER PROFILE ----------------

@bp.route('/u/<code>')
def profile(code):
    g = gate()
    if g:
        return g

    u = models.get_user_by_code(code)

    if not u:
        abort(404)

    posts = [
        p for p in models.get_feed(100)
        if p['author_id'] == u['id']
    ]

    return render_template(
        'profile.html',
        user=u,
        posts=posts,
        is_own=u['id'] == session['user_id']
    )


@bp.route('/profile/edit', methods=['POST'])
def edit_profile():
    g = gate()
    if g:
        return g

    name = (
        sanitize_message(
            request.form.get('display_name', ''),
            60
        )
        or session['identity_code']
    )

    bio = sanitize_message(
        request.form.get('bio', ''),
        240
    )

    models.update_profile(
        session['user_id'],
        name,
        bio
    )

    flash('Profile updated.', 'success')

    return redirect(
        url_for(
            'routes.profile',
            code=session['identity_code']
        )
    )


# ---------------- PRIVATE REPLIES ----------------

@bp.route('/posts/<int:pid>/private-reply', methods=['POST'])
def private_reply(pid):
    g = gate()
    if g:
        return g

    tid = models.get_or_create_private_thread(
        pid,
        session['user_id']
    )

    if tid is None:
        flash(
            'You cannot privately reply to your own post.',
            'warning'
        )

        return redirect(
            url_for('routes.post_detail', pid=pid)
        )

    return redirect(
        url_for('routes.private_thread', tid=tid)
    )


@bp.route('/inbox')
def inbox():
    g = gate()
    if g:
        return g

    return render_template(
        'inbox.html',
        threads=models.get_inbox(session['user_id'])
    )


@bp.route('/inbox/<int:tid>')
def private_thread(tid):
    g = gate()
    if g:
        return g

    t = models.get_private_thread(
        tid,
        session['user_id']
    )

    if not t:
        abort(404)

    other = (
        t['code_b']
        if t['code_a'] == session['identity_code']
        else t['code_a']
    )

    return render_template(
        'private_thread.html',
        thread=t,
        messages=models.get_private_messages(tid),
        other_code=other,
        current_user_id=session['user_id']
    )


@bp.route('/inbox/<int:tid>/send', methods=['POST'])
@limiter.limit("20 per minute")
def send_private_message(tid):
    g = gate()
    if g:
        return g

    if not models.get_private_thread(
        tid,
        session['user_id']
    ):
        abort(404)

    c = sanitize_message(
        request.form.get('content', ''),
        1000
    )

    if c:
        models.add_private_message(
            tid,
            session['user_id'],
            c
        )

    return redirect(
        url_for('routes.private_thread', tid=tid)
    )


# ---------------- PRIVACY POLICY ----------------

@bp.route('/privacy')
def privacy():
    return render_template('privacy.html')


# ---------------- ERROR HANDLING ----------------

@bp.app_errorhandler(404)
def not_found(_e):
    return render_template('404.html'), 404
