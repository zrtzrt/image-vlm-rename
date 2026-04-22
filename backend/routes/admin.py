from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash
from models import db
from models.user import User
from models.usage_log import UsageLog, UserUsage
from routes.auth import admin_required

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/users", methods=["GET"])
@admin_required
def list_users():
    users = User.query.order_by(User.created_at.desc()).all()
    result = []
    for u in users:
        usage = UserUsage.query.filter_by(user_id=u.id).first()
        result.append({
            **u.to_dict(),
            "usage": usage.to_dict() if usage else None,
        })
    return jsonify(users=result)


@admin_bp.route("/users", methods=["POST"])
@admin_required
def create_user():
    data = request.get_json()
    username = data.get("username", "").strip()
    password = data.get("password", "")
    role = data.get("role", "user")

    if not username or not password:
        return jsonify(msg="Username and password are required"), 400
    if len(username) < 3:
        return jsonify(msg="Username must be at least 3 characters"), 400
    if len(password) < 6:
        return jsonify(msg="Password must be at least 6 characters"), 400
    if role not in ("admin", "user"):
        return jsonify(msg="Invalid role"), 400

    if User.query.filter_by(username=username).first():
        return jsonify(msg="Username already exists"), 409

    user = User(
        username=username,
        password_hash=generate_password_hash(password, method="pbkdf2:sha256"),
        role=role,
    )
    db.session.add(user)
    db.session.flush()

    usage = UserUsage(user_id=user.id)
    db.session.add(usage)
    db.session.commit()

    return jsonify(user=user.to_dict()), 201


@admin_bp.route("/users/<int:user_id>/role", methods=["PUT"])
@admin_required
def update_user_role(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify(msg="User not found"), 404

    data = request.get_json()
    role = data.get("role")
    if role not in ("admin", "user"):
        return jsonify(msg="Invalid role"), 400

    user.role = role
    db.session.commit()
    return jsonify(user=user.to_dict())


@admin_bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
@admin_required
def reset_user_password(user_id):
    data = request.get_json()
    new_password = data.get("new_password", "")
    if len(new_password) < 6:
        return jsonify(msg="Password must be at least 6 characters"), 400

    user = User.query.get(user_id)
    if not user:
        return jsonify(msg="User not found"), 404

    user.password_hash = generate_password_hash(new_password, method="pbkdf2:sha256")
    db.session.commit()
    return jsonify(msg="Password reset")


@admin_bp.route("/users/<int:user_id>", methods=["DELETE"])
@admin_required
def delete_user(user_id):
    current_id = int(get_jwt_identity())
    if user_id == current_id:
        return jsonify(msg="Cannot delete yourself"), 400

    user = User.query.get(user_id)
    if not user:
        return jsonify(msg="User not found"), 404

    db.session.delete(user)
    db.session.commit()
    return jsonify(msg="User deleted")


@admin_bp.route("/usage", methods=["GET"])
@admin_required
def global_usage():
    usages = UserUsage.query.all()
    total = {
        "total_users": len(usages),
        "total_tasks": sum(u.total_tasks or 0 for u in usages),
        "total_images": sum(u.total_images or 0 for u in usages),
        "total_recognitions": sum(u.total_recognitions or 0 for u in usages),
        "total_downloads": sum(u.total_downloads or 0 for u in usages),
        "total_upload_size": sum(u.total_upload_size or 0 for u in usages),
        "total_download_size": sum(u.total_download_size or 0 for u in usages),
    }
    return jsonify(
        summary=total,
        details=[u.to_dict() for u in usages],
    )


@admin_bp.route("/logs", methods=["GET"])
@admin_required
def all_logs():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)

    pagination = UsageLog.query.order_by(UsageLog.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify(
        logs=[log.to_dict() for log in pagination.items],
        total=pagination.total,
        page=page,
        per_page=per_page,
    )
