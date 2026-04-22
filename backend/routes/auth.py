from functools import wraps
from flask import Blueprint, request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    get_jwt_identity,
)
from models import db
from models.user import User
from models.usage_log import UserUsage

auth_bp = Blueprint("auth", __name__)


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user_id = int(get_jwt_identity())
        user = User.query.get(user_id)
        if not user or not user.is_admin():
            return jsonify(msg="Admin access required"), 403
        return fn(*args, **kwargs)
    return wrapper


@auth_bp.route("/register", methods=["POST"])
def register():
    # Check if registration is allowed
    if not current_app.config.get("ALLOW_REGISTRATION", False):
        return jsonify(msg="Registration is disabled. Contact admin."), 403

    data = request.get_json()
    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify(msg="Username and password are required"), 400
    if len(username) < 3 or len(username) > 80:
        return jsonify(msg="Username must be 3-80 characters"), 400
    if len(password) < 6:
        return jsonify(msg="Password must be at least 6 characters"), 400

    if User.query.filter_by(username=username).first():
        return jsonify(msg="Username already exists"), 409

    user = User(username=username, password_hash=generate_password_hash(password, method="pbkdf2:sha256"), role="user")
    db.session.add(user)
    db.session.flush()

    usage = UserUsage(user_id=user.id)
    db.session.add(usage)
    db.session.commit()

    token = create_access_token(identity=str(user.id))
    return jsonify(token=token, user=user.to_dict()), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    username = data.get("username", "")
    password = data.get("password", "")

    user = User.query.filter_by(username=username).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify(msg="Invalid username or password"), 401

    token = create_access_token(identity=str(user.id))
    return jsonify(token=token, user=user.to_dict())


@auth_bp.route("/profile", methods=["GET"])
@jwt_required()
def profile():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return jsonify(msg="User not found"), 404
    return jsonify(user=user.to_dict())


@auth_bp.route("/change-password", methods=["POST"])
@jwt_required()
def change_password():
    user_id = int(get_jwt_identity())
    data = request.get_json()
    old_password = data.get("old_password", "")
    new_password = data.get("new_password", "")

    user = User.query.get(user_id)
    if not check_password_hash(user.password_hash, old_password):
        return jsonify(msg="Old password is incorrect"), 400
    if len(new_password) < 6:
        return jsonify(msg="New password must be at least 6 characters"), 400

    user.password_hash = generate_password_hash(new_password, method="pbkdf2:sha256")
    db.session.commit()
    return jsonify(msg="Password changed")
