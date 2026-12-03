"""Sign in, sign out, and who's signed in. Public: nothing else requires signing in yet.

The session's token travels in an HttpOnly cookie, so page scripts can't read it. It's Secure, with
the `__Host-` prefix, everywhere but development (app/core/config.py).
"""

from fastapi import APIRouter, Request, Response, status

from app.api.dependencies import ActorDep, SessionDep
from app.core.config import settings
from app.schemas.auth import MeRead, SignInRequest
from app.services import auth

router = APIRouter(tags=["Sign-in"])


@router.post(
    "/auth/sign-in",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: {"description": "The email and password don't match an active person"}},
)
async def sign_in(
    payload: SignInRequest, request: Request, response: Response, session: SessionDep
) -> None:
    """Start a session and set its cookie. A wrong email, a wrong password and someone who can't
    sign in all get the same `401`."""
    signed_in = await auth.sign_in(
        session,
        payload.email,
        payload.password,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    response.set_cookie(
        settings.session_cookie_name,
        signed_in.token,
        max_age=settings.SESSION_MAX_HOURS * 60 * 60,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite="lax",
    )


@router.post("/auth/sign-out", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out(request: Request, response: Response, session: SessionDep) -> None:
    """End the session and clear its cookie. Signing out without a session changes nothing."""
    await auth.sign_out(session, request.cookies.get(settings.session_cookie_name))
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite="lax",
    )


@router.get("/me", responses={401: {"description": "Not signed in"}})
async def read_me(session: SessionDep, actor: ActorDep) -> MeRead:
    """Who's signed in, their roles, and what those let them do."""
    return await auth.me(session, actor)
