"""Fakes for tests of the features that call the AI service."""

import anthropic
import httpx


def api_error(cls: type[anthropic.APIStatusError], status: int) -> anthropic.APIStatusError:
    """The error the Anthropic SDK raises for an answer with this status."""
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls("failed", response=httpx.Response(status, request=request), body=None)
