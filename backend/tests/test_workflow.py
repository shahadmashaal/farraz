"""End-to-end tests against the real model, real DB and real workflow.

Covers the four defined outcomes (report Table 3-4): verified, fallback A
(low confidence / unsupported class), fallback B (no current rule), fallback C
(verification failure), plus upload validation, auth, history and feedback.
"""
import os, sys, glob, datetime
os.environ["ECOSORT_DB"] = "sqlite:////tmp/ecosort_test.db"
os.environ["ECOSORT_MODEL"] = "/tmp/build/ecosort/model/best_resnet18_trashnet.pth"
if os.path.exists("/tmp/ecosort_test.db"):
    os.remove("/tmp/ecosort_test.db")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient
from app.main import app
from app.db import SessionLocal, RecyclingRule, WasteCategory, InformationSource, Recommendation

c = TestClient(app)
DS = "/tmp/build/dataset/dataset-resized"

def img_path(cls, n=0):
    return sorted(glob.glob(f"{DS}/{cls}/*.jpg"))[n]

def classify(path, token, region=None):
    with open(path, "rb") as f:
        data = {"file": (os.path.basename(path), f, "image/jpeg")}
        form = {"region_id": str(region)} if region else {}
        return c.post("/api/classify", files=data, data=form, headers={"Authorization": f"Bearer {token}"})

def fresh_user(email):
    r = c.post("/api/auth/register", json={"email": email, "password": "pass123", "display_name": "T"})
    assert r.status_code == 200, r.text
    return r.json()["token"]

def test_register_login():
    tok = fresh_user("u1@example.com")
    r = c.post("/api/auth/login", json={"email": "u1@example.com", "password": "pass123"})
    assert r.status_code == 200 and r.json()["token"]
    r = c.post("/api/auth/login", json={"email": "u1@example.com", "password": "wrong"})
    assert r.status_code == 401

def test_verified_recommendation():
    tok = fresh_user("u2@example.com")
    r = classify(img_path("plastic", 5), tok)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["outcome_type"] == "verified"
    assert j["label"] == "plastic" and j["confidence"] >= 0.9
    assert j["source"]["url"].startswith("http")
    assert j["recommendation_en"] and j["recommendation_ar"]
    tr = c.get(f"/api/trace/{j['recommendation_id']}", headers={"Authorization": f"Bearer {tok}"}).json()
    agents = [t["agent"] for t in tr]
    assert agents == ["ConfidenceScopeGate", "KnowledgeRetrieval", "RecommendationAgent",
                      "VerificationAgent", "ExplanationGenerator"]
    assert tr[3]["decision"] == "approved"

def test_local_rule_preferred_when_region_given():
    tok = fresh_user("u3@example.com")
    db = SessionLocal()
    rid = db.query(RecyclingRule).filter_by(scope_level="local").first().region_id
    db.close()
    r = classify(img_path("plastic", 8), tok, region=rid)
    j = r.json()
    assert j["outcome_type"] == "verified" and j["scope"] == "local"
    assert "MWAN" in j["source"]["publisher"]

def test_fallback_a_low_confidence():
    tok = fresh_user("u4@example.com")
    # a blurred/solid image scores below tau
    from PIL import Image
    Image.new("RGB", (224, 224), (120, 130, 125)).save("/tmp/blur.jpg")
    r = classify("/tmp/blur.jpg", tok)
    j = r.json()
    assert j["outcome_type"] == "fallback_a"
    assert j["verification_status"] == "not_applicable"

def test_fallback_b_no_current_rule():
    tok = fresh_user("u5@example.com")
    db = SessionLocal()
    # make every metal rule stale
    metal = db.query(WasteCategory).filter_by(category_key="metal").first()
    metal_id = metal.category_id
    old = datetime.date(2020, 1, 1)
    for rule in db.query(RecyclingRule).filter_by(category_id=metal_id).all():
        rule.last_verified_date = old
    db.commit(); db.close()
    r = classify(img_path("metal", 3), tok)
    j = r.json()
    assert j["outcome_type"] == "fallback_b", j
    assert j["reason_code"] == "stale_rules"
    # restore
    db = SessionLocal()
    for rule in db.query(RecyclingRule).filter_by(category_id=metal_id).all():
        rule.last_verified_date = datetime.date(2026, 12, 2)
    db.commit(); db.close()

def test_fallback_c_verification_failure():
    tok = fresh_user("u6@example.com")
    db = SessionLocal()
    src = db.query(InformationSource).first()
    orig_url = src.url
    src_id = src.source_id
    src.url = ""  # break traceability
    db.commit(); db.close()
    r = classify(img_path("paper", 4), tok)
    j = r.json()
    assert j["outcome_type"] == "fallback_c", j
    assert j["verification_status"] == "rejected"
    # flagged for admin
    db = SessionLocal()
    rec = db.get(Recommendation, j["recommendation_id"])
    assert rec.flagged_for_admin
    src = db.get(InformationSource, src_id)
    src.url = orig_url
    db.commit(); db.close()

def test_upload_validation_and_auth():
    r = c.post("/api/classify", files={"file": ("x.txt", b"not an image at all" * 100, "text/plain")})
    assert r.status_code == 401  # no token first
    tok = fresh_user("u7@example.com")
    r = c.post("/api/classify", files={"file": ("x.txt", b"not an image at all" * 100, "text/plain")},
               headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 400

def test_history_and_feedback():
    tok = fresh_user("u8@example.com")
    j = classify(img_path("glass", 2), tok).json()
    h = c.get("/api/history", headers={"Authorization": f"Bearer {tok}"}).json()
    assert len(h) == 1 and h[0]["recommendation_id"] == j["recommendation_id"]
    r = c.post("/api/feedback", json={"recommendation_id": j["recommendation_id"], "rating": 5, "comment": "great"},
               headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    r = c.post("/api/feedback", json={"recommendation_id": j["recommendation_id"], "rating": 9},
               headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 400

def test_admin_access_control():
    tok = fresh_user("u9@example.com")
    r = c.get("/api/admin/overview", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 403
    r = c.post("/api/auth/login", json={"email": "admin@farraz.sa", "password": "Admin#123"})
    admin_tok = r.json()["token"]
    r = c.get("/api/admin/overview", headers={"Authorization": f"Bearer {admin_tok}"})
    assert r.status_code == 200 and r.json()["users"] >= 9
