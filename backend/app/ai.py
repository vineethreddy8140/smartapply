from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from openai import OpenAI
from .settings import settings

client = OpenAI(api_key=settings.OPENAI_API_KEY)

SYSTEM = "You are a strict information extraction engine. Output ONLY valid JSON. No markdown."


def _extract_json(text: str) -> Dict[str, Any]:
    """
    Robustly extract the first JSON object from a model response.
    """
    text = (text or "").strip()

    # Try direct JSON
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass

    # Try find {...} block
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not m:
        raise ValueError("Model did not return JSON.")
    blob = m.group(0)

    try:
        obj = json.loads(blob)
    except Exception as e:
        raise ValueError(f"Invalid JSON from model: {e}")

    if not isinstance(obj, dict):
        raise ValueError("Model JSON was not an object.")
    return obj


def resume_to_json(resume_text: str) -> Dict[str, Any]:
    prompt = f"""
Extract a resume into JSON.

Output ONLY JSON in this exact schema:
{{
  "full_name": string|null,
  "email": string|null,
  "phone": string|null,
  "location": string|null,
  "skills": [string, ...],
  "roles": [string, ...],
  "years_experience": number|null,
  "seniority": "junior"|"mid"|"senior"|null,
  "summary": string|null
}}

Rules:
- "skills" must be a flat list (no duplicates if possible).
- Keep skills as short tokens (e.g., "Spring", "PostgreSQL", "Docker", "AWS").
- If unsure, put null.
- Do NOT invent experience. Infer cautiously.

RESUME:
{resume_text}
"""
    resp = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
    )
    obj = _extract_json(resp.choices[0].message.content)
    return obj


def jd_to_json(jd_text: str) -> Dict[str, Any]:
    prompt = f"""
Extract a job description into JSON.

Output ONLY JSON in this exact schema:
{{
  "title": string|null,
  "company": string|null,
  "min_years_experience": number|null,
  "seniority": "junior"|"mid"|"senior"|null,
  "must_have": [{{"item": string, "importance": "core"|"supporting"|"tooling"}}, ...],
  "nice_to_have": [{{"item": string, "importance": "core"|"supporting"|"tooling"}}, ...]
}}

Rules:
- "must_have" should include true requirements.
- "nice_to_have" should include optional requirements.
- Keep item strings short (1–3 words). Examples: "Python", "SQL", "Airflow", "ETL", "Kafka", "React".
- Importance:
  - core: essential requirement
  - supporting: helpful but not strict
  - tooling: tools/platforms
- Do NOT copy entire sentences into "item".

JOB DESCRIPTION:
{jd_text}
"""
    resp = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
    )
    obj = _extract_json(resp.choices[0].message.content)
    return obj


def canonicalize_items(items: List[str]) -> Dict[str, str]:
    """
    Returns mapping original -> canonical.
    Stable mapping (no index mismatch).
    """
    items = [x.strip() for x in (items or []) if x and x.strip()]
    items = items[:80]
    if not items:
        return {}

    prompt = f"""
Normalize these items into canonical tokens.

Output ONLY JSON:
{{"mapping": {{"<original>":"<canonical>", ...}}}}

Rules:
- Keep canonical names short (1–3 words).
- Merge common variants:
  "Spring Boot"->"Spring", "Postgres"->"PostgreSQL",
  "RESTful"->"REST", "Google Cloud Platform"->"GCP",
  "Github"->"Git", "Node"->"Node.js"
- Do NOT drop items.

ITEMS:
{items}
"""
    resp = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
    )
    obj = _extract_json(resp.choices[0].message.content)
    mapping = obj.get("mapping", {})
    if not isinstance(mapping, dict):
        return {x: x for x in items}

    out = {}
    for x in items:
        out[x] = str(mapping.get(x, x)).strip() or x
    return out
