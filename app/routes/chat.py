from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from ..extensions import db
from ..models import ChatMessage, Conversation, utcnow
from ..services.gemini_service import MODES, AIServiceError, generate_reply

chat_bp = Blueprint("chat", __name__, url_prefix="/api/chat")

MAX_MESSAGE_LENGTH = 2000
CONTEXT_MESSAGES = 20   # how many past messages are sent to Gemini for context


def iso(dt):
    """Dates are stored in UTC; the trailing Z tells the browser so it can show local time."""
    return dt.isoformat() + "Z"


def get_owned_conversation(conv_id):
    """Return the conversation only if it belongs to the logged-in user (else None)."""
    conv = db.session.get(Conversation, conv_id)
    if conv is None or conv.user_id != current_user.id:
        return None
    return conv


@chat_bp.route("/conversations")
@login_required
def list_conversations():
    """GET /api/chat/conversations -> the history list, newest first."""
    rows = (Conversation.query.filter_by(user_id=current_user.id)
            .order_by(Conversation.updated_at.desc()).limit(100).all())
    return jsonify(conversations=[
        {"id": c.id, "title": c.title, "mode": c.mode, "updated_at": iso(c.updated_at)} for c in rows
    ])


@chat_bp.route("/conversations/<int:conv_id>")
@login_required
def get_conversation(conv_id):
    """GET /api/chat/conversations/5 -> all messages of one chat."""
    conv = get_owned_conversation(conv_id)
    if conv is None:
        return jsonify(error="Conversation not found."), 404
    return jsonify(
        id=conv.id, mode=conv.mode, title=conv.title,
        messages=[{"role": m.role, "content": m.content} for m in conv.messages],
    )


@chat_bp.route("/conversations/<int:conv_id>", methods=["DELETE"])
@login_required
def delete_conversation(conv_id):
    """DELETE /api/chat/conversations/5 -> removes the chat and its messages."""
    conv = get_owned_conversation(conv_id)
    if conv is None:
        return jsonify(error="Conversation not found."), 404
    db.session.delete(conv)
    db.session.commit()
    return jsonify(ok=True)


@chat_bp.route("", methods=["POST"])
@login_required
def send():
    """POST /api/chat  {message, conversation_id?, mode?} -> {reply, conversation_id}"""
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    conv_id = data.get("conversation_id")

    # Backend validation
    if not message:
        return jsonify(error="Please type a message first."), 400
    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify(error=f"Message is too long (max {MAX_MESSAGE_LENGTH} characters)."), 400

    if conv_id is not None:
        # Continuing an existing chat: its mode is already fixed.
        if not isinstance(conv_id, int):
            return jsonify(error="Invalid conversation."), 400
        conv = get_owned_conversation(conv_id)
        if conv is None:
            return jsonify(error="Conversation not found."), 404
        mode = conv.mode
        past = conv.messages[-CONTEXT_MESSAGES:]
    else:
        # First message of a new chat.
        mode = data.get("mode", "")
        if mode not in MODES:
            return jsonify(error="Invalid assistant mode."), 400
        conv = None
        past = []

    past = list(past)
    while past and past[0].role != "user":   # Gemini history should begin with a user turn
        past.pop(0)

    try:
        reply = generate_reply(mode, past, message)
    except AIServiceError as err:
        return jsonify(error=str(err)), 502

    # Save only after success, so failed requests never leave empty chats in the history.
    if conv is None:
        one_line = " ".join(message.split())
        title = one_line if len(one_line) <= 50 else one_line[:47].rstrip() + "..."
        conv = Conversation(user_id=current_user.id, mode=mode, title=title)
        db.session.add(conv)
        db.session.flush()   # gives conv an id without committing yet

    db.session.add(ChatMessage(conversation_id=conv.id, role="user", content=message))
    db.session.add(ChatMessage(conversation_id=conv.id, role="model", content=reply))
    conv.updated_at = utcnow()   # moves this chat to the top of the history list
    db.session.commit()
    return jsonify(reply=reply, conversation_id=conv.id)