from flask import session, current_app, request
from flask_socketio import join_room, leave_room, emit
from . import socketio, models, services
def _ctx(): return session.get("room"),session.get("user_id"),session.get("identity_code")
@socketio.on("connect")
def on_connect():
    room,uid,identity=_ctx()
    if room!=models.COMMUNITY_CODE or not uid or not identity: return False
    join_room(models.COMMUNITY_CODE)
    count=services.add_presence(models.COMMUNITY_CODE,request.sid)
    emit("presence",{"online":count},to=models.COMMUNITY_CODE)
    emit("system",{"message":f"{identity} joined the community"},to=models.COMMUNITY_CODE,include_self=False)
@socketio.on("disconnect")
def on_disconnect():
    room,uid,identity=_ctx()
    if room!=models.COMMUNITY_CODE: return
    leave_room(models.COMMUNITY_CODE)
    count=services.remove_presence(models.COMMUNITY_CODE,request.sid)
    emit("presence",{"online":count},to=models.COMMUNITY_CODE)
    if identity: emit("system",{"message":f"{identity} left the community"},to=models.COMMUNITY_CODE)
@socketio.on("message")
def on_message(data):
    room,uid,identity=_ctx()
    if room!=models.COMMUNITY_CODE or not uid or not isinstance(data,dict): return
    content=services.sanitize_message(data.get("data",""),current_app.config["MAX_MESSAGE_LENGTH"])
    if not content: return
    room_id=models.get_room_id()
    if room_id is not None: emit("message",models.save_message(room_id,uid,content),to=models.COMMUNITY_CODE)
@socketio.on("typing")
def on_typing(data):
    room,uid,identity=_ctx()
    if room==models.COMMUNITY_CODE and uid and identity:
        emit("typing",{"name":identity,"isTyping":bool(isinstance(data,dict) and data.get("isTyping"))},
             to=models.COMMUNITY_CODE,include_self=False)
