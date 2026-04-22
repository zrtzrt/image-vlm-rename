from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from config import Config
from models import db


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    config_class.init_app(app)

    CORS(app, supports_credentials=True)
    JWTManager(app)
    db.init_app(app)
    Migrate(app, db)

    from routes.auth import auth_bp
    from routes.task import task_bp
    from routes.settings import settings_bp
    from routes.admin import admin_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(task_bp, url_prefix="/api/tasks")
    app.register_blueprint(settings_bp, url_prefix="/api/settings")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")

    return app


def _ensure_admin(app):
    from models.user import User
    if not User.query.filter_by(role="admin").first():
        admin = User(username="admin", role="admin")
        admin.password_hash = _hash_password("admin123")
        db.session.add(admin)
        db.session.commit()


def _hash_password(password):
    from werkzeug.security import generate_password_hash
    return generate_password_hash(password, method="pbkdf2:sha256")


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
