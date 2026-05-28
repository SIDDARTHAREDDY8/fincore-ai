"""
Google OAuth2 routes.

Flow:
  Browser → GET /auth/google/login
          → Google consent screen
          → GET /auth/google/callback?code=...
          → redirect to frontend /auth/callback?token=JWT&name=Full+Name
"""
import urllib.parse
import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from app.config import get_settings
from app.services.auth_service import get_or_create_google_user, create_access_token, create_refresh_token

settings = get_settings()

async_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
engine = create_async_engine(async_url)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

router = APIRouter(prefix="/auth", tags=["OAuth"])

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


@router.get("/google/login")
async def google_login():
    """Redirect the browser to Google's OAuth consent screen."""
    if not settings.google_client_id:
        raise HTTPException(
            status_code=501,
            detail="Google OAuth is not configured. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env",
        )

    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "select_account",
    }
    url = f"{GOOGLE_AUTH_URL}?{urllib.parse.urlencode(params)}"
    return RedirectResponse(url=url)


@router.get("/google/callback")
async def google_callback(code: str = "", error: str = ""):
    """Handle Google's redirect after the user authenticates."""
    frontend_error_url = f"{settings.frontend_url}/login?oauth_error=true"

    if error or not code:
        return RedirectResponse(url=frontend_error_url)

    # Exchange authorization code for Google tokens
    async with httpx.AsyncClient() as client:
        try:
            token_resp = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                },
                timeout=10,
            )
            token_resp.raise_for_status()
            google_tokens = token_resp.json()

            # Fetch the user's Google profile
            userinfo_resp = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {google_tokens['access_token']}"},
                timeout=10,
            )
            userinfo_resp.raise_for_status()
            profile = userinfo_resp.json()

        except Exception:
            return RedirectResponse(url=frontend_error_url)

    email = profile.get("email")
    full_name = profile.get("name", email)

    if not email:
        return RedirectResponse(url=frontend_error_url)

    # Get or create the user in our database
    async with AsyncSessionLocal() as db:
        user = await get_or_create_google_user(db, email, full_name)

    # Generate our own JWTs
    access_token = create_access_token(str(user.id))
    refresh_token = create_refresh_token(str(user.id))

    # Redirect browser to frontend callback with tokens in query params
    params = urllib.parse.urlencode({
        "token": access_token,
        "refresh": refresh_token,
        "name": full_name,
    })
    return RedirectResponse(url=f"{settings.frontend_url}/auth/callback?{params}")
