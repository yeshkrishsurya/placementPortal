import os
from flask import Flask
from config import Config
from app.database import init_app as db_init_app, get_db, init_db
from werkzeug.security import generate_password_hash


def create_app(config_class=None):
    app = Flask(__name__, template_folder='templates', static_folder='static')

    if config_class is None:
        app.config.from_object(Config)
    else:
        app.config.from_object(config_class)

    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Init DB
    db_init_app(app)

    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.company import company_bp
    from app.routes.student import student_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(company_bp, url_prefix='/company')
    app.register_blueprint(student_bp, url_prefix='/student')

    # Initialize DB and seed admin on first run
    with app.app_context():
        _initialize_db(app)

    return app


def _initialize_db(app):
    """Create tables and seed default admin if needed."""
    db = get_db()
    # Check if admins table exists
    exists = db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='admins'"
    ).fetchone()

    if not exists:
        init_db()
        # Seed default admin
        db.execute(
            "INSERT INTO admins (username, email, password_hash) VALUES (?, ?, ?)",
            ('admin', 'admin@placement.edu',
             generate_password_hash('admin123'))
        )
        db.commit()
