"""Dependencies shared by the route modules, as ready-to-use annotated types."""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AI_FEATURE_LABELS, PERMISSION_LABELS, AiFeature, Permission
from app.core.config import settings
from app.core.service_errors import Forbidden
from app.db.session import get_session
from app.services import auth
from app.services.activity import Actor
from app.services.embeddings import Embedder, get_embedder

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def current_actor(request: Request, session: SessionDep) -> Actor:
    """Who's asking: the person whose session cookie came with the request, or Anonymous. No
    cookie, an ended or expired session, or a person who's no longer active: all Anonymous.
    Worked out once per request, however many dependencies ask."""
    known = getattr(request.state, "actor", None)
    if known is not None:
        return known
    actor = await auth.actor_for(session, request.cookies.get(settings.session_cookie_name))
    request.state.actor = actor
    return actor


# Sent by the app with every request that changes something (client_application's api-client). A
# form or script on another site can't add a header without the browser asking this server first,
# so a write without it didn't come from the app: a guard against requests forged from other sites.
WRITE_HEADER = "X-Requested-By"
WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def guard_every_request(
    public: frozenset[Callable[..., Awaitable[object]]],
) -> Callable[[Request, AsyncSession], Awaitable[None]]:
    """A dependency for the whole API. A write without WRITE_HEADER gets 403, whoever sends it,
    sign-in included. Then every endpoint needs a working session (401), except the `public` ones,
    for which nobody is looked up: so the app's regular /health checks don't count as activity
    and keep a session from timing out."""

    async def guard(request: Request, session: SessionDep) -> None:
        if request.method in WRITE_METHODS and not request.headers.get(WRITE_HEADER):
            raise Forbidden(f"A request that changes something needs the {WRITE_HEADER} header.")
        route = request.scope.get("route")
        if getattr(route, "endpoint", None) in public:
            return
        # The same as the routes' ActorDep, so a stand-in (the tests') applies here too.
        find_actor = request.app.dependency_overrides.get(current_actor, current_actor)
        if not (await find_actor(request, session)).roles:
            raise auth.NotSignedIn("You're not signed in.")

    return guard


EmbedderDep = Annotated[Embedder, Depends(get_embedder)]
ActorDep = Annotated[Actor, Depends(current_actor)]


def require(permission: Permission) -> Callable[[Actor], Awaitable[Actor]]:
    """A dependency for a router or route: 401 without a working session, 403 for someone whose
    roles don't give `permission` (app/core/access.py). It runs before the request is read, so a
    refused request learns nothing about what it asked for."""

    async def check(actor: ActorDep) -> Actor:
        # Everyone signed in has a role; Anonymous has none.
        if not actor.roles:
            raise auth.NotSignedIn("You're not signed in.")
        if permission not in actor.permissions:
            raise Forbidden(f"Your roles don't include this: {PERMISSION_LABELS[permission]}.")
        return actor

    return check


def require_ai_feature(feature: AiFeature) -> Callable[[Actor], Awaitable[Actor]]:
    """A dependency for a router or route: 401 without a working session, 403 for someone who
    hasn't been given `feature` (Command Center › AI Settings)."""

    async def check(actor: ActorDep) -> Actor:
        if not actor.roles:
            raise auth.NotSignedIn("You're not signed in.")
        if feature not in actor.ai_features:
            raise Forbidden(
                f"You haven't been given {AI_FEATURE_LABELS[feature]}. A SuperAdmin can give it "
                "to you in Command Center › AI Settings."
            )
        return actor

    return check
