import os
import json
import zipfile
import tempfile
import threading
import logging
from concurrent.futures import ThreadPoolExecutor
from flask import Blueprint, request, jsonify, send_file, send_from_directory, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename
from models import db
from models.task import Task, TaskImage
from models.usage_log import UsageLog, UserUsage
from services.llm_service import recognize_image
from services.rename_service import generate_new_filename, build_llm_prompt

task_bp = Blueprint("task", __name__)
logger = logging.getLogger(__name__)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in current_app.config["ALLOWED_EXTENSIONS"]


def _run_recognition(app, task_id, user_id):
    """Background recognition task - runs in a separate thread."""
    with app.app_context():
        try:
            task = Task.query.get(task_id)
            if not task:
                return

            task.status = "processing"
            db.session.commit()

            image_dir = app.config["IMAGE_DIR"]
            llm_config = {
                "LLM_API_BASE": app.config["LLM_API_BASE"],
                "LLM_API_KEY": app.config["LLM_API_KEY"],
                "LLM_MODEL": app.config["LLM_MODEL"],
            }
            logger.info(f"LLM config: base={llm_config['LLM_API_BASE']}, model={llm_config['LLM_MODEL']}, key={'***' if llm_config['LLM_API_KEY'] else '(empty)'}")
            concurrency = app.config.get("LLM_CONCURRENCY", 3)

            # Build dynamic prompt from template
            custom_prompt = build_llm_prompt(task.format_template)

            images = list(task.images)
            total = len(images)
            recognized_count = 0
            errors = []

            def recognize_one(img):
                full_path = os.path.join(image_dir, img.file_path)
                if not os.path.exists(full_path):
                    return None, f"File not found: {img.original_name}"
                return recognize_image(full_path, custom_prompt=custom_prompt, config=llm_config)

            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                future_map = {pool.submit(recognize_one, img): img for img in images}
                for future in future_map:
                    img = future_map[future]
                    try:
                        result, error = future.result()
                    except Exception as e:
                        error = str(e)
                        result = None

                    if error:
                        errors.append(f"{img.original_name}: {error}")
                        img.new_name = img.original_name
                        img.error = error
                    else:
                        img.llm_response = json.dumps(result, ensure_ascii=False)
                        img.new_name = generate_new_filename(img.original_name, result, task.format_template)
                        img.error = None
                        recognized_count += 1

                    done = recognized_count + len(errors)
                    task.progress = f"{done}/{total}"
                    db.session.commit()

            task.status = "done" if recognized_count > 0 else "failed"
            task.progress = f"{total}/{total}"
            if errors:
                task.error = "; ".join(errors)
            else:
                task.error = None
            db.session.commit()

            # Rename physical files
            for img in task.images:
                if img.new_name and img.new_name != img.original_name:
                    old_path = os.path.join(image_dir, img.file_path)
                    if os.path.exists(old_path):
                        task_dir_path = os.path.dirname(old_path)
                        new_path = os.path.join(task_dir_path, img.new_name)
                        if os.path.exists(new_path) and new_path != old_path:
                            base, ext = os.path.splitext(img.new_name)
                            counter = 1
                            while os.path.exists(os.path.join(task_dir_path, f"{base}_{counter}{ext}")):
                                counter += 1
                            img.new_name = f"{base}_{counter}{ext}"
                            new_path = os.path.join(task_dir_path, img.new_name)
                        try:
                            os.rename(old_path, new_path)
                            img.file_path = os.path.join(str(task.id), img.new_name)
                        except OSError as e:
                            logger.warning(f"Failed to rename file: {e}")
            db.session.commit()

            # Log usage
            log = UsageLog(user_id=user_id, task_id=task.id, action="recognize",
                           image_count=recognized_count,
                           detail=json.dumps(errors, ensure_ascii=False) if errors else None)
            db.session.add(log)
            UserUsage.increment(user_id, "total_recognitions", recognized_count)
            db.session.commit()

        except Exception as e:
            logger.error(f"Recognition error for task {task_id}: {e}", exc_info=True)
            try:
                task = Task.query.get(task_id)
                if task:
                    task.status = "failed"
                    task.error = str(e)
                    db.session.commit()
            except:
                pass


@task_bp.route("", methods=["POST"])
@jwt_required()
def create_task():
    user_id = int(get_jwt_identity())
    files = request.files.getlist("images")
    format_template = request.form.get("format_template", "{发货日期}-{客户名称}-{条码编号}-{总计}")

    if not files or all(f.filename == "" for f in files):
        return jsonify(msg="No images provided"), 400

    valid_files = [f for f in files if f.filename and allowed_file(f.filename)]
    if not valid_files:
        return jsonify(msg="No valid image files. Allowed: png, jpg, jpeg, gif, bmp, webp"), 400

    task = Task(user_id=user_id, format_template=format_template, status="pending", image_count=len(valid_files), progress="0/0")
    db.session.add(task)
    db.session.flush()

    # Save images
    task_dir = os.path.join(current_app.config["IMAGE_DIR"], str(task.id))
    os.makedirs(task_dir, exist_ok=True)

    saved_count = 0
    total_size = 0
    for f in valid_files:
        original_name = secure_filename(f.filename)
        file_path = os.path.join(task_dir, original_name)
        f.save(file_path)

        file_size = os.path.getsize(file_path)
        total_size += file_size

        img = TaskImage(
            task_id=task.id,
            original_name=original_name,
            file_path=os.path.join(str(task.id), original_name),
            file_size=file_size,
        )
        db.session.add(img)
        saved_count += 1

    db.session.commit()

    # Log usage with file size
    log = UsageLog(user_id=user_id, task_id=task.id, action="upload", image_count=saved_count, file_size=total_size)
    db.session.add(log)
    UserUsage.increment(user_id, "total_tasks")
    UserUsage.increment(user_id, "total_images", saved_count)
    UserUsage.increment(user_id, "total_upload_size", total_size)
    db.session.commit()

    # Auto-start recognition in background
    app = current_app._get_current_object()
    t = threading.Thread(target=_run_recognition, args=(app, task.id, user_id), daemon=True)
    t.start()

    return jsonify(task=task.to_dict(include_images=True)), 201


@task_bp.route("", methods=["GET"])
@jwt_required()
def list_tasks():
    user_id = int(get_jwt_identity())
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 10, type=int)

    pagination = Task.query.filter_by(user_id=user_id).order_by(Task.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify(
        tasks=[t.to_dict() for t in pagination.items],
        total=pagination.total,
        page=page,
        per_page=per_page,
    )


@task_bp.route("/<int:task_id>", methods=["GET"])
@jwt_required()
def get_task(task_id):
    user_id = int(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, user_id=user_id).first()
    if not task:
        return jsonify(msg="Task not found"), 404
    return jsonify(task=task.to_dict(include_images=True))


@task_bp.route("/<int:task_id>/recognize", methods=["POST"])
@jwt_required()
def recognize_task(task_id):
    user_id = int(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, user_id=user_id).first()
    if not task:
        return jsonify(msg="Task not found"), 404

    if task.status == "processing":
        return jsonify(msg="Task is already being processed"), 400

    task.progress = "0/0"
    task.error = None
    db.session.commit()

    app = current_app._get_current_object()
    t = threading.Thread(target=_run_recognition, args=(app, task.id, user_id), daemon=True)
    t.start()

    return jsonify(task=task.to_dict(include_images=True), msg="Recognition started")


@task_bp.route("/<int:task_id>/images/<int:image_id>", methods=["PUT"])
@jwt_required()
def update_image(task_id, image_id):
    user_id = int(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, user_id=user_id).first()
    if not task:
        return jsonify(msg="Task not found"), 404

    img = TaskImage.query.filter_by(id=image_id, task_id=task_id).first()
    if not img:
        return jsonify(msg="Image not found"), 404

    data = request.get_json()

    if "llm_response" in data:
        img.llm_response = json.dumps(data["llm_response"], ensure_ascii=False) if isinstance(data["llm_response"], dict) else data["llm_response"]

    old_new_name = img.new_name
    if "new_name" in data:
        img.new_name = data["new_name"]
    elif "llm_response" in data and isinstance(data["llm_response"], dict):
        fields = data["llm_response"]
        img.new_name = generate_new_filename(img.original_name, fields, task.format_template)

    # Rename physical file if name changed
    if img.new_name and img.new_name != old_new_name:
        image_dir = current_app.config["IMAGE_DIR"]
        old_path = os.path.join(image_dir, img.file_path)
        if os.path.exists(old_path):
            task_dir_path = os.path.dirname(old_path)
            new_path = os.path.join(task_dir_path, img.new_name)
            if os.path.exists(new_path) and new_path != old_path:
                base, ext = os.path.splitext(img.new_name)
                counter = 1
                while os.path.exists(os.path.join(task_dir_path, f"{base}_{counter}{ext}")):
                    counter += 1
                img.new_name = f"{base}_{counter}{ext}"
                new_path = os.path.join(task_dir_path, img.new_name)
            try:
                os.rename(old_path, new_path)
                img.file_path = os.path.join(str(task.id), img.new_name)
            except OSError:
                pass

    db.session.commit()
    return jsonify(image=img.to_dict())


@task_bp.route("/<int:task_id>/download", methods=["GET"])
@jwt_required()
def download_task(task_id):
    user_id = int(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, user_id=user_id).first()
    if not task:
        return jsonify(msg="Task not found"), 404

    if task.status not in ("done", "failed"):
        return jsonify(msg="Task is not completed yet"), 400

    image_dir = current_app.config["IMAGE_DIR"]
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
    try:
        with zipfile.ZipFile(tmp.name, "w", zipfile.ZIP_DEFLATED) as zf:
            for img in task.images:
                full_path = os.path.join(image_dir, img.file_path)
                if os.path.exists(full_path):
                    arcname = img.new_name or img.original_name
                    zf.write(full_path, arcname)

        zip_size = os.path.getsize(tmp.name)
        img_count = task.images.count()

        log = UsageLog(user_id=user_id, task_id=task.id, action="download", image_count=img_count, file_size=zip_size)
        db.session.add(log)
        UserUsage.increment(user_id, "total_downloads")
        UserUsage.increment(user_id, "total_download_size", zip_size)
        db.session.commit()

        return send_file(
            tmp.name,
            mimetype="application/zip",
            as_attachment=True,
            download_name=f"task_{task_id}.zip",
        )
    finally:
        import atexit
        atexit.register(lambda: os.unlink(tmp.name) if os.path.exists(tmp.name) else None)


@task_bp.route("/<int:task_id>", methods=["DELETE"])
@jwt_required()
def delete_task(task_id):
    user_id = int(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, user_id=user_id).first()
    if not task:
        return jsonify(msg="Task not found"), 404

    db.session.delete(task)
    db.session.commit()
    return jsonify(msg="Task deleted (images preserved on disk)")


@task_bp.route("/images/<path:file_path>", methods=["GET"])
def serve_image(file_path):
    """Serve uploaded images for preview."""
    image_dir = current_app.config["IMAGE_DIR"]
    directory = os.path.dirname(os.path.join(image_dir, file_path))
    filename = os.path.basename(file_path)
    if not os.path.exists(os.path.join(directory, filename)):
        return jsonify(msg="Image not found"), 404
    return send_from_directory(directory, filename)


@task_bp.route("/history", methods=["GET"])
@jwt_required()
def history():
    user_id = int(get_jwt_identity())
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)

    pagination = UsageLog.query.filter_by(user_id=user_id).order_by(UsageLog.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify(
        logs=[log.to_dict() for log in pagination.items],
        total=pagination.total,
        page=page,
        per_page=per_page,
    )


@task_bp.route("/usage", methods=["GET"])
@jwt_required()
def my_usage():
    user_id = int(get_jwt_identity())
    usage = UserUsage.query.filter_by(user_id=user_id).first()
    return jsonify(usage=usage.to_dict() if usage else {
        "total_tasks": 0, "total_images": 0,
        "total_recognitions": 0, "total_downloads": 0,
        "total_upload_size": 0, "total_download_size": 0,
    })
