from datetime import datetime, timezone
from uuid import uuid4
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from .database import Base, engine, get_db
from .models import User, Post, ApprovalEvent
from .schemas import AuthIn, TokenOut, GenerateIn, PostUpdate, ScheduleIn, RejectIn, PostOut
from .security import hash_password, verify_password, create_token, current_user
from .ai import generate_content
from .worker import publish_post
from .config import settings

Base.metadata.create_all(bind=engine)
app = FastAPI(title="SocialPilot AI API", version="1.0.0", description="AI-assisted social content approval and publishing workflow")
app.add_middleware(CORSMiddleware, allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/api/health")
def health(): return {"status": "ok", "service": "SocialPilot AI API"}

@app.post("/api/auth/register", response_model=TokenOut)
def register(data: AuthIn, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    if db.query(User).filter(User.email == email).first(): raise HTTPException(409, "Email already registered")
    user = User(email=email, password_hash=hash_password(data.password)); db.add(user); db.commit(); db.refresh(user)
    return {"access_token": create_token(user.id)}

@app.post("/api/auth/login", response_model=TokenOut)
def login(data: AuthIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email.strip().lower()).first()
    if not user or not verify_password(data.password, user.password_hash): raise HTTPException(401, "Incorrect email or password")
    return {"access_token": create_token(user.id)}

@app.post("/api/posts/generate")
def generate(data: GenerateIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    generated = generate_content(data.model_dump())
    post = Post(user_id=user.id, business_name=data.business_name, business_details=data.business_details, topic=data.topic, audience=data.audience, tone=data.tone, platform=data.platform, caption=generated["caption"], hashtags=generated["hashtags"], cta=generated["cta"], status="Draft")
    db.add(post); db.commit(); db.refresh(post)
    return {"post": PostOut.model_validate(post), "claim_warnings": generated["claim_warnings"], "ai_provider": generated["ai_provider"]}

@app.get("/api/posts", response_model=list[PostOut])
def list_posts(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(Post).filter(Post.user_id == user.id).order_by(Post.created_at.desc()).all()

def owned_post(post_id: int, db: Session, user: User):
    post = db.query(Post).filter(Post.id == post_id, Post.user_id == user.id).first()
    if not post: raise HTTPException(404, "Post not found")
    return post

@app.patch("/api/posts/{post_id}", response_model=PostOut)
def edit_post(post_id: int, data: PostUpdate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    post = owned_post(post_id, db, user)
    if post.status in ("Queued", "Processing", "Published"): raise HTTPException(409, "This post can no longer be edited in its current state")
    post.caption, post.hashtags, post.cta = data.caption, data.hashtags, data.cta
    post.status = "Draft"; post.approved = False
    db.commit(); db.refresh(post); return post

@app.post("/api/posts/{post_id}/approve", response_model=PostOut)
def approve(post_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    post = owned_post(post_id, db, user)
    if post.status in ("Published", "Processing", "Queued"): raise HTTPException(409, "Post cannot be approved in its current state")
    post.approved = True; post.status = "Approved"
    db.add(ApprovalEvent(post_id=post.id, user_id=user.id, action="Approved", note="Explicit user approval")); db.commit(); db.refresh(post); return post

@app.post("/api/posts/{post_id}/reject", response_model=PostOut)
def reject(post_id: int, data: RejectIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    post = owned_post(post_id, db, user)
    if post.status in ("Published", "Processing", "Queued"): raise HTTPException(409, "Post cannot be rejected in its current state")
    post.approved = False; post.status = "Rejected"
    db.add(ApprovalEvent(post_id=post.id, user_id=user.id, action="Rejected", note=data.note)); db.commit(); db.refresh(post); return post

@app.post("/api/posts/{post_id}/publish", response_model=PostOut)
def publish_now(post_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    post = owned_post(post_id, db, user)
    if not post.approved: raise HTTPException(403, "Explicit approval is required before publishing")
    if post.status == "Published": return post
    if post.status in ("Queued", "Processing"): raise HTTPException(409, "Publishing is already in progress")
    key = post.idempotency_key or str(uuid4()); post.idempotency_key = key; post.status = "Queued"; db.commit(); db.refresh(post)
    try: publish_post.delay(post.id, key)
    except Exception as exc:
        post.status = "Failed"; post.last_error = f"Queue unavailable: {str(exc)[:700]}"; db.commit()
        raise HTTPException(503, "Publishing queue unavailable; post saved as Failed")
    return post

@app.post("/api/posts/{post_id}/schedule", response_model=PostOut)
def schedule(post_id: int, data: ScheduleIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    post = owned_post(post_id, db, user)
    if not post.approved: raise HTTPException(403, "Approve the post before scheduling")
    when = data.scheduled_at
    if when.tzinfo is None: when = when.replace(tzinfo=timezone.utc)
    if when <= datetime.now(timezone.utc): raise HTTPException(422, "Scheduled time must be in the future")
    if post.status in ("Published", "Queued", "Processing"): raise HTTPException(409, "Post cannot be scheduled in its current state")
    post.scheduled_at = when; post.status = "Scheduled"; post.idempotency_key = post.idempotency_key or str(uuid4())
    db.commit(); db.refresh(post); return post

@app.get("/api/posts/{post_id}/history")
def history(post_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    post = owned_post(post_id, db, user)
    return [{"action": e.action, "note": e.note, "created_at": e.created_at} for e in post.history]

@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    posts = db.query(Post).filter(Post.user_id == user.id)
    return {"total_posts": posts.count(), "scheduled_posts": posts.filter(Post.status == "Scheduled").count(), "published_posts": posts.filter(Post.status == "Published").count(), "failed_jobs": posts.filter(Post.status == "Failed").count(), "queued_posts": posts.filter(Post.status == "Queued").count(), "processing_posts": posts.filter(Post.status == "Processing").count(), "provider": "Mock Publishing Provider"}
