import uuid
from datetime import date, datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import LostFoundItem
from ..services.matching import find_matches

lostfound_bp = Blueprint("lostfound", __name__, url_prefix="/lost-found")

# Category -> icon shown when an item has no photo. The keys are the allowed categories.
CATEGORY_ICONS = {
    "Electronics": "bi-phone",
    "Wallet & Cards": "bi-wallet2",
    "Keys": "bi-key",
    "Bags": "bi-backpack",
    "Clothing & Accessories": "bi-handbag",
    "Books & Stationery": "bi-book",
    "ID & Documents": "bi-person-vcard",
    "Other": "bi-box-seam",
}
CATEGORIES = list(CATEGORY_ICONS)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
PER_PAGE = 9


# ---------------------------------------------------------------- helpers
def detect_image_type(header):
    """Check the real file signature (first bytes), not just the file name."""
    if header.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    return None


def save_image(file_storage):
    """Validate and save an uploaded photo. Returns (filename, error_message)."""
    if not file_storage or not file_storage.filename:
        return None, None                      # the photo is optional

    name = file_storage.filename
    extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if extension not in ALLOWED_EXTENSIONS:
        return None, "Photo must be a JPG, PNG or WEBP image."

    header = file_storage.stream.read(12)
    file_storage.stream.seek(0)
    real_type = detect_image_type(header)
    if real_type is None:
        return None, "That file does not look like a valid image."

    # A random file name stops uploads from overwriting each other or using unsafe names.
    filename = f"{uuid.uuid4().hex}.{real_type}"
    file_storage.save(current_app.config["UPLOAD_FOLDER"] / filename)
    return filename, None


def validate_report(form):
    """Backend validation. Returns (clean_data, parsed_date, list_of_errors)."""
    data = {
        "report_type": form.get("report_type", ""),
        "item_name": form.get("item_name", "").strip(),
        "description": form.get("description", "").strip(),
        "category": form.get("category", ""),
        "location": form.get("location", "").strip(),
        "event_date": form.get("event_date", ""),
        "contact_info": form.get("contact_info", "").strip(),
    }
    errors = []

    if data["report_type"] not in ("lost", "found"):
        errors.append("Please choose whether you lost or found the item.")
    if not 2 <= len(data["item_name"]) <= 100:
        errors.append("Item name must be between 2 and 100 characters.")
    if not 10 <= len(data["description"]) <= 1000:
        errors.append("Description must be between 10 and 1000 characters.")
    if data["category"] not in CATEGORIES:
        errors.append("Please choose a category.")
    if not 2 <= len(data["location"]) <= 120:
        errors.append("Location must be between 2 and 120 characters.")
    if len(data["contact_info"]) > 120:
        errors.append("Contact details must be 120 characters or fewer.")

    event_date = None
    try:
        event_date = datetime.strptime(data["event_date"], "%Y-%m-%d").date()
        if event_date > date.today():
            errors.append("The date cannot be in the future.")
    except ValueError:
        errors.append("Please enter a valid date.")

    return data, event_date, errors


def get_item_or_404(item_id):
    item = db.session.get(LostFoundItem, item_id)
    if item is None:
        abort(404)
    return item


# ----------------------------------------------------------------- routes
@lostfound_bp.route("/")
@login_required
def browse():
    """List reports with search, filters and pagination."""
    q = request.args.get("q", "").strip()[:100]
    report_type = request.args.get("type", "")
    category = request.args.get("category", "")
    status = request.args.get("status", "open")          # open | recovered | all
    page = request.args.get("page", 1, type=int)

    query = LostFoundItem.query
    for word in q.split()[:5]:                           # every word must appear somewhere
        like = f"%{word}%"
        query = query.filter(db.or_(
            LostFoundItem.item_name.ilike(like),
            LostFoundItem.description.ilike(like),
            LostFoundItem.location.ilike(like),
        ))
    if report_type in ("lost", "found"):
        query = query.filter_by(report_type=report_type)
    if category in CATEGORIES:
        query = query.filter_by(category=category)
    if status in ("open", "recovered"):
        query = query.filter_by(status=status)

    pagination = query.order_by(LostFoundItem.created_at.desc()).paginate(
        page=page, per_page=PER_PAGE, error_out=False)

    return render_template(
        "lost_found/browse.html", pagination=pagination, items=pagination.items,
        categories=CATEGORIES, icons=CATEGORY_ICONS, q=q,
        selected_type=report_type, selected_category=category, selected_status=status,
    )


@lostfound_bp.route("/report", methods=["GET", "POST"])
@login_required
def report():
    """Show the report form (GET) or validate and save a new report (POST)."""
    default_type = request.args.get("type", "lost")
    form = {"report_type": default_type if default_type in ("lost", "found") else "lost"}

    if request.method == "POST":
        data, event_date, errors = validate_report(request.form)
        form = data

        filename = None
        if not errors:                                    # only save the photo if the rest is valid
            filename, image_error = save_image(request.files.get("photo"))
            if image_error:
                errors.append(image_error)

        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("lost_found/report.html", form=form, categories=CATEGORIES,
                                   today=date.today().isoformat()), 400

        item = LostFoundItem(
            user_id=current_user.id, report_type=data["report_type"], item_name=data["item_name"],
            description=data["description"], category=data["category"], location=data["location"],
            event_date=event_date, image_filename=filename, contact_info=data["contact_info"] or None,
        )
        db.session.add(item)
        db.session.commit()

        matches = find_matches(item)
        if matches:
            flash(f"Report submitted. We found {len(matches)} possible match(es) below.", "success")
        else:
            flash("Report submitted. Possible matches will appear on this page as new reports come in.", "success")
        return redirect(url_for("lostfound.detail", item_id=item.id))

    return render_template("lost_found/report.html", form=form, categories=CATEGORIES,
                           today=date.today().isoformat())


@lostfound_bp.route("/<int:item_id>")
@login_required
def detail(item_id):
    """One report, its status controls and its possible matches."""
    item = get_item_or_404(item_id)
    can_manage = current_user.is_admin or item.user_id == current_user.id
    matches = find_matches(item) if item.status == "open" else []
    return render_template("lost_found/detail.html", item=item, matches=matches,
                           can_manage=can_manage, icons=CATEGORY_ICONS)


@lostfound_bp.route("/<int:item_id>/status", methods=["POST"])
@login_required
def update_status(item_id):
    """Change the recovery status. Only the reporter or an admin may do this."""
    item = get_item_or_404(item_id)
    if not (current_user.is_admin or item.user_id == current_user.id):
        abort(403)

    new_status = request.form.get("status", "")
    if new_status not in ("open", "recovered"):
        abort(400)

    item.status = new_status
    db.session.commit()
    flash("Marked as recovered." if new_status == "recovered" else "Report re-opened.", "success")
    return redirect(url_for("lostfound.detail", item_id=item.id))