"""One structured call to the AI service, and what its failures say, for every Askme AI use.

Each failure has a `kind` for the activity log and a message for whoever asked: try again, ask
another way, or tell the administrator (a rejected key or something unexpected).
"""

import asyncio
import uuid
from typing import Any

import anthropic

from app.core.config import settings
from app.core.service_errors import ServiceError

_TRY_AGAIN = "{feature} couldn't reach its AI service just now. Try again in a moment."
_DECLINED = "The AI service declined this question. Try asking it another way."
_TELL_ADMIN = "{feature} can't connect to its AI service. Please let your Braid administrator know."


class AiFailed(ServiceError):
    """The AI service couldn't answer. `tell_admin` when only an administrator can fix it."""

    status_code = 502
    code = "ai_failed"

    def __init__(self, feature: str, kind: str, message: str = _TRY_AGAIN) -> None:
        super().__init__(message.format(feature=feature))
        self.feature = feature
        self.kind = kind
        self.tell_admin = message is _TELL_ADMIN

    def with_reference(self, reference: uuid.UUID) -> AiFailed:
        """When only an administrator can fix it, the same failure naming its logged row's
        reference, for them to find in Usage & Activity."""
        if not self.tell_admin:
            return self
        return AiFailed(self.feature, self.kind, f"{self} Reference: {reference}")


class ReplyUnfit(AiFailed):
    """The reply didn't fit the output format: a caller may send it back once to be fixed."""

    def __init__(self, feature: str, error: ValueError) -> None:
        super().__init__(feature, "unusable_reply")
        self.error = error


async def parse(
    feature: str, *, time_limit: float, max_retries: int = 1, fallback: bool = False, **request: Any
) -> Any:
    """`messages.parse` with `request`, its reply checked as complete. With `fallback`, a declined
    request is run again on the model the API picks, in the same call."""
    try:
        async with (
            asyncio.timeout(time_limit),
            anthropic.AsyncAnthropic(
                api_key=settings.ANTHROPIC_API_KEY.get_secret_value(),
                timeout=time_limit,
                max_retries=max_retries,
            ) as client,
        ):
            if fallback:
                response = await client.beta.messages.parse(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **request
                )
            else:
                response = await client.messages.parse(**request)
    except anthropic.APITimeoutError, TimeoutError:
        raise AiFailed(feature, "timeout") from None
    except anthropic.RateLimitError:
        raise AiFailed(feature, "busy") from None
    except anthropic.InternalServerError:  # 5xx, overloaded among them
        raise AiFailed(feature, "overloaded") from None
    except anthropic.APIConnectionError:
        raise AiFailed(feature, "unreachable") from None
    except anthropic.AuthenticationError, anthropic.PermissionDeniedError:
        raise AiFailed(feature, "key_rejected", _TELL_ADMIN) from None
    except anthropic.APIError:
        raise AiFailed(feature, "unexpected", _TELL_ADMIN) from None
    except ValueError as error:  # a reply that didn't fit the output format
        raise ReplyUnfit(feature, error) from None
    if response.stop_reason == "refusal":
        raise AiFailed(feature, "declined", _DECLINED)
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise AiFailed(feature, "unusable_reply")
    return response
