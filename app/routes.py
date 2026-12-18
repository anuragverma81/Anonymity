
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    session,
    current_app,
    flash,
    request,
    abort
)

from . import models, oauth, limiter
from .services import sanitize_message

bp = Blueprint('routes', __name__)


# =====================================================
# AUTHENTICATION GUARD
# =====================================================

def gate():
    if not session.get('user_id') or not session.get('identity_code'):
        return redirect(url_for('routes.home'))

    return None


# =====================================================
# HOME
# =====================================================

@bp.route('/')
def home():
    if session.get('user_id'):
        return redirect(url_for('routes.community'))

    return render_template('home.html')


# =====================================================
# GOOGLE AUTHENTICATION
# =====================================================

@bp.route('/login')
def login():
    try:
        current_app.logger.warning(
            "OAUTH DEBUG: LOGIN ROUTE REACHED"
        )

        if not current_app.config.get('SECRET_KEY'):
            raise RuntimeError("Flask SECRET_KEY is missing.")

        redirect_uri = url_for(
            'routes.auth_callback',
            _external=True
        )

        current_app.logger.warning(
            "OAUTH DEBUG: CALLBACK URL GENERATED"
        )

        return oauth.google.authorize_redirect(redirect_uri)

    except Exception:
        current_app.logger.exception(
            "OAUTH DEBUG: LOGIN ROUTE FAILED"
        )

        flash(
            'Google sign-in could not be started.',
            'danger'
        )

        return redirect(url_for('routes.home'))


@bp.route('/auth/callback')
def auth_callback():

    current_app.logger.warning(
        "OAUTH DEBUG: CALLBACK ROUTE REACHED"
    )

    try:
        token = oauth.google.authorize_access_token()

        current_app.logger.warning(
            "OAUTH DEBUG: ACCESS TOKEN RECEIVED"
        )

        info = token.get('userinfo') or oauth.google.userinfo()

        if not info:
            raise ValueError("Google user information is missing.")

        sub = info.get('sub')

        if not sub:
            raise ValueError(
                "Google user information has no subject ID."
            )

        current_app.logger.warning(
            "OAUTH DEBUG: GOOGLE USER VERIFIED"
        )

        member = models.get_or_create_google_user(
            sub,
            info.get('name'),
            info.get('picture')
        )

        current_app.logger.warning(
            "OAUTH DEBUG: DATABASE USER RETRIEVED"
        )

        session.clear()

        session.update(
            user_id=member['id'],
            identity_code=member['identity_code'],
            room=models.COMMUNITY_CODE
        )

        current_app.logger.warning(
            "OAUTH DEBUG: LOGIN COMPLETED"
        )

        return redirect(url_for('routes.community'))

    except Exception as e:
        current_app.logger.exception(
            "OAUTH DEBUG: CALLBACK FAILED - %s",
            type(e).__name__
        )

        flash(
            'Google sign-in failed. Please try again.',
            'danger'
        )

        return redirect(url_for('routes.home'))


# =====================================================
# LOGOUT
# =====================================================

@bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('routes.home'))


# =====================================================
# COMMUNITY
# =====================================================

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


# =====================================================
# CREATE POST
# =====================================================

@bp.route('/posts', methods=['POST'])
@limiter.limit("10 per minute")
def create_post():
    g = gate()

    if g:
        return g

    content = sanitize_message(
        request.form.get('content', ''),
        2000
    )

    if content:
        models.create_post(
            session['user_id'],
            content
        )
    else:
        flash(
            'Write something before publishing.',
            'warning'
        )

    return redirect(url_for('routes.community'))


# =====================================================
# POST DETAILS
# =====================================================

@bp.route('/posts/<int:pid>')
def post_detail(pid):
    g = gate()

    if g:
        return g

    post = models.get_post(pid)

    if not post:
        abort(404)

    return render_template(
        'post_detail.html',
        post=post,
        comments=models.get_comments(pid),
        current_user_id=session['user_id']
    )


# =====================================================
# COMMENTS
# =====================================================

@bp.route('/posts/<int:pid>/comment', methods=['POST'])
@limiter.limit("15 per minute")
def comment(pid):
    g = gate()

    if g:
        return g

    if not models.get_post(pid):
        abort(404)

    content = sanitize_message(
        request.form.get('content', ''),
        1000
    )

    if content:
        models.add_comment(
            pid,
            session['user_id'],
            content
        )

    return redirect(
        url_for('routes.post_detail', pid=pid)
    )


# =====================================================
# USER PROFILE
# =====================================================

@bp.route('/u/<code>')
def profile(code):
    g = gate()

    if g:
        return g

    user = models.get_user_by_code(code)

    if not user:
        abort(404)

    posts = [
        post
        for post in models.get_feed(100)
        if post['author_id'] == user['id']
    ]

    return render_template(
        'profile.html',
        user=user,
        posts=posts,
        is_own=user['id'] == session['user_id']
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


# =====================================================
# PRIVATE REPLIES
# =====================================================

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


# =====================================================
# INBOX
# =====================================================

@bp.route('/inbox')
def inbox():
    g = gate()

    if g:
        return g

    return render_template(
        'inbox.html',
        threads=models.get_inbox(session['user_id'])
    )


# =====================================================
# PRIVATE CONVERSATION
# =====================================================

@bp.route('/inbox/<int:tid>')
def private_thread(tid):
    g = gate()

    if g:
        return g

    thread = models.get_private_thread(
        tid,
        session['user_id']
    )

    if not thread:
        abort(404)

    other_code = (
        thread['code_b']
        if thread['code_a'] == session['identity_code']
        else thread['code_a']
    )

    return render_template(
        'private_thread.html',
        thread=thread,
        messages=models.get_private_messages(tid),
        other_code=other_code,
        current_user_id=session['user_id']
    )


# =====================================================
# SEND PRIVATE MESSAGE
# =====================================================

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

    content = sanitize_message(
        request.form.get('content', ''),
        1000
    )

    if content:
        models.add_private_message(
            tid,
            session['user_id'],
            content
        )

    return redirect(
        url_for('routes.private_thread', tid=tid)
    )


# =====================================================
# PRIVACY POLICY
# =====================================================

@bp.route('/privacy')
def privacy():
    return render_template('privacy.html')


# =====================================================
# ERROR HANDLING
# =====================================================

@bp.app_errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404
