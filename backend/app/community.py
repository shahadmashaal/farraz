"""Community service requests, municipal directory, and reusable-item listings."""
import math
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Session

from .auth import current_user, get_db, require_admin
from .db import Base, User, utcnow

router = APIRouter(prefix="/api/community")

RequestKind = Literal["food", "spill", "collection"]
Service = Literal["food", "spill", "collection"]
State = Literal["recorded", "reviewed", "closed"]
NonEmpty = ConfigDict(str_strip_whitespace=True)


class MunicipalUnit(Base):
    __tablename__ = "municipal_units"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    kind = Column(String(12), nullable=False)
    service = Column(String(12), nullable=False)
    phone = Column(String(24), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class CommunityRequest(Base):
    __tablename__ = "community_requests"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id"), nullable=False, index=True)
    unit_id = Column(Integer, ForeignKey("municipal_units.id"), nullable=True)
    kind = Column(String(12), nullable=False)
    description = Column(Text, nullable=False)
    food_route = Column(String(25), nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    status = Column(String(12), default="recorded", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class UsedListing(Base):
    __tablename__ = "used_listings"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id"), nullable=False, index=True)
    title = Column(String(90), nullable=False)
    description = Column(Text, nullable=False)
    city = Column(String(70), nullable=False)
    category = Column(String(16), nullable=False)
    offer = Column(String(12), nullable=False)
    contact = Column(String(255), nullable=False)
    status = Column(String(12), default="open", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class Point(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class UnitIn(Point):
    model_config = NonEmpty
    name: str = Field(min_length=2, max_length=120)
    kind: Literal["station", "vehicle"]
    service: Service
    phone: str = Field(pattern=r"^\+?[0-9]{3,16}$")


class FoodCheck(BaseModel):
    storage_known: bool
    concern: bool
    recipient: Literal["human", "animal", "unknown"]


class RequestIn(Point):
    model_config = NonEmpty
    kind: RequestKind
    description: str = Field(min_length=5, max_length=700)
    food: FoodCheck | None = None


class StatusIn(BaseModel):
    status: State


class ListingIn(BaseModel):
    model_config = NonEmpty
    title: str = Field(min_length=3, max_length=90)
    description: str = Field(min_length=5, max_length=700)
    city: str = Field(min_length=2, max_length=70)
    category: Literal["furniture", "appliances", "household"]
    offer: Literal["donation", "sale"]
    contact: EmailStr = Field(max_length=255)


def timestamp(value: datetime):
    return value.replace(tzinfo=timezone.utc).isoformat()


def distance_km(latitude, longitude, unit):
    """Straight-line distance between two coordinates using the haversine formula."""
    start = math.radians(latitude)
    end = math.radians(unit.latitude)
    delta = math.radians(unit.longitude - longitude)
    arc = math.sin((end - start) / 2) ** 2 + math.cos(start) * math.cos(end) * math.sin(delta / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1, arc)))


def unit_data(unit):
    return {
        "id": unit.id, "name": unit.name, "kind": unit.kind, "service": unit.service,
        "phone": unit.phone, "latitude": unit.latitude, "longitude": unit.longitude,
        "updated_at": timestamp(unit.updated_at),
    }


def request_data(row, unit=None):
    return {
        "id": row.id, "kind": row.kind, "description": row.description, "food_route": row.food_route,
        "latitude": row.latitude, "longitude": row.longitude, "status": row.status,
        "unit": unit_data(unit) if unit else None, "created_at": timestamp(row.created_at),
    }


def listing_data(row, user):
    return {
        "id": row.id, "title": row.title, "description": row.description, "city": row.city,
        "category": row.category, "offer": row.offer, "contact": row.contact if row.status == "open" else None,
        "status": row.status, "mine": row.user_id == user.user_id,
        "created_at": timestamp(row.created_at),
    }


@router.get("/units")
def units(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return [unit_data(unit) for unit in db.query(MunicipalUnit).order_by(MunicipalUnit.id)]


@router.post("/units", status_code=201)
def add_unit(body: UnitIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    unit = MunicipalUnit(**body.model_dump())
    db.add(unit)
    db.commit()
    db.refresh(unit)
    return unit_data(unit)


@router.put("/units/{unit_id}")
def update_unit(unit_id: int, body: UnitIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    unit = db.get(MunicipalUnit, unit_id)
    if not unit:
        raise HTTPException(404, "Municipal unit not found")
    for key, value in body.model_dump().items():
        setattr(unit, key, value)
    unit.updated_at = utcnow()
    db.commit()
    return unit_data(unit)


@router.get("/requests")
def requests(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = db.query(CommunityRequest, MunicipalUnit).outerjoin(
        MunicipalUnit, CommunityRequest.unit_id == MunicipalUnit.id
    )
    if user.role != "admin":
        query = query.filter(CommunityRequest.user_id == user.user_id)
    return [request_data(row, unit) for row, unit in query.order_by(CommunityRequest.id.desc()).limit(100)]


@router.post("/requests", status_code=201)
def add_request(body: RequestIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if (body.kind == "food") != (body.food is not None):
        raise HTTPException(422, "Food screening is required only for surplus food requests")
    food_route = None
    if body.food:
        if body.food.concern or not body.food.storage_known or body.food.recipient == "unknown":
            food_route = "hold"
        else:
            food_route = f"{body.food.recipient}_review"
    candidates = db.query(MunicipalUnit).filter_by(service=body.kind)
    if body.kind == "spill":
        candidates = candidates.filter_by(kind="station")
    elif body.kind == "collection":
        candidates = candidates.filter_by(kind="vehicle")
    unit = None
    if food_route != "hold":
        unit = min(candidates, key=lambda item: (distance_km(body.latitude, body.longitude, item), item.id), default=None)
    row = CommunityRequest(
        user_id=user.user_id, unit_id=unit.id if unit else None, kind=body.kind,
        description=body.description, food_route=food_route, latitude=body.latitude, longitude=body.longitude,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return request_data(row, unit)


@router.patch("/requests/{request_id}")
def update_request(request_id: int, body: StatusIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(CommunityRequest, request_id)
    if not row:
        raise HTTPException(404, "Request not found")
    row.status = body.status
    db.commit()
    return request_data(row, db.get(MunicipalUnit, row.unit_id) if row.unit_id else None)


@router.get("/listings")
def listings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = db.query(UsedListing).filter((UsedListing.status == "open") | (UsedListing.user_id == user.user_id))
    return [listing_data(row, user) for row in query.order_by(UsedListing.id.desc()).limit(100)]


@router.post("/listings", status_code=201)
def add_listing(body: ListingIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = UsedListing(user_id=user.user_id, **body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return listing_data(row, user)


@router.patch("/listings/{listing_id}/close")
def close_listing(listing_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.get(UsedListing, listing_id)
    if not row or row.user_id != user.user_id:
        raise HTTPException(404, "Listing not found")
    row.status = "closed"
    db.commit()
    return listing_data(row, user)
