"""Database layer: SQLAlchemy models for the 10-entity schema (report Section 3.4.4)."""
import datetime
from sqlalchemy import (Column, Integer, String, Float, Boolean, DateTime, Date,
                        ForeignKey, Text, create_engine, UniqueConstraint)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()

def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)

class User(Base):
    __tablename__ = "users"
    user_id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(120), nullable=False, default="")
    role = Column(String(20), nullable=False, default="user")  # user | admin
    created_at = Column(DateTime, default=utcnow)
    images = relationship("UploadedImage", back_populates="user")

class UploadedImage(Base):
    __tablename__ = "uploaded_images"
    image_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id"), nullable=False, index=True)
    file_path = Column(String(500), nullable=False)
    file_hash = Column(String(64), nullable=False)
    original_name = Column(String(255), default="")
    uploaded_at = Column(DateTime, default=utcnow)
    user = relationship("User", back_populates="images")
    classification = relationship("Classification", back_populates="image", uselist=False)

class WasteCategory(Base):
    __tablename__ = "waste_categories"
    category_id = Column(Integer, primary_key=True)
    category_key = Column(String(60), unique=True, nullable=False)   # model label, e.g. 'plastic'
    name_en = Column(String(120), nullable=False)
    name_ar = Column(String(120), nullable=False)
    is_supported = Column(Boolean, nullable=False, default=True)     # recognisable by the classifier
    active = Column(Boolean, nullable=False, default=True)

class Classification(Base):
    __tablename__ = "classifications"
    classification_id = Column(Integer, primary_key=True)
    image_id = Column(Integer, ForeignKey("uploaded_images.image_id"), nullable=False, index=True)
    predicted_category_id = Column(Integer, ForeignKey("waste_categories.category_id"), nullable=True)
    predicted_label = Column(String(60), nullable=False)
    confidence_score = Column(Float, nullable=False)
    top_k_json = Column(Text, default="[]")
    model_version = Column(String(80), nullable=False)
    created_at = Column(DateTime, default=utcnow)
    image = relationship("UploadedImage", back_populates="classification")
    recommendation = relationship("Recommendation", back_populates="classification", uselist=False)

class Region(Base):
    __tablename__ = "regions"
    region_id = Column(Integer, primary_key=True)
    region_name = Column(String(120), nullable=False)
    region_name_ar = Column(String(120), default="")
    country = Column(String(120), nullable=False)
    active = Column(Boolean, nullable=False, default=True)

class InformationSource(Base):
    __tablename__ = "information_sources"
    source_id = Column(Integer, primary_key=True)
    publisher = Column(String(255), nullable=False)
    title = Column(String(500), nullable=False)
    url = Column(String(1000), nullable=False)
    last_verified_date = Column(Date, nullable=False)
    active = Column(Boolean, nullable=False, default=True)

class RecyclingRule(Base):
    __tablename__ = "recycling_rules"
    rule_id = Column(Integer, primary_key=True)
    category_id = Column(Integer, ForeignKey("waste_categories.category_id"), nullable=False, index=True)
    region_id = Column(Integer, ForeignKey("regions.region_id"), nullable=True, index=True)  # NULL = general
    source_id = Column(Integer, ForeignKey("information_sources.source_id"), nullable=False)
    scope_level = Column(String(20), nullable=False, default="general")  # general | local
    acceptance_status = Column(String(30), nullable=False)  # recyclable | recyclable_with_prep | check_locally | not_recyclable | compost
    disposal_action_en = Column(Text, nullable=False)
    disposal_action_ar = Column(Text, nullable=False)
    preparation_en = Column(Text, default="")
    preparation_ar = Column(Text, default="")
    last_verified_date = Column(Date, nullable=False)
    active = Column(Boolean, nullable=False, default=True)

class Recommendation(Base):
    __tablename__ = "recommendations"
    recommendation_id = Column(Integer, primary_key=True)
    classification_id = Column(Integer, ForeignKey("classifications.classification_id"), nullable=False, index=True)
    rule_id = Column(Integer, ForeignKey("recycling_rules.rule_id"), nullable=True)
    outcome_type = Column(String(20), nullable=False)  # verified | fallback_a | fallback_b | fallback_c
    recommendation_text_en = Column(Text, default="")
    recommendation_text_ar = Column(Text, default="")
    explanation_en = Column(Text, default="")
    explanation_ar = Column(Text, default="")
    verification_status = Column(String(20), nullable=False, default="pending")  # approved | rejected | not_applicable
    reason_code = Column(String(60), default="")
    flagged_for_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)
    classification = relationship("Classification", back_populates="recommendation")

class AgentTraceLog(Base):
    __tablename__ = "agent_trace_log"
    trace_id = Column(Integer, primary_key=True)
    recommendation_id = Column(Integer, ForeignKey("recommendations.recommendation_id"), nullable=False, index=True)
    agent_name = Column(String(60), nullable=False)
    step_order = Column(Integer, nullable=False)
    decision = Column(String(40), nullable=False)
    detail = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)

class Feedback(Base):
    __tablename__ = "feedback"
    feedback_id = Column(Integer, primary_key=True)
    recommendation_id = Column(Integer, ForeignKey("recommendations.recommendation_id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    rating = Column(Integer, nullable=False)  # 1..5
    comment = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("recommendation_id", "user_id", name="uq_feedback_rec_user"),)

def make_engine(url="sqlite:///./ecosort.db"):
    engine = create_engine(url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return engine

SessionLocal = sessionmaker(autocommit=False, autoflush=False)
