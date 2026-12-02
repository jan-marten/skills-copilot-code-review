"""Database-backed announcements and authenticated management."""

from datetime import date, datetime, timezone
import logging
from typing import Annotated

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints, model_validator
from pymongo.errors import PyMongoError

from ..database import announcements_collection
from .auth import require_same_origin, require_teacher

router = APIRouter(prefix="/announcements", tags=["announcements"])
logger = logging.getLogger(__name__)
management = [Depends(require_teacher)]
mutations = [Depends(require_teacher), Depends(require_same_origin)]


class AnnouncementInput(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    expiration_date: date
    start_date: date | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date and self.start_date > self.expiration_date:
            raise ValueError("Start date must not follow expiration date")
        return self


class Announcement(AnnouncementInput):
    id: str = Field(description="MongoDB announcement identifier")


def document_fields(announcement: AnnouncementInput) -> dict:
    return {
        "message": announcement.message,
        "expiration_date": announcement.expiration_date.isoformat(),
        "start_date": announcement.start_date.isoformat() if announcement.start_date else None
    }


def announcement_id(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        logger.warning("Invalid announcement identifier")
        raise HTTPException(status_code=404, detail="Announcement not found")
    return ObjectId(value)


def database_error() -> HTTPException:
    logger.exception("Announcement database operation failed")
    return HTTPException(status_code=503, detail="Announcements are temporarily unavailable")


def list_announcements(query: dict) -> list[Announcement]:
    try:
        return [
            Announcement(id=str(item["_id"]), **{key: item[key] for key in (
                "message", "expiration_date", "start_date"
            )})
            for item in announcements_collection.find(query).sort("expiration_date", 1)
        ]
    except PyMongoError:
        raise database_error() from None


@router.get("", response_model=list[Announcement])
def get_active_announcements() -> list[Announcement]:
    today = datetime.now(timezone.utc).date().isoformat()
    return list_announcements({
        "expiration_date": {"$gte": today},
        "$or": [{"start_date": None}, {"start_date": {"$lte": today}}]
    })


@router.get("/manage", response_model=list[Announcement], dependencies=management)
def get_all_announcements() -> list[Announcement]:
    return list_announcements({})


@router.post("", response_model=Announcement, status_code=201, dependencies=mutations)
def create_announcement(announcement: AnnouncementInput) -> Announcement:
    fields = document_fields(announcement)
    try:
        result = announcements_collection.insert_one(fields)
    except PyMongoError:
        raise database_error() from None
    return Announcement(id=str(result.inserted_id), **announcement.model_dump())


@router.put("/{id}", response_model=Announcement, dependencies=mutations)
def update_announcement(id: str, announcement: AnnouncementInput) -> Announcement:
    object_id = announcement_id(id)
    try:
        result = announcements_collection.update_one(
            {"_id": object_id}, {"$set": document_fields(announcement)}
        )
    except PyMongoError:
        raise database_error() from None
    if not result.matched_count:
        logger.warning("Announcement update target not found")
        raise HTTPException(status_code=404, detail="Announcement not found")
    return Announcement(id=id, **announcement.model_dump())


@router.delete("/{id}", status_code=204, dependencies=mutations)
def delete_announcement(id: str) -> Response:
    object_id = announcement_id(id)
    try:
        result = announcements_collection.delete_one({"_id": object_id})
    except PyMongoError:
        raise database_error() from None
    if not result.deleted_count:
        logger.warning("Announcement delete target not found")
        raise HTTPException(status_code=404, detail="Announcement not found")
    return Response(status_code=204)
