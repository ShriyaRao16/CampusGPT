from datetime import date

from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Conversation, FoodVendor, LostFoundItem, MenuItem
from ..services.gemini_service import MODES
from .food import COURT, DAYS, MEAL_ICONS, MEAL_LABELS, MEALS, MESS_NOTES, dish_groups, vendor_stats

main_bp = Blueprint("main", __name__)


def todays_mess_summary(day_index):
    """A short version of today's mess menu for the dashboard."""
    entries = {m.meal_type: m for m in MenuItem.query.filter_by(day_of_week=day_index).all()}
    summary = []
    for meal in MEALS:
        entry = entries.get(meal)
        dishes, special = [], []
        if entry:
            for key, _label, group in dish_groups(entry.description):
                if key in ("tiffin", "curries"):
                    dishes += group
                elif key == "special":
                    special += group
        summary.append({"meal": meal, "available": entry is not None, "dishes": dishes[:5],
                        "extra": max(len(dishes) - 5, 0), "special": special})
    return summary


@main_bp.route("/")
@login_required
def dashboard():
    today = date.today().weekday()
    stalls = FoodVendor.query.filter_by(vendor_type=COURT).order_by(FoodVendor.id).limit(4).all()
    prices, tip_counts = vendor_stats()
    return render_template(
        "dashboard.html",
        first_name=current_user.name.split()[0],
        day_name=DAYS[today], mess=todays_mess_summary(today),
        meal_labels=MEAL_LABELS, meal_icons=MEAL_ICONS, mess_note=MESS_NOTES[0],
        recent_reports=LostFoundItem.query.order_by(LostFoundItem.created_at.desc()).limit(6).all(),
        open_reports=LostFoundItem.query.filter_by(status="open").count(),
        stalls=stalls, stall_total=FoodVendor.query.filter_by(vendor_type=COURT).count(),
        stall_hours=stalls[0].opening_hours if stalls else None,
        prices=prices, tip_counts=tip_counts,
    )


@main_bp.route("/assistant")
@login_required
def assistant():
    conversation = None
    conv_id = request.args.get("c", type=int)       # /assistant?c=5 opens saved chat 5
    if conv_id:
        conversation = db.session.get(Conversation, conv_id)
        if conversation is None or conversation.user_id != current_user.id:
            abort(404)                               # never show another student's chat
        mode = conversation.mode
    else:
        mode = request.args.get("mode", "study")
        if mode not in MODES:
            mode = "study"
    prefill = request.args.get("q", "").strip()[:2000]
    return render_template("assistant.html", modes=MODES, active_mode=mode,
                           prefill=prefill, conversation=conversation)


@main_bp.route("/profile")
@login_required
def profile():
    return render_template("profile.html")