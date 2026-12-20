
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

from . import models, oauth, limiter, socketio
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
        if not current_app.config.get('SECRET_KEY'):
            raise RuntimeError("Flask SECRET_KEY is missing.")

        redirect_uri = url_for(
            'routes.auth_callback',
            _external=True
        )

        return oauth.google.authorize_redirect(redirect_uri)

    except Exception:
        current_app.logger.exception("Google login failed")

        flash(
            'Google sign-in could not be started.',
            'danger'
        )

        return redirect(url_for('routes.home'))


@bp.route('/auth/callback')
def auth_callback():
    try:
        token = oauth.google.authorize_access_token()

        info = token.get('userinfo') or oauth.google.userinfo()

        if not info:
            raise ValueError("Google user information is missing.")

        sub = info.get('sub')

        if not sub:
            raise ValueError("Google subject ID is missing.")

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

        return redirect(url_for('routes.community'))

    except Exception:
        current_app.logger.exception("Google authentication failed")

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
# COMMUNITY FEED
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

    if not content:
        flash('Write something before publishing.', 'warning')
        return redirect(url_for('routes.community'))

    post_id = models.create_post(
        session['user_id'],
        content
    )

    post = models.get_post(post_id)

    if post:
        socketio.emit(
            "new_post",
            {
                "id": post["id"],
                "user_id": post["user_id"],
                "author_id": post["user_id"],
                "identity_code": post["identity_code"],
                "display_name": post["display_name"],
                "avatar_url": post["avatar_url"],
                "content": post["content"],
                "created_at": str(post["created_at"]),
                "comment_count": 0
            },
            to=models.COMMUNITY_CODE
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
# PUBLIC COMMENTS
# =====================================================

@bp.route('/posts/<int:pid>/comment', methods=['POST'])
@limiter.limit("15 per minute")
def comment(pid):
    g = gate()

    if g:
        return g

    post = models.get_post(pid)

    if not post:
        abort(404)

    content = sanitize_message(
        request.form.get('content', ''),
        1000
    )

    if content:
        comment_id = models.add_comment(
            pid,
            session['user_id'],
            content
        )

        # Fetch the exact newly created comment.
        if comment_id:
            db_comments = models.get_comments(pid)

            saved_comment = next(
                (
                    c for c in db_comments
                    if c['id'] == comment_id
                ),
                None
            )

            if saved_comment:
                socketio.emit(
                    'new_comment',
                    {
                        'id': saved_comment['id'],
                        'post_id': pid,
                        'author_id': saved_comment['author_id'],
                        'identity_code': saved_comment['identity_code'],
                        'content': saved_comment['content'],
                        'created_at': str(saved_comment['created_at'])
                    },
                    to=f'post_{pid}'
                )
            if saved_comment:
                socketio.emit(
                    "new_comment",
                    {
                        "id": saved_comment["id"],
                        "post_id": pid,
                        "author_id": saved_comment["author_id"],
                        "identity_code": saved_comment["identity_code"],
                        "content": saved_comment["content"],
                        "created_at": str(saved_comment["created_at"])
                    },
                    to=f"post_{pid}"
                )

                if post["user_id"] != session["user_id"]:
                    socketio.emit(
                        "notification",
                        {
                            "type": "new_comment",
                            "post_id": pid,
                            "message": (
                                f'{saved_comment["identity_code"]} commented on your post.'
                            )
                        },
                        to=f'user_{post["user_id"]}'
                    )

                # Save comment
                comment_id = models.add_comment(pid, session["user_id"], content)

                # Get updated comment count
                comment_count = len(models.get_comments(pid))

                # Broadcast updated count to everyone in the community
                socketio.emit(
                    "comment_count_updated",
                    {
                        "post_id": pid,
                        "comment_count": comment_count
                    },
                    to=models.COMMUNITY_CODE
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


# =====================================================
# EDIT PROFILE
# =====================================================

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

def gate():
    user_id = session.get("user_id")
    identity_code = session.get("identity_code")

    # Check whether a login session exists.
    if not user_id or not identity_code:
        session.clear()
        return redirect(url_for("routes.home"))

    # Verify that the user still exists in SQLite.
    user = models.get_user(user_id)

    if not user:
        current_app.logger.warning(
            "Stale session detected. User ID %s does not exist.",
            user_id
        )
        session.clear()
        flash("Your session expired. Please sign in again.", "warning")
        return redirect(url_for("routes.home"))

    # Verify that the identity code belongs to this user.
    if user["identity_code"] != identity_code:
        current_app.logger.warning(
            "Session identity mismatch for user ID %s.",
            user_id
        )
        session.clear()
        flash("Please sign in again.", "warning")
        return redirect(url_for("routes.home"))

    return None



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
