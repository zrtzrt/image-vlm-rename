from datetime import datetime, timezone
from models import db


def _format_size(size_bytes):
    """Format bytes to human readable string."""
    if not size_bytes:
        return "0 B"
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


class UsageLog(db.Model):
    __tablename__ = "usage_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=True)
    action = db.Column(db.String(50), nullable=False)  # upload/recognize/download
    detail = db.Column(db.Text)
    image_count = db.Column(db.Integer, default=0)
    file_size = db.Column(db.Integer, default=0)  # bytes
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "task_id": self.task_id,
            "action": self.action,
            "detail": self.detail,
            "image_count": self.image_count,
            "file_size": self.file_size,
            "file_size_display": _format_size(self.file_size),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UserUsage(db.Model):
    __tablename__ = "user_usages"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    total_tasks = db.Column(db.Integer, default=0)
    total_images = db.Column(db.Integer, default=0)
    total_recognitions = db.Column(db.Integer, default=0)
    total_downloads = db.Column(db.Integer, default=0)
    total_upload_size = db.Column(db.Integer, default=0)  # bytes
    total_download_size = db.Column(db.Integer, default=0)  # bytes
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "total_tasks": self.total_tasks or 0,
            "total_images": self.total_images or 0,
            "total_recognitions": self.total_recognitions or 0,
            "total_downloads": self.total_downloads or 0,
            "total_upload_size": self.total_upload_size or 0,
            "total_upload_size_display": _format_size(self.total_upload_size),
            "total_download_size": self.total_download_size or 0,
            "total_download_size_display": _format_size(self.total_download_size),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    @classmethod
    def increment(cls, user_id, field, count=1):
        usage = cls.query.filter_by(user_id=user_id).first()
        if not usage:
            usage = cls(user_id=user_id)
            db.session.add(usage)
            db.session.flush()
        current = getattr(usage, field) or 0
        setattr(usage, field, current + count)
        usage.updated_at = datetime.now(timezone.utc)
        db.session.commit()
