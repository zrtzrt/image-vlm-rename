import os
from app import app, db, _ensure_admin

port = int(os.environ.get("FLASK_PORT", 5001))

with app.app_context():
    db.create_all()
    # Auto-migrate: add missing columns
    from sqlalchemy import inspect
    insp = inspect(db.engine)
    tasks_cols = {c['name'] for c in insp.get_columns('tasks')}
    if 'error' not in tasks_cols:
        db.session.execute(db.text('ALTER TABLE tasks ADD COLUMN error VARCHAR(500)'))
    images_cols = {c['name'] for c in insp.get_columns('task_images')}
    if 'error' not in images_cols:
        db.session.execute(db.text('ALTER TABLE task_images ADD COLUMN error VARCHAR(500)'))
    db.session.commit()
    _ensure_admin(app)

app.run(host='0.0.0.0', port=port, debug=True)
