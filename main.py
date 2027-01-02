from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl, Field
import secrets
import string
from app.database import engine
from app.models import Base
from sqlalchemy.orm import Session
from fastapi import Depends
from app.database import get_db
from app.models import URL
from typing import Optional
from pydantic import field_validator
import re
from datetime import datetime, timedelta, timezone


app = FastAPI(
    title="URL Shortener API",
    version="1.0.0"
)
Base.metadata.create_all(bind=engine)


# Request schema
class URLRequest(BaseModel):
    url: HttpUrl
    custom_alias: Optional[str] = None

    @field_validator("custom_alias")
    @classmethod
    def validate_custom_alias(cls, value):
        if value is not None:
            if not re.fullmatch(r"^[a-zA-Z0-9_-]+$", value):
                raise ValueError("Custom alias can only contain letters, numbers, hyphens, and underscores")
        return value
    expires_in_hours: Optional[int] = Field(default=None, gt=0)

# Response schema
class URLResponse(BaseModel):
    original_url: str
    short_code: str
    short_url: str


# Generate a unique short code
def generate_short_code(db: Session):
    characters = string.ascii_letters + string.digits

    while True:
        short_code = ''.join(
            secrets.choice(characters) for _ in range(7)
        )

        existing_url = db.query(URL).filter(
            URL.short_code == short_code
        ).first()

        if not existing_url:
            return short_code

# Create shortened URL
@app.post(
    "/api/shorten",
    response_model=URLResponse,
    status_code=status.HTTP_201_CREATED
)
def shorten_url(payload: URLRequest, request: Request, db: Session = Depends(get_db)):

    original_url = str(payload.url)

    if payload.custom_alias:
        existing_url = db.query(URL).filter(
            URL.short_code == payload.custom_alias
        ).first()

        if existing_url:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Custom alias already exists"
            )

        short_code = payload.custom_alias
    else:
        short_code = generate_short_code(db)

    expires_at = None

    if payload.expires_in_hours is not None:
        expires_at = datetime.now(timezone.utc) + timedelta(
            hours=payload.expires_in_hours
        )

    db_url = URL(
        original_url = original_url,
        short_code = short_code,
        expires_at = expires_at
    )

    db.add(db_url)
    db.commit()
    db.refresh(db_url)

    short_url = str(request.base_url) + short_code

    return URLResponse(
        original_url=original_url,
        short_code=short_code,
        short_url=short_url
    )


# Redirect to original URL
@app.get("/{short_code}")
def redirect_url(short_code: str, db: Session = Depends(get_db)):

    db_url = db.query(URL).filter(URL.short_code == short_code).first()

    if not db_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Short URL not found"
        )

    if db_url.expires_at is not None:
        expires_at = db_url.expires_at

        if expires_at.tzinfo is None:
           expires_at = expires_at.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) >= expires_at:
           raise HTTPException(
               status_code=status.HTTP_410_GONE, 
               detail="This shortened URL has expired"
           )

    db_url.clicks += 1
    db.commit()
    
    return RedirectResponse(
        url=db_url.original_url,
        status_code=status.HTTP_307_TEMPORARY_REDIRECT
    )

@app.get("/api/analytics/{short_code}")
def get_url_analytics(short_code: str, db: Session = Depends(get_db)):
    db_short_url = db.query(URL).filter(
        URL.short_code == short_code
    ).first()

    if not db_short_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Short URL not found"
        )

    return {
        "original_url": db_short_url.original_url,
        "short_code": db_short_url.short_code,
        "clicks": db_short_url.clicks,
        "created_at":db_short_url.created_at,
        "expires_at": db_short_url.expires_at
    }