import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-jwt-secret-change-in-production")
    JWT_ACCESS_TOKEN_EXPIRES = int(os.environ.get("JWT_EXPIRATION_HOURS", 24)) * 3600

    # Database
    DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(DATA_DIR, 'db', 'rename.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # LLM
    LLM_API_BASE = os.environ.get("LLM_API_BASE", "http://192.168.0.100:1234")
    LLM_API_KEY = os.environ.get("LLM_API_KEY", "lm-studio")
    LLM_MODEL = os.environ.get("LLM_MODEL", "default-model")

    # Recognition concurrency
    LLM_CONCURRENCY = int(os.environ.get("LLM_CONCURRENCY", 3))

    # Disable self-registration
    ALLOW_REGISTRATION = os.environ.get("ALLOW_REGISTRATION", "false").lower() == "true"

    # Image storage
    IMAGE_DIR = os.environ.get("IMAGE_DIR", os.path.join(DATA_DIR, "images"))

    # Upload
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "bmp", "webp"}

    @staticmethod
    def init_app(app):
        os.makedirs(os.path.join(Config.DATA_DIR, "db"), exist_ok=True)
        os.makedirs(Config.IMAGE_DIR, exist_ok=True)
