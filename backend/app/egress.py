"""Block outbound HTTP except Ollama on localhost."""

from __future__ import annotations

import logging
import socket
from urllib.parse import urlparse

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost"})
_DEFAULT_OLLAMA_PORT = 11434


def _parse_ollama_url() -> tuple[str, int]:
    p = urlparse(settings.ollama_base_url)
    host = p.hostname or "127.0.0.1"
    port = p.port or _DEFAULT_OLLAMA_PORT
    return host, port


def assert_ollama_url_is_local() -> None:
    host, _ = _parse_ollama_url()
    if host not in _ALLOWED_HOSTS:
        raise RuntimeError(
            f"Ollama URL must use localhost/127.0.0.1 only; got host={host!r}. "
            "Refusing to start to prevent accidental cloud LLM usage."
        )


def validate_outbound_url(url: str) -> None:
    """Raise if URL is not local Ollama."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in {h.lower() for h in _ALLOWED_HOSTS}:
        raise RuntimeError(f"Blocked outbound URL (non-localhost): {url}")


def create_ollama_client() -> httpx.AsyncClient:
    assert_ollama_url_is_local()
    # No base_url: callers use explicit absolute paths to avoid merge bugs with some httpx/OS combos.
    return httpx.AsyncClient(
        timeout=httpx.Timeout(600.0, connect=30.0),
        limits=httpx.Limits(max_connections=5),
    )


async def strict_offline_self_test() -> None:
    """If strict_offline, verify we cannot reach the public internet."""
    if not settings.strict_offline:
        return
    try:
        sock = socket.create_connection(("example.com", 443), timeout=3)
        sock.close()
    except OSError:
        logger.info("strict_offline: could not reach example.com:443 (expected)")
        return
    raise RuntimeError(
        "TAXCHECKER_STRICT_OFFLINE=1 but outbound TCP to example.com:443 succeeded. "
        "Disable networking or fix firewall before handling sensitive tax data."
    )
