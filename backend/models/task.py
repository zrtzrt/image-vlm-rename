from datetime import datetime, timezone
from models import db


class Task(db.Model):
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    status = db.Column(db.String(20), default="pending")  # pending/processing/done/failed
    format_template = db.Column(db.String(200), default="{发货日期}-{客户名称}-{条码编号}-{总计}")
    image_count = db.Column(db.Integer, default=0)
    progress = db.Column(db.String(20), default="0/0")  # "3/10" means 3 of 10 recognized
    error = db.Column(db.String(500))  # task-level error message
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    images = db.relationship("TaskImage", backref="task", lazy="dynamic", cascade="all, delete-orphan")

    def to_dict(self, include_images=False):
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "status": self.status,
            "format_template": self.format_template,
            "image_count": self.image_count or self.images.count(),
            "progress": self.progress,
            "error": self.error,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_images:
            data["images"] = [img.to_dict() for img in self.images]
        return data


class TaskImage(db.Model):
    __tablename__ = "task_images"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=False)
    original_name = db.Column(db.String(256), nullable=False)
    new_name = db.Column(db.String(256))
    llm_response = db.Column(db.Text)  # JSON string from LLM
    error = db.Column(db.String(500))  # recognition error message
    file_path = db.Column(db.String(512), nullable=False)  # relative path under IMAGE_DIR
    file_size = db.Column(db.Integer, default=0)  # bytes
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        import json
        response = None
        if self.llm_response:
            try:
                response = json.loads(self.llm_response)
            except (json.JSONDecodeError, TypeError):
                response = self.llm_response
        return {
            "id": self.id,
            "task_id": self.task_id,
            "original_name": self.original_name,
            "new_name": self.new_name,
            "llm_response": response,
            "error": self.error,
            "file_path": self.file_path,
            "file_size": self.file_size,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
