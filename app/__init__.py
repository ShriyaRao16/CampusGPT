import click
from flask import Flask, render_template

from config import Config

from .extensions import db, login_manager


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    Config.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)

    from . import models  # noqa: F401  (registers the tables)
    from .routes.admin import admin_bp
    from .routes.auth import auth_bp
    from .routes.chat import chat_bp
    from .routes.food import food_bp
    from .routes.lostfound import lostfound_bp
    from .routes.main import main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(lostfound_bp)
    app.register_blueprint(food_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", code=403,
                               message="You don't have permission to view this page."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404,
                               message="That page could not be found."), 404

    @app.errorhandler(413)
    def too_large(_e):
        return render_template("error.html", code=413,
                               message="That file is too large. Photos must be under 5 MB."), 413

    with app.app_context():
        db.create_all()

    # Admins are created from the command line, never through public registration.
    @app.cli.command("create-admin")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option()
    def create_admin(name, email, password):
        email = email.strip().lower()
        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters.")
        if models.User.query.filter_by(email=email).first():
            raise click.ClickException("A user with this email already exists.")
        admin = models.User(name=name.strip(), email=email, role="admin")
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Admin created: {email}")

    return app