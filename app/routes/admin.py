import re
from datetime import date

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..extensions import db
from ..models import FoodVendor, LostFoundItem, MenuItem, StallTip, User, VendorMenuItem
from .food import COURT, DAYS, MEAL_LABELS, MEALS

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

PHONE_RE = re.compile(r"^[0-9+\s-]{6,20}$")


@admin_bp.before_request
def require_admin():
    """Runs before EVERY admin route: visitors who are not logged in go to login, students get a 403."""
    if not current_user.is_authenticated:
        return current_app.login_manager.unauthorized()
    if not current_user.is_admin:
        abort(403)


# ---------------------------------------------------------------- helpers
def back_to(default_endpoint):
    """Redirect to the page the form came from (only our own /admin pages are accepted)."""
    url = request.form.get("back", "")
    if url.startswith("/admin") and not url.startswith("//"):
        return redirect(url)
    return redirect(url_for(default_endpoint))


def get_or_404(model, object_id):
    obj = db.session.get(model, object_id)
    if obj is None:
        abort(404)
    return obj


# --------------------------------------------------------------- overview
@admin_bp.route("/")
def dashboard():
    stats = {
        "students": User.query.filter_by(role="student").count(),
        "reports_open": LostFoundItem.query.filter_by(status="open").count(),
        "reports_recovered": LostFoundItem.query.filter_by(status="recovered").count(),
        "stalls": FoodVendor.query.count(),
        "dishes": VendorMenuItem.query.count(),
        "meals": MenuItem.query.count(),
        "tips": StallTip.query.count(),
    }
    return render_template(
        "admin/dashboard.html", stats=stats,
        recent_reports=LostFoundItem.query.order_by(LostFoundItem.created_at.desc()).limit(5).all(),
        recent_tips=StallTip.query.order_by(StallTip.created_at.desc()).limit(5).all(),
    )


# ------------------------------------------------------------ lost & found
@admin_bp.route("/lost-found")
def lost_found():
    status = request.args.get("status", "all")
    report_type = request.args.get("type", "all")
    query = LostFoundItem.query
    if status in ("open", "recovered"):
        query = query.filter_by(status=status)
    if report_type in ("lost", "found"):
        query = query.filter_by(report_type=report_type)
    page_number = request.args.get("page", 1, type=int)
    pagination = query.order_by(LostFoundItem.created_at.desc()).paginate(
        page=page_number, per_page=15, error_out=False)
    return render_template("admin/lost_found.html", pagination=pagination, status=status, report_type=report_type)


@admin_bp.route("/lost-found/<int:item_id>/status", methods=["POST"])
def set_status(item_id):
    item = get_or_404(LostFoundItem, item_id)
    new_status = request.form.get("status", "")
    if new_status not in ("open", "recovered"):
        abort(400)
    item.status = new_status
    db.session.commit()
    flash(f"'{item.item_name}' marked as {new_status}.", "success")
    return back_to("admin.lost_found")


@admin_bp.route("/lost-found/<int:item_id>/delete", methods=["POST"])
def delete_report(item_id):
    item = get_or_404(LostFoundItem, item_id)
    if item.image_filename:                      # also remove the uploaded photo from disk
        (current_app.config["UPLOAD_FOLDER"] / item.image_filename).unlink(missing_ok=True)
    db.session.delete(item)
    db.session.commit()
    flash("Report deleted.", "info")
    return back_to("admin.lost_found")


# -------------------------------------------------------------- mess menu
@admin_bp.route("/menu", methods=["GET", "POST"])
def menu():
    day = request.values.get("day", date.today().weekday(), type=int)
    if not 0 <= day <= 6:
        day = 0

    entries = {m.meal_type: m for m in MenuItem.query.filter_by(day_of_week=day).all()}
    values = {meal: {"description": entries[meal].description if meal in entries else "",
                     "timing": (entries[meal].timing or "") if meal in entries else ""} for meal in MEALS}

    if request.method == "POST":
        errors, cleaned = [], {}
        for meal in MEALS:
            raw = request.form.get(f"desc_{meal}", "")
            dishes = [d.strip() for d in raw.replace("\n", ",").split(",") if d.strip()]
            description = ", ".join(dishes)          # always stored with ", " between dishes
            timing = request.form.get(f"timing_{meal}", "").strip()
            if len(description) > 1500:
                errors.append(f"{MEAL_LABELS[meal]}: the dish list is too long (max 1500 characters).")
            if len(timing) > 40:
                errors.append(f"{MEAL_LABELS[meal]}: the timing must be 40 characters or fewer.")
            cleaned[meal] = {"description": description, "timing": timing}

        if errors:
            for message in errors:
                flash(message, "danger")
            values = cleaned                         # keep what the admin typed
        else:
            for meal, data in cleaned.items():
                entry = entries.get(meal)
                if not data["description"]:          # an empty box removes that meal
                    if entry:
                        db.session.delete(entry)
                    continue
                if entry is None:
                    entry = MenuItem(day_of_week=day, meal_type=meal)
                    db.session.add(entry)
                entry.description = data["description"]
                entry.timing = data["timing"] or None
                entry.is_sample = False
            db.session.commit()
            flash(f"{DAYS[day]}'s menu was saved.", "success")
            return redirect(url_for("admin.menu", day=day))

    return render_template("admin/menu.html", day=day, days=DAYS, meals=MEALS, meal_labels=MEAL_LABELS, values=values)


# ----------------------------------------------------------------- stalls
def read_stall_form(form):
    data = {
        "name": form.get("name", "").strip(),
        "contact_number": form.get("contact_number", "").strip(),
        "location": form.get("location", "").strip(),
        "opening_hours": form.get("opening_hours", "").strip(),
        "food_available": form.get("food_available", "").strip(),
    }
    errors = []
    if not 2 <= len(data["name"]) <= 100:
        errors.append("The stall name must be between 2 and 100 characters.")
    if data["contact_number"] and not PHONE_RE.match(data["contact_number"]):
        errors.append("The phone number may only contain digits, spaces, + and - (6 to 20 characters).")
    if len(data["location"]) > 160:
        errors.append("The location must be 160 characters or fewer.")
    if len(data["opening_hours"]) > 80:
        errors.append("The opening hours must be 80 characters or fewer.")
    if len(data["food_available"]) > 255:
        errors.append("The cuisine text must be 255 characters or fewer.")
    return data, errors


def apply_stall_data(stall, data):
    stall.name = data["name"]
    for field in ("contact_number", "location", "opening_hours", "food_available"):
        setattr(stall, field, data[field] or None)     # empty text is stored as "not listed"


@admin_bp.route("/stalls")
def stalls():
    vendors = FoodVendor.query.order_by(FoodVendor.name).all()
    dish_counts = dict(db.session.query(VendorMenuItem.vendor_id, db.func.count(VendorMenuItem.id))
                       .group_by(VendorMenuItem.vendor_id).all())
    return render_template("admin/stalls.html", vendors=vendors, dish_counts=dish_counts)


@admin_bp.route("/stalls/new", methods=["GET", "POST"])
def stall_new():
    data = {}
    if request.method == "POST":
        data, errors = read_stall_form(request.form)
        if not errors:
            stall = FoodVendor(vendor_type=COURT, is_sample=False)
            apply_stall_data(stall, data)
            db.session.add(stall)
            db.session.commit()
            flash("Stall added. You can now add its dishes below.", "success")
            return redirect(url_for("admin.stall_edit", vendor_id=stall.id))
        for message in errors:
            flash(message, "danger")
    return render_template("admin/stall_form.html", stall=None, data=data, dishes=[])


@admin_bp.route("/stalls/<int:vendor_id>", methods=["GET", "POST"])
def stall_edit(vendor_id):
    stall = get_or_404(FoodVendor, vendor_id)
    data = {"name": stall.name, "contact_number": stall.contact_number or "", "location": stall.location or "",
            "opening_hours": stall.opening_hours or "", "food_available": stall.food_available or ""}
    if request.method == "POST":
        data, errors = read_stall_form(request.form)
        if not errors:
            apply_stall_data(stall, data)
            db.session.commit()
            flash("Stall details saved.", "success")
            return redirect(url_for("admin.stall_edit", vendor_id=stall.id))
        for message in errors:
            flash(message, "danger")
    return render_template("admin/stall_form.html", stall=stall, data=data, dishes=stall.menu_items)


@admin_bp.route("/stalls/<int:vendor_id>/delete", methods=["POST"])
def stall_delete(vendor_id):
    stall = get_or_404(FoodVendor, vendor_id)
    db.session.delete(stall)                       # its dishes and tips are deleted with it
    db.session.commit()
    flash(f"'{stall.name}' was deleted.", "info")
    return redirect(url_for("admin.stalls"))


def read_dish_form(form):
    section = form.get("section", "").strip()
    name = form.get("name", "").strip()
    price = form.get("price", type=int)
    errors = []
    if not 1 <= len(section) <= 80:
        errors.append("The dish category must be between 1 and 80 characters.")
    if not 1 <= len(name) <= 120:
        errors.append("The dish name must be between 1 and 120 characters.")
    if price is None or not 1 <= price <= 5000:
        errors.append("The price must be a number between 1 and 5000.")
    return section, name, price, errors


@admin_bp.route("/stalls/<int:vendor_id>/dishes/add", methods=["POST"])
def dish_add(vendor_id):
    stall = get_or_404(FoodVendor, vendor_id)
    section, name, price, errors = read_dish_form(request.form)
    if errors:
        for message in errors:
            flash(message, "danger")
    else:
        db.session.add(VendorMenuItem(vendor_id=stall.id, section=section, name=name, price=price))
        db.session.commit()
        flash(f"'{name}' was added.", "success")
    return redirect(url_for("admin.stall_edit", vendor_id=stall.id))


@admin_bp.route("/dishes/<int:dish_id>", methods=["POST"])
def dish_update(dish_id):
    dish = get_or_404(VendorMenuItem, dish_id)
    vendor_id = dish.vendor_id
    if request.form.get("action") == "delete":
        db.session.delete(dish)
        db.session.commit()
        flash("Dish deleted.", "info")
    else:
        section, name, price, errors = read_dish_form(request.form)
        if errors:
            for message in errors:
                flash(message, "danger")
        else:
            dish.section, dish.name, dish.price = section, name, price
            db.session.commit()
            flash(f"'{name}' was updated.", "success")
    return redirect(url_for("admin.stall_edit", vendor_id=vendor_id))


# ------------------------------------------------------------ student tips
@admin_bp.route("/tips")
def tips():
    page_number = request.args.get("page", 1, type=int)
    pagination = StallTip.query.order_by(StallTip.created_at.desc()).paginate(
        page=page_number, per_page=15, error_out=False)
    return render_template("admin/tips.html", pagination=pagination)


@admin_bp.route("/tips/<int:tip_id>/delete", methods=["POST"])
def tip_delete(tip_id):
    tip = get_or_404(StallTip, tip_id)
    db.session.delete(tip)
    db.session.commit()
    flash("Tip deleted.", "info")
    return back_to("admin.tips")