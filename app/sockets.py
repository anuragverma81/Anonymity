
from flask import session, current_app, request
from flask_socketio import join_room, leave_room, emit

from . import socketio, models, services


def _ctx():
    return (
        session.get("room"),
        session.get("user_id"),
        session.get("identity_code")
    )


def _authenticated():
    room, uid, identity = _ctx()

    if room != models.COMMUNITY_CODE or not uid or not identity:
        return None

    user = models.get_user(uid)

    if not user or user["identity_code"] != identity:
        return None

    return uid, identity


@socketio.on("connect")
def on_connect(auth=None):
    user = _authenticated()

    if not user:
        return False

    join_room(models.COMMUNITY_CODE)

    count = services.add_presence(
        models.COMMUNITY_CODE,
        request.sid
    )

    emit(
        "presence",
        {"online": count},
        to=models.COMMUNITY_CODE
    )

    emit(
        "system",
        {"message": f"{user[1]} joined the community"},
        to=models.COMMUNITY_CODE,
        include_self=False
    )


@socketio.on("disconnect")
def on_disconnect(reason=None):
    room, uid, identity = _ctx()

    if room != models.COMMUNITY_CODE:
        return

    count = services.remove_presence(
        models.COMMUNITY_CODE,
        request.sid
    )

    emit(
        "presence",
        {"online": count},
        to=models.COMMUNITY_CODE
    )

    if identity:
        emit(
            "system",
            {"message": f"{identity} left the community"},
            to=models.COMMUNITY_CODE
        )


@socketio.on("join_post")
def on_join_post(data):
    user = _authenticated()

    if not user or not isinstance(data, dict):
        return

    try:
        post_id = int(data.get("post_id"))
    except (TypeError, ValueError):
        return

    if post_id <= 0 or not models.get_post(post_id):
        return

    join_room(f"post_{post_id}")


@socketio.on("leave_post")
def on_leave_post(data):
    user = _authenticated()

    if not user or not isinstance(data, dict):
        return

    try:
        post_id = int(data.get("post_id"))
    except (TypeError, ValueError):
        return

    if post_id > 0:
        leave_room(f"post_{post_id}")


@socketio.on("message")
def on_message(data):
    user = _authenticated()

    if not user or not isinstance(data, dict):
        return

    uid, identity = user

    content = services.sanitize_message(
        data.get("data", ""),
        current_app.config["MAX_MESSAGE_LENGTH"]
    )

    if not content:
        return

    room_id = models.get_room_id()

    if room_id is None:
        return

    saved_message = models.save_message(
        room_id,
        uid,
        content
    )

    emit(
        "message",
        saved_message,
        to=models.COMMUNITY_CODE
    )


@socketio.on("typing")
def on_typing(data):
    user = _authenticated()

    if not user:
        return

    _, identity = user

    is_typing = bool(
        isinstance(data, dict)
        and data.get("isTyping")
    )

    emit(
        "typing",
        {
            "name": identity,
            "isTyping": is_typing
        },
        to=models.COMMUNITY_CODE,
        include_self=False
    )
