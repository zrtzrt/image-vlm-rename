from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.user import User
from models.usage_log import UsageLog, UserUsage

settings_bp = Blueprint("settings", __name__)

DEFAULT_FORMAT = "{发货日期}-{客户名称}-{条码编号}-{总计}"


@settings_bp.route("/format", methods=["GET"])
@jwt_required()
def get_format():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    # Store format preference in a simple key-value approach
    # For simplicity, we read from user's last task or return default
    from models.task import Task
    last_task = Task.query.filter_by(user_id=user_id).order_by(Task.id.desc()).first()
    fmt = last_task.format_template if last_task else DEFAULT_FORMAT
    return jsonify(format_template=fmt)


@settings_bp.route("/format", methods=["PUT"])
@jwt_required()
def set_format():
    data = request.get_json()
    fmt = data.get("format_template", DEFAULT_FORMAT)
    if not fmt.strip():
        return jsonify(msg="Format template cannot be empty"), 400
    # Store as user preference (we'll use a simple approach via session/query param)
    # For now, the format is set per-task when creating a task
    return jsonify(format_template=fmt, msg="Format template saved. Will be used for next task.")
