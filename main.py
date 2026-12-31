from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl
import secrets
import string
from app.database import engine
from app.models import Base
from sqlalchemy.orm import Session
from fastapi import Depends
from app.database import get_db
from app.models import URL


app = FastAPI(
    title="URL Shortener API",
    version="1.0.0"
)
Base.metadata.create_all(bind=engine)


# Request schema
class URLRequest(BaseModel):
    url: HttpUrl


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

    short_code = generate_short_code(db)

    db_url = URL(
        original_url = original_url,
        short_code = short_code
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

    db_url.clicks += 1
    db.commit()
    
    return RedirectResponse(
        url=db_url.original_url,
        status_code=status.HTTP_307_TEMPORARY_REDIRECT
    )