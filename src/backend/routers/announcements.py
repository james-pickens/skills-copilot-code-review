"""
Announcement endpoints for the High School Management System API

Announcements are shown in the banner at the top of the page while they are
active. Creating, updating, and deleting announcements requires teacher
authentication.
"""

import logging
from contextlib import contextmanager
from datetime import date
from typing import Any, Dict, Iterator, List, Optional

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from ..database import announcements_collection, teachers_collection

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/announcements",
    tags=["announcements"]
)


class AnnouncementInput(BaseModel):
    """Payload for creating or updating an announcement"""
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(..., min_length=1, max_length=280)
    start_date: Optional[date] = None
    expiration_date: date

    @model_validator(mode="after")
    def check_date_order(self):
        if self.start_date and self.start_date > self.expiration_date:
            raise ValueError("start_date must be on or before expiration_date")
        return self


@contextmanager
def _database_errors(action: str) -> Iterator[None]:
    """Log database failures on the server and return a generic error to the client"""
    try:
        yield
    except PyMongoError:
        logger.exception("Database error while trying to %s", action)
        raise HTTPException(
            status_code=500, detail="A database error occurred. Please try again later.")


def _require_teacher(teacher_username: Optional[str]) -> None:
    """Raise 401 unless the username belongs to a signed-in teacher account"""
    if not teacher_username:
        raise HTTPException(
            status_code=401, detail="Authentication required for this action")

    with _database_errors("verify teacher credentials"):
        teacher = teachers_collection.find_one({"_id": teacher_username})

    if not teacher:
        raise HTTPException(
            status_code=401, detail="Invalid teacher credentials")


def _parse_id(announcement_id: str) -> ObjectId:
    """Convert a path parameter to an ObjectId, or raise 404 when it is malformed"""
    if not ObjectId.is_valid(announcement_id):
        raise HTTPException(status_code=404, detail="Announcement not found")
    return ObjectId(announcement_id)


def _validate_expiration(expiration_date: date) -> None:
    """Reject expiration dates that are already in the past"""
    if expiration_date < date.today():
        raise HTTPException(
            status_code=400, detail="Expiration date cannot be in the past")


def _serialize(doc: Dict[str, Any], today: str) -> Dict[str, Any]:
    """Convert a stored announcement to its API representation with computed status"""
    start_date = doc.get("start_date")
    expiration_date = doc["expiration_date"]

    # Dates are stored as ISO strings (YYYY-MM-DD), so string comparison matches date order
    if expiration_date < today:
        status = "expired"
    elif start_date and start_date > today:
        status = "scheduled"
    else:
        status = "active"

    return {
        "id": str(doc["_id"]),
        "message": doc["message"],
        "start_date": start_date,
        "expiration_date": expiration_date,
        "status": status
    }


def _to_document(payload: AnnouncementInput) -> Dict[str, Any]:
    """Build the stored document from a validated payload"""
    return {
        "message": payload.message,
        "start_date": payload.start_date.isoformat() if payload.start_date else None,
        "expiration_date": payload.expiration_date.isoformat()
    }


@router.get("", response_model=List[Dict[str, Any]])
def get_active_announcements() -> List[Dict[str, Any]]:
    """Get announcements that are currently active (public, used by the page banner)"""
    today = date.today().isoformat()
    query = {
        "expiration_date": {"$gte": today},
        "$or": [{"start_date": None}, {"start_date": {"$lte": today}}]
    }

    with _database_errors("load active announcements"):
        docs = announcements_collection.find(query).sort("expiration_date", 1)
        return [_serialize(doc, today) for doc in docs]


@router.get("/manage", response_model=List[Dict[str, Any]])
def get_all_announcements(teacher_username: Optional[str] = Query(None)) -> List[Dict[str, Any]]:
    """Get every announcement including scheduled and expired ones - requires teacher authentication"""
    _require_teacher(teacher_username)

    today = date.today().isoformat()
    with _database_errors("load all announcements"):
        docs = announcements_collection.find().sort("expiration_date", 1)
        return [_serialize(doc, today) for doc in docs]


@router.post("", status_code=201, response_model=Dict[str, Any])
def create_announcement(
    payload: AnnouncementInput,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """Create an announcement - requires teacher authentication"""
    _require_teacher(teacher_username)
    _validate_expiration(payload.expiration_date)

    document = _to_document(payload)
    with _database_errors("create an announcement"):
        result = announcements_collection.insert_one(document)
        document["_id"] = result.inserted_id

    return _serialize(document, date.today().isoformat())


@router.put("/{announcement_id}", response_model=Dict[str, Any])
def update_announcement(
    announcement_id: str,
    payload: AnnouncementInput,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """Update an announcement - requires teacher authentication"""
    _require_teacher(teacher_username)
    object_id = _parse_id(announcement_id)

    with _database_errors("load an announcement"):
        existing = announcements_collection.find_one({"_id": object_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Announcement not found")

    # Allow editing an announcement that has already expired, as long as its
    # expiration date is not moved into the past
    if payload.expiration_date.isoformat() != existing["expiration_date"]:
        _validate_expiration(payload.expiration_date)

    document = _to_document(payload)
    with _database_errors("update an announcement"):
        updated = announcements_collection.find_one_and_update(
            {"_id": object_id},
            {"$set": document},
            return_document=ReturnDocument.AFTER
        )
    if not updated:
        raise HTTPException(status_code=404, detail="Announcement not found")

    return _serialize(updated, date.today().isoformat())


@router.delete("/{announcement_id}")
def delete_announcement(
    announcement_id: str,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, str]:
    """Delete an announcement - requires teacher authentication"""
    _require_teacher(teacher_username)
    object_id = _parse_id(announcement_id)

    with _database_errors("delete an announcement"):
        result = announcements_collection.delete_one({"_id": object_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    return {"message": "Announcement deleted"}
