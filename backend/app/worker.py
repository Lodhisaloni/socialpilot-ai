from celery import Celery
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .config import settings
from .models import Post

celery = Celery("socialpilot", broker=settings.redis_url, backend=settings.redis_url)
celery.conf.update(task_serializer="json", accept_content=["json"], result_serializer="json", timezone="UTC", enable_utc=True)
_engine = create_engine(settings.database_url, connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}, pool_pre_ping=True)
Session = sessionmaker(bind=_engine)

@celery.task(bind=True, max_retries=3, default_retry_delay=15)
def publish_post(self, post_id: int, idempotency_key: str):
    db = Session()
    try:
        post = db.query(Post).filter(Post.id == post_id).with_for_update().first()
        if not post: return {"status": "missing"}
        if post.status == "Published": return {"status": "already_published", "post_id": post.id}
        if post.status == "Processing": return {"status": "already_processing", "post_id": post.id}
        if not post.approved:
            post.status = "Failed"; post.last_error = "Publishing blocked: explicit approval is required."; db.commit()
            return {"status": "blocked"}
        if post.idempotency_key and post.idempotency_key != idempotency_key:
            return {"status": "duplicate_key_rejected"}
        post.status = "Processing"; db.commit()
        # Clearly labelled mock provider. Replace this adapter with official Meta Graph API calls.
        post.provider_post_id = f"MOCK-{post.id}-{idempotency_key[:8]}"
        post.status = "Published"; post.published_at = datetime.now(timezone.utc); post.last_error = None
        db.commit()
        return {"status": "Published", "provider": "Mock Publishing Provider", "provider_post_id": post.provider_post_id}
    except Exception as exc:
        db.rollback()
        post = db.get(Post, post_id)
        if post:
            post.retry_count += 1; post.status = "Failed"; post.last_error = str(exc)[:1000]; db.commit()
        raise self.retry(exc=exc)
    finally: db.close()

@celery.task

def dispatch_due_posts():
    db = Session()
    try:
        due = db.query(Post).filter(Post.status == "Scheduled", Post.approved.is_(True), Post.scheduled_at <= datetime.now(timezone.utc)).all()
        for post in due:
            key = post.idempotency_key or f"post-{post.id}-publish-v1"
            post.idempotency_key = key; post.status = "Queued"
            db.commit(); publish_post.delay(post.id, key)
        return len(due)
    finally: db.close()

celery.conf.beat_schedule = {"dispatch-due-posts-every-minute": {"task": "app.worker.dispatch_due_posts", "schedule": 60.0}}
