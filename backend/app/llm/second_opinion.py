from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import settings
from app.models import AuditFinding, AuditReport, FindingSeverity, FindingSource
from app.llm.ollama import OllamaClient


def _map_severity(s: str) -> FindingSeverity:
    s = (s or "warn").lower()
    if s == "fail":
        return FindingSeverity.FAIL
    if s == "pass":
        return FindingSeverity.PASS
    return FindingSeverity.WARN


async def add_llm_second_opinion(ollama: OllamaClient, report: AuditReport) -> AuditReport:
    """Append LLM-generated findings from structured snapshot (no PDF bytes)."""
    payload = {
        "case_snapshot": report.case_snapshot,
        "existing_rule_codes": [f.code for f in report.findings],
    }
    system = (
        "You are a careful US individual income tax reviewer. "
        "Given ONLY structured JSON extracted locally from tax documents and a return, "
        "list possible issues, missing tie-outs, or items a human should verify. "
        "Do not invent dollar amounts not present in the JSON. "
        'Reply JSON: {"findings":[{"code":"LLM_...","title":"...","severity":"warn|fail|pass",'
        '"message":"...","related_hints":[]}]}'
    )
    user = json.dumps(payload, indent=2)[:24000]
    try:
        data: dict[str, Any] = await ollama.generate_json(
            settings.ollama_reasoning_model,
            system,
            user,
            temperature=0.15,
        )
    except httpx.ConnectError as e:
        url = settings.ollama_base_url.rstrip("/")
        report.findings.append(
            AuditFinding(
                code="LLM_UNAVAILABLE",
                title="Ollama is not reachable",
                severity=FindingSeverity.WARN,
                source=FindingSource.LLM,
                message=(
                    f"Nothing is listening at {url} ({e!r}). "
                    "Start the Ollama app (macOS/Windows) or run `ollama serve` in a terminal, "
                    "then check `curl {url}/api/tags`. "
                    "Pull the reasoning model if needed: "
                    f"`ollama pull {settings.ollama_reasoning_model}`. "
                    "You can still run audits with rule checks only by turning off "
                    "\"Include Ollama second opinion\" in the UI."
                ),
            )
        )
        return report
    except httpx.HTTPStatusError as e:
        url = settings.ollama_base_url.rstrip("/")
        rc = e.response.status_code if e.response is not None else 0
        body = (e.response.text if e.response is not None else "")[:300]
        req_url = str(e.request.url) if e.request is not None else ""
        hints = (
            f"Confirm Ollama with: `curl {url}/api/tags` and `curl {url}/v1/models`. "
            f"Pull the model: `ollama pull {settings.ollama_reasoning_model}`. "
            f"Restart the Taxchecker backend after upgrading Ollama."
        )
        report.findings.append(
            AuditFinding(
                code="LLM_UNAVAILABLE",
                title="Ollama HTTP error",
                severity=FindingSeverity.WARN,
                source=FindingSource.LLM,
                message=(
                    f"HTTP {rc} for {req_url!r} ({e!r}). {hints} "
                    f"Response snippet: {body!r}"
                ),
            )
        )
        return report
    except httpx.HTTPError as e:
        url = settings.ollama_base_url.rstrip("/")
        report.findings.append(
            AuditFinding(
                code="LLM_UNAVAILABLE",
                title="Ollama request error",
                severity=FindingSeverity.WARN,
                source=FindingSource.LLM,
                message=(
                    f"{type(e).__name__}: {e!r}. "
                    f"Check Ollama at {url} and restart the backend."
                ),
            )
        )
        return report
    except Exception as e:
        report.findings.append(
            AuditFinding(
                code="LLM_UNAVAILABLE",
                title="Second opinion unavailable",
                severity=FindingSeverity.WARN,
                source=FindingSource.LLM,
                message=(
                    f"Ollama request failed ({e!r}). "
                    f"If the model is missing, run: `ollama pull {settings.ollama_reasoning_model}`."
                ),
            )
        )
        return report

    for item in data.get("findings", []) or []:
        if not isinstance(item, dict):
            continue
        report.findings.append(
            AuditFinding(
                code=str(item.get("code", "LLM_NOTE"))[:64],
                title=str(item.get("title", "LLM finding"))[:200],
                severity=_map_severity(str(item.get("severity", "warn"))),
                source=FindingSource.LLM,
                message=str(item.get("message", ""))[:2000],
            )
        )
    return report
