from __future__ import annotations

import base64
import json
import logging
from typing import Any

import httpx

from app.config import settings
from app.egress import create_ollama_client, validate_outbound_url

logger = logging.getLogger(__name__)


def _ollama_messages_to_openai(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map Ollama /api/chat message shape to OpenAI-compatible /v1/chat/completions."""
    out: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content")
        images = m.get("images")
        if images and isinstance(images, list):
            parts: list[dict[str, Any]] = []
            if isinstance(content, str) and content.strip():
                parts.append({"type": "text", "text": content})
            for img_b64 in images:
                if not isinstance(img_b64, str):
                    continue
                url = img_b64 if img_b64.startswith("data:") else f"data:image/png;base64,{img_b64}"
                parts.append({"type": "image_url", "image_url": {"url": url}})
            out.append({"role": role, "content": parts})
        else:
            out.append({"role": role, "content": content if isinstance(content, str) else str(content)})
    return out


class OllamaClient:
    """Async Ollama API client restricted to configured localhost URL."""

    def __init__(self, client: httpx.AsyncClient | None = None):
        validate_outbound_url(settings.ollama_base_url)
        self._api_root = settings.ollama_base_url.rstrip("/")
        self._owns_client = client is None
        self._client = client or create_ollama_client()

    def _url(self, path: str) -> str:
        p = path if path.startswith("/") else f"/{path}"
        u = f"{self._api_root}{p}"
        validate_outbound_url(u)
        return u

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def _chat_native_shape(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Return {"message": {"content": str}}.

        Prefer OpenAI-compatible **/v1/chat/completions** first (reliable on current Ollama),
        then **/api/chat**, then **/api/generate** for text-only.
        """
        has_images = any(m.get("images") for m in payload.get("messages", []))
        oa_messages = _ollama_messages_to_openai(payload["messages"])
        opts = payload.get("options") or {}
        openai_base: dict[str, Any] = {
            "model": payload["model"],
            "messages": oa_messages,
            "stream": False,
        }
        if "temperature" in opts:
            openai_base["temperature"] = opts["temperature"]

        openai_variants: list[dict[str, Any]] = []
        if payload.get("format") == "json":
            openai_variants.append({**openai_base, "response_format": {"type": "json_object"}})
        openai_variants.append(openai_base)

        r_v1: httpx.Response | None = None
        for ob in openai_variants:
            r_v1 = await self._client.post(self._url("/v1/chat/completions"), json=ob)
            if r_v1.status_code == 200:
                data = r_v1.json()
                content = data["choices"][0]["message"]["content"]
                return {"message": {"content": content}}
            if r_v1.status_code not in (400, 422) or "response_format" not in ob:
                break
            logger.info(
                "Ollama /v1/chat/completions %s; retrying without response_format",
                r_v1.status_code,
            )

        if r_v1 is not None:
            logger.warning(
                "Ollama /v1/chat/completions HTTP %s: %s",
                r_v1.status_code,
                (r_v1.text or "")[:400],
            )

        r_chat = await self._client.post(self._url("/api/chat"), json=payload)
        if r_chat.status_code == 200:
            return r_chat.json()
        logger.warning(
            "Ollama /api/chat HTTP %s: %s",
            r_chat.status_code,
            (r_chat.text or "")[:400],
        )

        if has_images:
            # Prefer surfacing the OpenAI-compatible error if we have it
            if r_v1 is not None:
                r_v1.raise_for_status()
            r_chat.raise_for_status()

        system_parts: list[str] = []
        user_parts: list[str] = []
        for m in payload["messages"]:
            c = m.get("content")
            if not isinstance(c, str):
                continue
            if m.get("role") == "system":
                system_parts.append(c)
            else:
                user_parts.append(c)
        prompt = "\n\n".join(system_parts + user_parts).strip()
        gen: dict[str, Any] = {
            "model": payload["model"],
            "prompt": prompt,
            "stream": False,
            "options": payload.get("options") or {},
        }
        if payload.get("format") == "json":
            gen["format"] = "json"
        r_gen = await self._client.post(self._url("/api/generate"), json=gen)
        r_gen.raise_for_status()
        content = r_gen.json().get("response", "")
        return {"message": {"content": content}}

    async def generate_json(
        self,
        model: str,
        system: str,
        user: str,
        *,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        payload = {
            "model": model,
            "stream": False,
            "options": {"temperature": temperature},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "format": "json",
        }
        data = await self._chat_native_shape(payload)
        content = data.get("message", {}).get("content", "{}")
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            logger.warning("Ollama returned non-JSON; wrapping raw")
            return {"raw": content}

    async def generate_text(
        self,
        model: str,
        system: str,
        user: str,
        *,
        temperature: float = 0.2,
    ) -> str:
        payload = {
            "model": model,
            "stream": False,
            "options": {"temperature": temperature},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        data = await self._chat_native_shape(payload)
        return data.get("message", {}).get("content", "")

    async def vision_ocr_page(
        self,
        model: str,
        png_bytes: bytes,
        hint: str,
    ) -> str:
        """Ask vision model to transcribe visible text from a page image."""
        b64 = base64.standard_b64encode(png_bytes).decode("ascii")
        payload = {
            "model": model,
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": (
                        f"{hint}\nTranscribe all visible text on this tax document page. "
                        "Preserve line breaks. Output plain text only, no markdown."
                    ),
                    "images": [b64],
                }
            ],
        }
        data = await self._chat_native_shape(payload)
        return data.get("message", {}).get("content", "")
