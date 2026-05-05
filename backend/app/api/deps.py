from collections.abc import AsyncGenerator

from sqlmodel import Session

from app.db import get_session
from app.llm.ollama import OllamaClient


def get_db_session():
    yield from get_session()


async def get_ollama() -> AsyncGenerator[OllamaClient | None, None]:
    client: OllamaClient | None = None
    try:
        client = OllamaClient()
        yield client
    except Exception:
        yield None
    finally:
        if client is not None:
            await client.aclose()
