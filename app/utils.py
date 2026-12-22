from functools import wraps

from flask import abort, current_app
from flask_login import current_user


def admin_required(view):
    """Allow only logged-in admins. Anonymous users go to login; students get 403."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return current_app.login_manager.unauthorized()
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped