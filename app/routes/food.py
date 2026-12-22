from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import FoodVendor, MenuItem, StallTip, VendorMenuItem

food_bp = Blueprint("food", __name__, url_prefix="/food")

COURT = "java_court"
MAX_TIPS_PER_STALL = 5      # per student, to stop spam

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MEALS = ["breakfast", "lunch", "snacks", "dinner"]
MEAL_LABELS = {"breakfast": "Breakfast", "lunch": "Lunch", "snacks": "Snacks", "dinner": "Dinner"}
MEAL_ICONS = {"breakfast": "bi-sunrise", "lunch": "bi-brightness-high", "snacks": "bi-cup-straw", "dinner": "bi-moon-stars"}

MESS_MENU_DATE = "10.04.2026"
MESS_NOTES = [
    "Chicken biryani and paneer biryani are served twice a month (2nd and 4th Wednesday).",
    "Special items (chicken, egg, fruits, ice cream, sweets) are limited. Mess management plans the menu "
    "based on seasonal vegetables and can change it at any time.",
]
# ---- Grouping dishes inside a meal (display only, the data itself is not changed) ----
DISH_GROUPS = [
    ("tiffin", "Rice & Tiffin"), ("curries", "Curries & more"), ("sides", "Sides"),
    ("sweets", "Sweets & fruit"), ("drinks", "Drinks"), ("special", "Special · limited"),
]
DRINK_DISHES = {"Tea / Coffee / Milk", "Tea / Coffee", "Butter Milk", "Milk"}
SWEET_DISHES = {"Payasam", "Ice Cream", "Sweet", "Special Dry Jamun / Bread Halwa", "Cake (or) Brownie",
                "Banana", "Special Fruits", "Special Fruit"}
SIDE_DISHES = {"Bread", "Butter", "Jam", "Pickle", "Fryums", "Special Fryums", "Veg Salad", "Potato Chips",
               "Oil", "Idly Podi", "Chutney", "Coconut Chutney", "Special Chutney", "Mint Chutney",
               "Curd", "Mix Raitha"}
TIFFIN_WORDS = ("rice", "pulao", "biryani", "chappathi", "poori", "paratha", "bhatura", "idly", "dosa",
                "upma", "pongal", "poha", "kichadi", "idiyappam", "noodles", "pasta", "bisebelabath")


@food_bp.app_template_filter("dish_groups")
def dish_groups(description):
    """Turns 'Idly, Sambar, Pickle, ...' into [(key, label, [dishes]), ...] in a fixed order."""
    buckets = {key: [] for key, _ in DISH_GROUPS}
    for dish in description.split(", "):
        lowered = dish.lower()
        if dish.endswith(" (special)"):
            buckets["special"].append(dish[: -len(" (special)")])
        elif dish in DRINK_DISHES:
            buckets["drinks"].append(dish)
        elif dish in SWEET_DISHES:
            buckets["sweets"].append(dish)
        elif dish in SIDE_DISHES:
            buckets["sides"].append(dish)
        elif "pani" not in lowered and any(word in lowered for word in TIFFIN_WORDS):
            buckets["tiffin"].append(dish)
        else:
            buckets["curries"].append(dish)
    return [(key, label, buckets[key]) for key, label in DISH_GROUPS if buckets[key]]
def meal_table(day_index):
    """Data for the day table: the dish-group columns used that day, and one row per meal."""
    rows = []
    used = set()
    for meal, entry in meals_for_day(day_index):
        groups = {key: dishes for key, _label, dishes in dish_groups(entry.description)} if entry else {}
        used.update(groups)
        rows.append((meal, groups))
    columns = [(key, label) for key, label in DISH_GROUPS if key in used]
    return columns, rows

# ---------------------------------------------------------------- helpers
def page(template, **context):
    """render_template plus the constants every food page needs."""
    context.update(days=DAYS, meals=MEALS, meal_labels=MEAL_LABELS, meal_icons=MEAL_ICONS)
    return render_template(template, **context)


def vendor_stats():
    """Price range and tip count for every stall, as dictionaries keyed by vendor id."""
    price_rows = db.session.query(
        VendorMenuItem.vendor_id, db.func.min(VendorMenuItem.price),
        db.func.max(VendorMenuItem.price), db.func.count(VendorMenuItem.id),
    ).group_by(VendorMenuItem.vendor_id).all()
    tip_rows = db.session.query(StallTip.vendor_id, db.func.count(StallTip.id)).group_by(StallTip.vendor_id).all()
    prices = {vid: (low, high, n) for vid, low, high, n in price_rows}
    tip_counts = {vid: n for vid, n in tip_rows}
    return prices, tip_counts


def meals_for_day(day_index):
    """[(meal, MenuItem or None), ...] for one weekday."""
    by_meal = {m.meal_type: m for m in MenuItem.query.filter_by(day_of_week=day_index).all()}
    return [(meal, by_meal.get(meal)) for meal in MEALS]


def safe_back(url):
    """Only allow redirects back to our own food pages (prevents open redirects)."""
    if url and url.startswith("/food") and not url.startswith("//"):
        return url
    return url_for("food.picks")


# ----------------------------------------------------------------- pages
@food_bp.route("/")
@login_required
def home():
    today = date.today().weekday()          # Monday = 0
    return page(
        "food/home.html", today_index=today, todays=meals_for_day(today),
        court_count=FoodVendor.query.filter_by(vendor_type=COURT).count(),
    )


@food_bp.route("/mess")
@login_required
def mess():
    today = date.today().weekday()
    day = request.args.get("day", today, type=int)
    if not 0 <= day <= 6:
        day = today
    view = request.args.get("view", "day")
    if view not in ("day", "week"):
        view = "day"
    grid = {(m.day_of_week, m.meal_type): m for m in MenuItem.query.all()}
    return page("food/mess.html", today_index=today, day=day, view=view, grid=grid,
                notes=MESS_NOTES, menu_date=MESS_MENU_DATE)

@food_bp.route("/court")
@login_required
def court():
    q = request.args.get("q", "").strip()[:60]
    query = FoodVendor.query.filter_by(vendor_type=COURT)
    for word in q.split()[:4]:               # every word must match the stall or one of its dishes
        like = f"%{word}%"
        query = query.filter(db.or_(
            FoodVendor.name.ilike(like), FoodVendor.food_available.ilike(like), FoodVendor.location.ilike(like),
            FoodVendor.menu_items.any(db.or_(VendorMenuItem.name.ilike(like), VendorMenuItem.section.ilike(like))),
        ))
    vendors = query.order_by(FoodVendor.id).all()
    prices, tip_counts = vendor_stats()
    return page("food/court.html", vendors=vendors, prices=prices, tip_counts=tip_counts, q=q)


@food_bp.route("/vendor/<int:vendor_id>")
@login_required
def vendor(vendor_id):
    stall = db.session.get(FoodVendor, vendor_id)
    if stall is None:
        abort(404)

    sections = {}                            # section name -> dishes, in the original order
    for dish in stall.menu_items:
        sections.setdefault(dish.section, []).append(dish)

    tips = StallTip.query.filter_by(vendor_id=stall.id).order_by(StallTip.created_at.desc()).limit(20).all()
    return page("food/vendor.html", vendor=stall, sections=sections, dish_count=len(stall.menu_items),
                tips=tips, q=request.args.get("q", "").strip()[:60])


@food_bp.route("/picks")
@login_required
def picks():
    """Everything students say is good, with an optional filter by stall."""
    stall_filter = request.args.get("stall", "all")
    query = StallTip.query
    if stall_filter.isdigit():
        query = query.filter(StallTip.vendor_id == int(stall_filter))
    else:
        stall_filter = "all"
    page_number = request.args.get("page", 1, type=int)
    pagination = query.order_by(StallTip.created_at.desc()).paginate(page=page_number, per_page=10, error_out=False)
    stalls = FoodVendor.query.filter_by(vendor_type=COURT).order_by(FoodVendor.name).all()
    return page("food/picks.html", pagination=pagination, stall_filter=stall_filter, stalls=stalls)


# --------------------------------------------------------------- actions
@food_bp.route("/tips/new", methods=["POST"])
@login_required
def submit_tip():
    vendor_id = request.form.get("vendor_id", type=int)
    dish = request.form.get("dish", "").strip()
    comment = request.form.get("comment", "").strip()
    back = safe_back(request.form.get("back"))

    errors = []
    stall = db.session.get(FoodVendor, vendor_id) if vendor_id else None
    if stall is None or stall.vendor_type != COURT:
        errors.append("Please choose a stall.")
    if len(dish) > 80:
        errors.append("The dish name must be 80 characters or fewer.")
    if not 5 <= len(comment) <= 300:
        errors.append("Please write between 5 and 300 characters about what is good here.")
    if stall and not errors:
        already = StallTip.query.filter_by(user_id=current_user.id, vendor_id=stall.id).count()
        if already >= MAX_TIPS_PER_STALL:
            errors.append(f"You have already shared {MAX_TIPS_PER_STALL} tips for this stall.")

    if errors:
        for message in errors:
            flash(message, "danger")
        return redirect(back)

    db.session.add(StallTip(user_id=current_user.id, vendor_id=stall.id, dish=dish or None, comment=comment))
    db.session.commit()
    flash("Thanks! Your tip was shared.", "success")
    return redirect(back)


@food_bp.route("/tips/<int:tip_id>/delete", methods=["POST"])
@login_required
def delete_tip(tip_id):
    tip = db.session.get(StallTip, tip_id)
    if tip is None:
        abort(404)
    if not (current_user.is_admin or tip.user_id == current_user.id):
        abort(403)                           # students can only delete their own tips
    db.session.delete(tip)
    db.session.commit()
    flash("Tip deleted.", "info")
    return redirect(safe_back(request.form.get("back")))