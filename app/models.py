
import secrets
import string

from .db import get_db


COMMUNITY_CODE = "community"


# --------------------------------------------------
# USER MANAGEMENT
# --------------------------------------------------

def _new_code():
    """Generate a unique alphanumeric identity code."""
    return "CHAT-" + "".join(
        secrets.choice(string.ascii_uppercase + string.digits)
        for _ in range(10)
    )


def get_or_create_google_user(sub, name="Community member", avatar=None):
    """Find an existing Google user or create a new one."""
    db = get_db()

    user = db.execute(
        "SELECT id, identity_code FROM users WHERE google_sub = ?",
        (sub,)
    ).fetchone()

    if user:
        db.execute(
            "UPDATE users SET avatar_url = COALESCE(?, avatar_url) WHERE id = ?",
            (avatar, user["id"])
        )
        db.commit()

        return {
            "id": user["id"],
            "identity_code": user["identity_code"]
        }

    for _ in range(10):
        code = _new_code()

        try:
            cursor = db.execute(
                """
                INSERT INTO users (
                    username,
                    google_sub,
                    identity_code,
                    display_name,
                    avatar_url
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    code,
                    sub,
                    code,
                    (name or "Community member")[:60],
                    avatar
                )
            )

            db.commit()

            return {
                "id": cursor.lastrowid,
                "identity_code": code
            }

        except Exception as error:
            db.rollback()

            if "UNIQUE" not in str(error).upper():
                raise

    raise RuntimeError("Unable to allocate identity code")


def get_user(uid):
    """Get a user using their database ID."""
    return get_db().execute(
        """
        SELECT id, identity_code, display_name, avatar_url, bio, created_at
        FROM users
        WHERE id = ?
        """,
        (uid,)
    ).fetchone()


def get_user_by_code(code):
    """Find a user using their identity code."""
    return get_db().execute(
        """
        SELECT id, identity_code, display_name, avatar_url, bio, created_at
        FROM users
        WHERE identity_code = ?
        """,
        (code.upper(),)
    ).fetchone()


def update_profile(uid, name, bio):
    """Update a user's profile information."""
    db = get_db()

    db.execute(
        """
        UPDATE users
        SET display_name = ?, bio = ?
        WHERE id = ?
        """,
        (name[:60], bio[:240], uid)
    )

    db.commit()


# --------------------------------------------------
# POSTS
# --------------------------------------------------

def create_post(uid, content):
    """Create a new community post."""
    db = get_db()

    cursor = db.execute(
        "INSERT INTO posts (user_id, content) VALUES (?, ?)",
        (uid, content)
    )

    db.commit()

    return cursor.lastrowid


def get_feed(limit=50):
    """Retrieve the latest community posts."""
    return get_db().execute(
        """
        SELECT
            p.id,
            p.content,
            p.created_at,
            u.id AS author_id,
            u.identity_code,
            u.display_name,
            u.avatar_url,
            (
                SELECT COUNT(*)
                FROM comments c
                WHERE c.post_id = p.id
            ) AS comment_count
        FROM posts p
        JOIN users u ON u.id = p.user_id
        ORDER BY p.id DESC
        LIMIT ?
        """,
        (limit,)
    ).fetchall()


def get_post(pid):
    """Retrieve a specific post."""
    return get_db().execute(
        """
        SELECT
            p.id,
            p.user_id,
            p.content,
            p.created_at,
            u.identity_code,
            u.display_name,
            u.avatar_url
        FROM posts p
        JOIN users u ON u.id = p.user_id
        WHERE p.id = ?
        """,
        (pid,)
    ).fetchone()


# --------------------------------------------------
# PUBLIC COMMENTS
# --------------------------------------------------

def add_comment(pid, uid, content):
    """Add a public comment to a post."""
    db = get_db()

    cursor = db.execute(
        """
        INSERT INTO comments (post_id, user_id, content)
        VALUES (?, ?, ?)
        """,
        (pid, uid, content)
    )

    db.commit()

    return cursor.lastrowid


def get_comments(pid):
    """Retrieve all comments belonging to a post."""
    return get_db().execute(
        """
        SELECT
            c.id,
            c.content,
            c.created_at,
            u.id AS author_id,
            u.identity_code,
            u.display_name,
            u.avatar_url
        FROM comments c
        JOIN users u ON u.id = c.user_id
        WHERE c.post_id = ?
        ORDER BY c.id
        """,
        (pid,)
    ).fetchall()


# --------------------------------------------------
# PRIVATE REPLIES
# --------------------------------------------------

def get_or_create_private_thread(pid, uid):
    """Get or create a private conversation for a post."""
    post = get_post(pid)

    if not post or post["user_id"] == uid:
        return None

    user_a, user_b = sorted(
        (int(post["user_id"]), int(uid))
    )

    db = get_db()

    db.execute(
        """
        INSERT OR IGNORE INTO private_threads (
            post_id,
            user_a,
            user_b
        )
        VALUES (?, ?, ?)
        """,
        (pid, user_a, user_b)
    )

    db.commit()

    thread = db.execute(
        """
        SELECT id
        FROM private_threads
        WHERE post_id = ?
          AND user_a = ?
          AND user_b = ?
        """,
        (pid, user_a, user_b)
    ).fetchone()

    return thread["id"]


def get_private_thread(tid, uid):
    """Retrieve a private thread if the user is a participant."""
    return get_db().execute(
        """
        SELECT
            t.id,
            t.post_id,
            p.content AS post_content,
            p.user_id AS post_author_id,
            a.identity_code AS code_a,
            a.display_name AS name_a,
            b.identity_code AS code_b,
            b.display_name AS name_b
        FROM private_threads t
        JOIN posts p ON p.id = t.post_id
        JOIN users a ON a.id = t.user_a
        JOIN users b ON b.id = t.user_b
        WHERE t.id = ?
          AND (t.user_a = ? OR t.user_b = ?)
        """,
        (tid, uid, uid)
    ).fetchone()


def add_private_message(tid, uid, content):
    """Save a private message."""
    db = get_db()

    db.execute(
        """
        INSERT INTO private_messages (thread_id, sender_id, content)
        VALUES (?, ?, ?)
        """,
        (tid, uid, content)
    )

    db.commit()


def get_private_messages(tid):
    """Retrieve messages from a private conversation."""
    return get_db().execute(
        """
        SELECT
            m.id,
            m.content,
            m.created_at,
            u.id AS sender_id,
            u.identity_code,
            u.display_name
        FROM private_messages m
        JOIN users u ON u.id = m.sender_id
        WHERE m.thread_id = ?
        ORDER BY m.id
        """,
        (tid,)
    ).fetchall()


def get_inbox(uid):
    """Retrieve all private conversations belonging to a user."""
    return get_db().execute(
        """
        SELECT
            t.id,
            t.post_id,
            p.content AS post_content,

            CASE
                WHEN t.user_a = ? THEN ub.identity_code
                ELSE ua.identity_code
            END AS other_code,

            CASE
                WHEN t.user_a = ? THEN ub.display_name
                ELSE ua.display_name
            END AS other_name,

            (
                SELECT content
                FROM private_messages pm
                WHERE pm.thread_id = t.id
                ORDER BY pm.id DESC
                LIMIT 1
            ) AS last_message

        FROM private_threads t
        JOIN posts p ON p.id = t.post_id
        JOIN users ua ON ua.id = t.user_a
        JOIN users ub ON ub.id = t.user_b

        WHERE t.user_a = ? OR t.user_b = ?
        ORDER BY t.id DESC
        """,
        (uid, uid, uid, uid)
    ).fetchall()


# --------------------------------------------------
# COMMUNITY CHAT
# --------------------------------------------------

def get_room_id(code=COMMUNITY_CODE):
    """Retrieve the community chat room ID."""
    room = get_db().execute(
        "SELECT id FROM rooms WHERE code = ?",
        (code,)
    ).fetchone()

    return room["id"] if room else None


def save_message(room_id, uid, content):
    """Save a community chat message."""
    db = get_db()

    cursor = db.execute(
        """
        INSERT INTO messages (room_id, user_id, content)
        VALUES (?, ?, ?)
        """,
        (room_id, uid, content)
    )

    db.commit()

    message = db.execute(
        """
        SELECT
            m.id,
            u.identity_code AS username,
            m.content,
            m.timestamp
        FROM messages m
        JOIN users u ON u.id = m.user_id
        WHERE m.id = ?
        """,
        (cursor.lastrowid,)
    ).fetchone()

    return {
        "id": message["id"],
        "name": message["username"],
        "message": message["content"],
        "time": str(message["timestamp"])
    }


def recent_messages(limit=50):
    """Retrieve recent messages from the community chat."""
    messages = get_db().execute(
        """
        SELECT
            m.id,
            u.identity_code AS username,
            m.content,
            m.timestamp
        FROM messages m
        JOIN users u ON u.id = m.user_id
        JOIN rooms r ON r.id = m.room_id
        WHERE r.code = ?
        ORDER BY m.id DESC
        LIMIT ?
        """,
        (COMMUNITY_CODE, limit)
    ).fetchall()

    return [
        {
            "id": message["id"],
            "name": message["username"],
            "message": message["content"],
            "time": str(message["timestamp"])
        }
        for message in reversed(messages)
    ]
