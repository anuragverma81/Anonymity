
from flask import session, request
from flask_socketio import join_room, emit

from . import socketio, models, services


def authenticated_user():
    user_id = session.get("user_id")
    identity_code = session.get("identity_code")

    if not user_id or not identity_code:
        return None

    user = models.get_user(user_id)

    if not user or user["identity_code"] != identity_code:
        return None

    return user


@socketio.on("connect")
def handle_connect(auth=None):
    user = authenticated_user()

    if not user:
        return False

    uid = user["id"]
    identity = user["identity_code"]

    # Community feed and chat.
    join_room(models.COMMUNITY_CODE)

    # Personal notification channel.
    join_room(f"user_{uid}")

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
        {"message": f"{identity} joined the community"},
        to=models.COMMUNITY_CODE,
        include_self=False
    )


@socketio.on("disconnect")
def handle_disconnect(reason=None):
    user = authenticated_user()

    if not user:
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


@socketio.on("join_post")
def handle_join_post(data):
    user = authenticated_user()

    if not user or not isinstance(data, dict):
        return

    try:
        post_id = int(data.get("post_id"))
    except (TypeError, ValueError):
        return

    if models.get_post(post_id):
        join_room(f"post_{post_id}")


@socketio.on("leave_post")
def handle_leave_post(data):
    user = authenticated_user()

    if not user or not isinstance(data, dict):
        return

    try:
        post_id = int(data.get("post_id"))
    except (TypeError, ValueError):
        return

    from flask_socketio import leave_room

    leave_room(f"post_{post_id}")


@socketio.on("message")
def handle_message(data):
    user = authenticated_user()

    if not user or not isinstance(data, dict):
        return

    from flask import current_app
    from .services import sanitize_message

    content = sanitize_message(
        data.get("data", ""),
        current_app.config["MAX_MESSAGE_LENGTH"]
    )

    if not content:
        return

    room_id = models.get_room_id()

    if room_id is None:
        return

    message = models.save_message(
        room_id,
        user["id"],
        content
    )

    emit(
        "message",
        message,
        to=models.COMMUNITY_CODE
    )


@socketio.on("typing")
def handle_typing(data):
    user = authenticated_user()

    if not user:
        return

    emit(
        "typing",
        {
            "name": user["identity_code"],
            "isTyping": bool(
                isinstance(data, dict)
                and data.get("isTyping")
            )
        },
        to=models.COMMUNITY_CODE,
        include_self=False
    )
