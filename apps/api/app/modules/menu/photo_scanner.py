"""Extract structured menu items (name, price, category, dietary) from a menu photo via Gemini."""

import base64
import json
import re
from decimal import Decimal, InvalidOperation

import httpx

from app.core.config import settings
from app.core.exceptions import AppError

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
VALID_DIETARY = {"VEG", "NON_VEG", "JAIN", "EGG", "VEGAN"}

EXTRACTION_PROMPT = """You are reading a photograph of a restaurant menu.
Extract every dish/drink with its price and category.
Return ONLY a valid JSON array (no markdown fences, no commentary).
Each object must follow this exact shape:
{
  "category": "Starters",
  "name": "Paneer Tikka",
  "price": 240,
  "dietary_type": "VEG",
  "description": ""
}
Rules:
- "price" must be a positive number (digits and optional decimal, no currency symbol).
- "dietary_type" must be one of: VEG, NON_VEG, JAIN, EGG, VEGAN (default VEG if unclear).
- Skip headers, phone numbers, GST notes, or items without a readable price.
- If multiple sizes exist, pick the base/regular price or list each size as its own item.
"""


def _extract_json_array(raw_text: str) -> list[dict[str, object]]:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start == -1 or end == -1 or end <= start:
        return []
    parsed = json.loads(cleaned[start : end + 1])
    return parsed if isinstance(parsed, list) else []


async def analyze_menu_photo(*, image_bytes: bytes, content_type: str) -> list[dict[str, object]]:
    """Send in-memory menu photo to Gemini Vision and return sanitized item drafts."""
    if content_type not in ALLOWED_MIME_TYPES:
        raise AppError(
            message="Unsupported image type. Upload a JPG, PNG, or WebP photo.",
            status_code=400,
            code="INVALID_IMAGE_TYPE",
        )
    if not image_bytes:
        raise AppError(message="Uploaded image file is empty.", status_code=400, code="EMPTY_IMAGE")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise AppError(
            message="Image is too large. Please upload a photo smaller than 5 MB.",
            status_code=400,
            code="IMAGE_TOO_LARGE",
        )
    if not settings.gemini_api_key:
        raise AppError(
            message=(
                "AI menu photo scanning requires GEMINI_API_KEY to be configured on the server."
            ),
            status_code=503,
            code="GEMINI_NOT_CONFIGURED",
        )

    b64_data = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": EXTRACTION_PROMPT},
                    {"inline_data": {"mime_type": content_type, "data": b64_data}},
                ]
            }
        ],
        "generationConfig": {"temperature": 0.1},
    }

    candidates = list(
        dict.fromkeys([settings.gemini_model, "gemini-flash-latest", "gemini-3.8-flash"])
    )
    response: httpx.Response | None = None
    last_err = ""
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            for model in candidates:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent"
                )
                resp = await client.post(
                    url,
                    params={"key": settings.gemini_api_key},
                    json=payload,
                )
                if resp.status_code == 200:
                    response = resp
                    break
                last_err = f"{model}: HTTP {resp.status_code}"
                if resp.status_code in {401, 403}:
                    break
    except httpx.HTTPError as exc:
        raise AppError(
            message="Unable to reach Gemini Vision API right now. Please try again.",
            status_code=502,
            code="VISION_API_UNREACHABLE",
        ) from exc

    if response is None:
        raise AppError(
            message=(
                f"Vision API rejected the request ({last_err}). "
                "Check GEMINI_API_KEY and retry."
            ),
            status_code=502,
            code="VISION_API_ERROR",
        )

    body = response.json()
    try:
        text = body["candidates"][0]["content"]["parts"][0]["text"]
        raw_items = _extract_json_array(str(text))
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise AppError(
            message="Could not parse dishes from this photo. Try a clearer, well-lit image.",
            status_code=422,
            code="MENU_PARSE_FAILED",
        ) from exc

    results: list[dict[str, object]] = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()[:160]
        if not name:
            continue
        try:
            price = Decimal(str(entry.get("price", ""))).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            continue
        if price <= Decimal("0.00"):
            continue
        dietary = str(entry.get("dietary_type") or "VEG").upper().strip()
        if dietary not in VALID_DIETARY:
            dietary = "VEG"
        category = str(entry.get("category") or "General").strip()[:100] or "General"
        description = str(entry.get("description") or "").strip()[:500] or None
        results.append(
            {
                "category": category,
                "name": name,
                "price": price,
                "dietary_type": dietary,
                "description": description,
            }
        )
    return results
