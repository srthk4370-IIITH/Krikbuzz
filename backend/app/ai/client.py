"""The one door to OpenAI's text model. PRD 17.

Commentary, "Ask the match" and the innings summary all use it:

    reply = await ask([{"role": "user", "content": "Say hello"}], seconds=4)
    reply.content       "Hello!"

Chat moderation has its own connection in chat/moderation.py: it asks another OpenAI service.
"""

import asyncio
import logging
import time

import openai
from openai.types.chat import ChatCompletionMessage

from app.ai import budget
from app.config import settings

log = logging.getLogger(__name__)

# None without a key in .env: then there is no AI, and every ball keeps its template line.
# READ: max_retries=0, because the package would try again by itself and use up our seconds
ai = (
    openai.AsyncOpenAI(api_key=settings.openai_api_key, max_retries=0)
    if settings.openai_api_key
    else None
)


async def ask(messages: list, seconds: float, **options) -> ChatCompletionMessage:
    """The model's reply. Raises openai.OpenAIError or TimeoutError if there is none.

    options go to OpenAI as they are, such as max_completion_tokens=100, or tools=[...] later.
    """
    started = time.monotonic()
    async with asyncio.timeout(seconds):
        reply = await ai.chat.completions.create(
            model=settings.openai_model, messages=messages, **options
        )
    # READ: tokens are what we pay for. budget.py adds them up, and stops us at today's limit
    await budget.add(reply.usage.prompt_tokens, reply.usage.completion_tokens)
    log.info(
        "AI answered",
        extra={
            "model": settings.openai_model,
            "tokens_in": reply.usage.prompt_tokens,
            "tokens_out": reply.usage.completion_tokens,
            "ms": round((time.monotonic() - started) * 1000),
        },
    )
    return reply.choices[0].message
