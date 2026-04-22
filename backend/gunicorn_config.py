from app import app, db

accesslog = "-"


def _migrate_db():
    """Add missing columns to existing tables (SQLite doesn't support ALTER ADD COLUMN well, but simple cases work)."""
    from sqlalchemy import inspect
    insp = inspect(db.engine)
    # tasks table
    tasks_cols = {c['name'] for c in insp.get_columns('tasks')}
    if 'error' not in tasks_cols:
        db.session.execute(db.text('ALTER TABLE tasks ADD COLUMN error VARCHAR(500)'))
    # task_images table
    images_cols = {c['name'] for c in insp.get_columns('task_images')}
    if 'error' not in images_cols:
        db.session.execute(db.text('ALTER TABLE task_images ADD COLUMN error VARCHAR(500)'))
    db.session.commit()


def on_starting(server):
    """Run once before workers are forked."""
    with app.app_context():
        db.create_all()
        _migrate_db()
        from app import _ensure_admin
        _ensure_admin(app)
