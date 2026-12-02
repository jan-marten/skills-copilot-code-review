"""
Authentication endpoints for the High School Management System API
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from typing import Dict, Any
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import logging
import secrets

from ..database import sessions_collection, teachers_collection, verify_password

router = APIRouter(
    prefix="/auth",
    tags=["auth"]
)
logger = logging.getLogger(__name__)
SESSION_COOKIE = "school_session"


def require_teacher(request: Request) -> Dict[str, Any]:
    """Authenticate using a revocable server-side session, never a username."""
    token = request.cookies.get(SESSION_COOKIE)
    session = None
    if token:
        session = sessions_collection.find_one({
            "_id": sha256(token.encode()).hexdigest(),
            "expires_at": {"$gt": datetime.now(timezone.utc)}
        })
    teacher = teachers_collection.find_one({"_id": session["username"]}) if session else None
    if not teacher:
        logger.warning("Rejected unauthenticated session")
        raise HTTPException(status_code=401, detail="Authentication required")
    return teacher


def require_same_origin(request: Request) -> None:
    """Require a non-simple header so cross-origin forms cannot mutate data."""
    if request.headers.get("X-Requested-With") != "Mergington":
        logger.warning("Rejected request without same-origin protection")
        raise HTTPException(status_code=403, detail="Request not allowed")


@router.post("/login")
def login(username: str, password: str, request: Request, response: Response) -> Dict[str, Any]:
    """Login a teacher account"""
    # Find the teacher in the database
    teacher = teachers_collection.find_one({"_id": username})

    # Verify password using Argon2 verifier from database.py
    if not teacher or not verify_password(teacher.get("password", ""), password):
        raise HTTPException(
            status_code=401, detail="Invalid username or password")

    previous_token = request.cookies.get(SESSION_COOKIE)
    if previous_token:
        sessions_collection.delete_one({"_id": sha256(previous_token.encode()).hexdigest()})
    token = secrets.token_urlsafe(32)
    sessions_collection.insert_one({
        "_id": sha256(token.encode()).hexdigest(),
        "username": teacher["username"],
        "expires_at": datetime.now(timezone.utc) + timedelta(hours=8)
    })
    response.set_cookie(
        SESSION_COOKIE, token, max_age=8 * 60 * 60,
        httponly=True, secure=request.url.scheme == "https", samesite="strict"
    )

    # Return teacher information (excluding password)
    return {
        "username": teacher["username"],
        "display_name": teacher["display_name"],
        "role": teacher["role"]
    }


@router.get("/check-session")
def check_session(teacher: Dict[str, Any] = Depends(require_teacher)) -> Dict[str, Any]:
    """Check the authenticated session cookie."""

    return {
        "username": teacher["username"],
        "display_name": teacher["display_name"],
        "role": teacher["role"]
    }


@router.post("/logout", dependencies=[Depends(require_same_origin)])
def logout(request: Request, response: Response) -> Dict[str, str]:
    """Revoke the session and clear its cookie."""
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        sessions_collection.delete_one({"_id": sha256(token.encode()).hexdigest()})
    response.delete_cookie(SESSION_COOKIE)
    return {"message": "Logged out"}
