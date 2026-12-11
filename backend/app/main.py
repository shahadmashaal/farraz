"""Farraz | فرّاز — FastAPI backend: auth, classification, agent workflow, history, feedback, admin."""
import hashlib, io, os, uuid
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from .db import (make_engine, SessionLocal, User, UploadedImage, WasteCategory,
                 Classification, Region, InformationSource, RecyclingRule,
                 Recommendation, AgentTraceLog, Feedback)
from .auth import hash_password, verify_password, make_token, current_user, require_admin, get_db
from .classifier import predict, MODEL_VERSION, CLASSES
from .agents.workflow import run_workflow, CONFIDENCE_THRESHOLD
from .seed import seed
from .community import router as community_router

BASE = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE, "..", "uploads")
STATIC_DIR = os.path.join(BASE, "static")
os.makedirs(UPLOAD_DIR, exist_ok=True)

engine = make_engine(os.environ.get("ECOSORT_DB", "sqlite:///" + os.path.join(BASE, "..", "ecosort.db")))
SessionLocal.configure(bind=engine)

app = FastAPI(title="Farraz — Agentic Waste Classification & Recycling Recommendation API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_CT = {"image/jpeg", "image/png", "image/webp"}

with SessionLocal() as _db:
    seed(_db)

# ------------------------------------------------------------------ schemas
class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    display_name: str = ""

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class FeedbackIn(BaseModel):
    recommendation_id: int
    rating: int
    comment: str = ""

class RuleIn(BaseModel):
    category_id: int
    region_id: int | None = None
    source_id: int
    scope_level: str = "general"
    acceptance_status: str
    disposal_action_en: str
    disposal_action_ar: str
    preparation_en: str = ""
    preparation_ar: str = ""
    last_verified_date: str

class CategoryIn(BaseModel):
    category_key: str
    name_en: str
    name_ar: str
    is_supported: bool = True

class RegionIn(BaseModel):
    region_name: str
    region_name_ar: str = ""
    country: str = "Saudi Arabia"

class SourceIn(BaseModel):
    publisher: str
    title: str
    url: str
    last_verified_date: str

# ------------------------------------------------------------------ helpers
def rec_json(db: Session, rec: Recommendation):
    cls = rec.classification
    cat = db.get(WasteCategory, cls.predicted_category_id) if cls.predicted_category_id else None
    rule = db.get(RecyclingRule, rec.rule_id) if rec.rule_id else None
    src = db.get(InformationSource, rule.source_id) if rule else None
    return {
        "recommendation_id": rec.recommendation_id,
        "outcome_type": rec.outcome_type,
        "verification_status": rec.verification_status,
        "reason_code": rec.reason_code,
        "label": cls.predicted_label,
        "confidence": cls.confidence_score,
        "top_k": cls.top_k_json,
        "category_en": cat.name_en if cat else None,
        "category_ar": cat.name_ar if cat else None,
        "recommendation_en": rec.recommendation_text_en,
        "recommendation_ar": rec.recommendation_text_ar,
        "explanation_en": rec.explanation_en,
        "explanation_ar": rec.explanation_ar,
        "source": ({"publisher": src.publisher, "title": src.title, "url": src.url,
                    "last_verified_date": src.last_verified_date.isoformat()} if src else None),
        "scope": rule.scope_level if rule else None,
        "acceptance_status": rule.acceptance_status if rule else None,
        "image_id": cls.image_id,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
    }

# ------------------------------------------------------------------ auth
@app.post("/api/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=body.email.lower()).first():
        raise HTTPException(409, "Email already registered")
    if len(body.password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")
    user = User(email=body.email.lower(), password_hash=hash_password(body.password),
                display_name=body.display_name or body.email.split("@")[0], role="user")
    db.add(user); db.commit(); db.refresh(user)
    return {"token": make_token(user.user_id, user.role), "role": user.role, "name": user.display_name}

@app.post("/api/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=body.email.lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    return {"token": make_token(user.user_id, user.role), "role": user.role, "name": user.display_name}

@app.get("/api/me")
def me(user: User = Depends(current_user)):
    return {"user_id": user.user_id, "email": user.email, "name": user.display_name, "role": user.role}

# ------------------------------------------------------------------ config
@app.get("/api/config")
def config(db: Session = Depends(get_db)):
    cats = db.query(WasteCategory).filter_by(active=True).all()
    regs = db.query(Region).filter_by(active=True).all()
    return {
        "app": "Farraz | فرّاز",
        "model_version": MODEL_VERSION,
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "categories": [{"id": c.category_id, "key": c.category_key, "en": c.name_en, "ar": c.name_ar,
                        "supported": c.is_supported} for c in cats],
        "regions": [{"id": r.region_id, "en": r.region_name, "ar": r.region_name_ar, "country": r.country}
                    for r in regs],
    }

# ------------------------------------------------------------------ classify
@app.post("/api/classify")
def classify(file: UploadFile = File(...), region_id: int | None = Form(default=None),
             user: User = Depends(current_user), db: Session = Depends(get_db)):
    if file.content_type not in ALLOWED_CT:
        raise HTTPException(400, "Unsupported file type. Use JPEG, PNG or WebP.")
    data = file.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(400, "Image too large (max 10 MB)")
    if len(data) < 512:
        raise HTTPException(400, "File too small to be a valid image")
    try:
        pred = predict(data)
    except ValueError:
        raise HTTPException(400, "The file could not be read as an image")

    fname = f"{uuid.uuid4().hex}.jpg"
    with open(os.path.join(UPLOAD_DIR, fname), "wb") as f:
        f.write(data)
    img = UploadedImage(user_id=user.user_id, file_path=fname,
                        file_hash=hashlib.sha256(data).hexdigest(),
                        original_name=file.filename or "")
    db.add(img); db.flush()

    cat = db.query(WasteCategory).filter_by(category_key=pred["label"]).first()
    import json as _json
    cls = Classification(image_id=img.image_id,
                         predicted_category_id=cat.category_id if cat else None,
                         predicted_label=pred["label"], confidence_score=pred["confidence"],
                         top_k_json=_json.dumps(pred["top_k"]), model_version=MODEL_VERSION)
    db.add(cls); db.flush()

    rec = Recommendation(classification_id=cls.classification_id, outcome_type="pending",
                         verification_status="pending")
    db.add(rec); db.flush()
    rec = run_workflow(db, rec, pred["label"], pred["confidence"], region_id)
    return rec_json(db, rec)

# ------------------------------------------------------------------ history + feedback
@app.get("/api/history")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = (db.query(Recommendation).join(Classification).join(UploadedImage)
            .filter(UploadedImage.user_id == user.user_id)
            .order_by(Recommendation.created_at.desc()).limit(100).all())
    return [rec_json(db, r) for r in rows]

@app.get("/api/images/{image_id}")
def get_image(image_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    img = db.get(UploadedImage, image_id)
    if not img or (img.user_id != user.user_id and user.role != "admin"):
        raise HTTPException(404, "Not found")
    return FileResponse(os.path.join(UPLOAD_DIR, img.file_path))

@app.get("/api/trace/{recommendation_id}")
def trace(recommendation_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rec = db.get(Recommendation, recommendation_id)
    if not rec:
        raise HTTPException(404, "Not found")
    if rec.classification.image.user_id != user.user_id and user.role != "admin":
        raise HTTPException(403, "Forbidden")
    rows = (db.query(AgentTraceLog).filter_by(recommendation_id=recommendation_id)
            .order_by(AgentTraceLog.step_order).all())
    return [{"agent": t.agent_name, "step": t.step_order, "decision": t.decision, "detail": t.detail} for t in rows]

@app.post("/api/feedback")
def feedback(body: FeedbackIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not 1 <= body.rating <= 5:
        raise HTTPException(400, "Rating must be 1..5")
    rec = db.get(Recommendation, body.recommendation_id)
    if not rec or rec.classification.image.user_id != user.user_id:
        raise HTTPException(404, "Recommendation not found")
    fb = db.query(Feedback).filter_by(recommendation_id=body.recommendation_id, user_id=user.user_id).first()
    if fb:
        fb.rating, fb.comment = body.rating, body.comment
    else:
        db.add(Feedback(recommendation_id=body.recommendation_id, user_id=user.user_id,
                        rating=body.rating, comment=body.comment))
    db.commit()
    return {"ok": True}

# ------------------------------------------------------------------ admin
@app.get("/api/admin/overview")
def admin_overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return {
        "users": db.query(User).count(),
        "images": db.query(UploadedImage).count(),
        "classifications": db.query(Classification).count(),
        "recommendations": db.query(Recommendation).count(),
        "verified": db.query(Recommendation).filter_by(outcome_type="verified").count(),
        "fallback_a": db.query(Recommendation).filter_by(outcome_type="fallback_a").count(),
        "fallback_b": db.query(Recommendation).filter_by(outcome_type="fallback_b").count(),
        "fallback_c": db.query(Recommendation).filter_by(outcome_type="fallback_c").count(),
        "flagged": db.query(Recommendation).filter_by(flagged_for_admin=True).count(),
    }

@app.get("/api/admin/flags")
def admin_flags(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.query(Recommendation).filter_by(flagged_for_admin=True).all()
    return [rec_json(db, r) for r in rows]

@app.get("/api/admin/rules")
def admin_rules(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rules = db.query(RecyclingRule).all()
    out = []
    for r in rules:
        cat = db.get(WasteCategory, r.category_id)
        src = db.get(InformationSource, r.source_id)
        reg = db.get(Region, r.region_id) if r.region_id else None
        out.append({"rule_id": r.rule_id, "category": cat.name_en, "category_ar": cat.name_ar,
                    "region": reg.region_name if reg else None, "scope_level": r.scope_level,
                    "acceptance_status": r.acceptance_status,
                    "disposal_action_en": r.disposal_action_en, "disposal_action_ar": r.disposal_action_ar,
                    "preparation_en": r.preparation_en, "preparation_ar": r.preparation_ar,
                    "source": src.publisher, "last_verified_date": r.last_verified_date.isoformat(),
                    "active": r.active})
    return out

@app.post("/api/admin/rules")
def admin_add_rule(body: RuleIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    import datetime
    r = RecyclingRule(**{**body.model_dump(),
                         "last_verified_date": datetime.date.fromisoformat(body.last_verified_date)})
    db.add(r); db.commit(); db.refresh(r)
    return {"rule_id": r.rule_id}

@app.put("/api/admin/rules/{rule_id}/toggle")
def admin_toggle_rule(rule_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    r = db.get(RecyclingRule, rule_id)
    if not r:
        raise HTTPException(404, "Not found")
    r.active = not r.active
    db.commit()
    return {"rule_id": rule_id, "active": r.active}

@app.get("/api/admin/categories")
def admin_categories(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [{"category_id": c.category_id, "category_key": c.category_key, "name_en": c.name_en,
             "name_ar": c.name_ar, "is_supported": c.is_supported, "active": c.active}
            for c in db.query(WasteCategory).all()]

@app.post("/api/admin/categories")
def admin_add_category(body: CategoryIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    c = WasteCategory(**body.model_dump())
    db.add(c); db.commit(); db.refresh(c)
    return {"category_id": c.category_id}

@app.put("/api/admin/categories/{category_id}/toggle")
def admin_toggle_category(category_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    c = db.get(WasteCategory, category_id)
    if not c:
        raise HTTPException(404, "Not found")
    c.active = not c.active
    db.commit()
    return {"category_id": category_id, "active": c.active}

@app.get("/api/admin/regions")
def admin_regions(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [{"region_id": r.region_id, "region_name": r.region_name, "region_name_ar": r.region_name_ar,
             "country": r.country, "active": r.active} for r in db.query(Region).all()]

@app.post("/api/admin/regions")
def admin_add_region(body: RegionIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    r = Region(**body.model_dump())
    db.add(r); db.commit(); db.refresh(r)
    return {"region_id": r.region_id}

@app.get("/api/admin/sources")
def admin_sources(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [{"source_id": s.source_id, "publisher": s.publisher, "title": s.title, "url": s.url,
             "last_verified_date": s.last_verified_date.isoformat(), "active": s.active}
            for s in db.query(InformationSource).all()]

@app.post("/api/admin/sources")
def admin_add_source(body: SourceIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    import datetime
    s = InformationSource(**{**body.model_dump(),
                             "last_verified_date": datetime.date.fromisoformat(body.last_verified_date)})
    db.add(s); db.commit(); db.refresh(s)
    return {"source_id": s.source_id}

app.include_router(community_router)

# ------------------------------------------------------------------ static frontend
if os.path.isdir(STATIC_DIR):
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
