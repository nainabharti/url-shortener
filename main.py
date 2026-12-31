from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl
import secrets
import string
from app.database import engine
from app.models import Base


app = FastAPI(
    title="URL Shortener API",
    version="1.0.0"
)
Base.metadata.create_all(bind=engine)

# Temporary storage for URL mappings
url_store = {}


# Request schema
class URLRequest(BaseModel):
    url: HttpUrl


# Response schema
class URLResponse(BaseModel):
    original_url: str
    short_code: str
    short_url: str


# Generate a unique short code
def generate_short_code():
    characters = string.ascii_letters + string.digits

    while True:
        short_code = ''.join(
            secrets.choice(characters) for _ in range(7)
        )

        if short_code not in url_store:
            return short_code


# Create shortened URL
@app.post(
    "/api/shorten",
    response_model=URLResponse,
    status_code=status.HTTP_201_CREATED
)
def shorten_url(payload: URLRequest, request: Request):

    original_url = str(payload.url)

    short_code = generate_short_code()

    url_store[short_code] = original_url

    short_url = str(request.base_url) + short_code

    return URLResponse(
        original_url=original_url,
        short_code=short_code,
        short_url=short_url
    )


# Redirect to original URL
@app.get("/{short_code}")
def redirect_url(short_code: str):

    if short_code not in url_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Short URL not found"
        )

    original_url = url_store[short_code]

    return RedirectResponse(
        url=original_url,
        status_code=status.HTTP_307_TEMPORARY_REDIRECT
    )