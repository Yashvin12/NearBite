"""Adapters for LLM intent extraction, Whisper STT, and PaddleOCR (ADR-0004).

All adapters satisfy Protocol interfaces from ``app.domain.ports`` so the
domain module ``OwnerAIAssistant`` remains completely decoupled from SDKs.
When external credentials/URLs are omitted, deterministic local adapters run
offline without fabricating catalog data or mutating live tables.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.core.config import Settings
from app.domain.ports import (
    ExtractedIntent,
    LLMIntentExtractor,
    MenuOCRPort,
    OCRResult,
    SpeechToTextPort,
    TranscriptionResult,
)

logger = logging.getLogger("nearbite.ai")

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_MARATHI_DEVANAGARI_MARKERS = (
    "आहे",
    "करा",
    "थाळी",
    "किंमत",
    "जोडा",
    "तयार",
    "आठवड्याची",
    "झाली",
    "कोणती",
    "आजच्या",
    "मेन्यूमध्ये",
    "सूट",
    "ठेवा",
    "सुरू",
    "संपले",
)

_MARATHI_LATIN_MARKERS = (
    "kara",
    "theva",
    "jhali",
    "ahe",
    "aajchya",
    "sarvat jast",
    "kiti jhali",
    "sathi",
    "sutta",
    "suru",
    "jod",
)

_HINDI_LATIN_MARKERS = (
    "karo",
    "hai",
    "nahi",
    "nahin",
    "mein",
    "kitni",
    "sabse",
    "zyada",
    "hafta",
    "hafte",
    "bikri",
    "banao",
    "rakh",
    "jodo",
    "dalo",
    "hui",
)

_ACTION_STOP_WORDS = {
    "add",
    "include",
    "put",
    "create",
    "new",
    "menu",
    "item",
    "items",
    "to",
    "in",
    "the",
    "my",
    "today",
    "todays",
    "today's",
    "on",
    "for",
    "mein",
    "me",
    "aaj",
    "aajchya",
    "karo",
    "kara",
    "jodo",
    "dalo",
    "please",
    "plz",
    "Rs",
    "rs",
    "inr",
    "rupees",
    "rupee",
    "price",
    "rate",
    "at",
    "with",
}


def normalize_command_text(raw: str) -> str:
    return re.sub(r"\s+", " ", raw.translate(_DEVANAGARI_DIGITS)).strip()


def detect_language(text: str) -> str:
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        if any(marker in text for marker in _MARATHI_DEVANAGARI_MARKERS):
            return "mr"
        return "hi"
    lower = text.lower()
    if any(re.search(rf"\b{re.escape(m)}\b", lower) for m in _MARATHI_LATIN_MARKERS):
        return "mr"
    if any(re.search(rf"\b{re.escape(m)}\b", lower) for m in _HINDI_LATIN_MARKERS):
        return "hi"
    return "en"


def _match_thali_from_context(
    lower_text: str,
    raw_text: str,
    context: dict[str, Any],
) -> tuple[dict[str, Any] | None, list[str]]:
    thalis: list[dict[str, Any]] = context.get("thalis") or []
    if not thalis:
        return None, ["no_existing_thalis_in_mess"]

    # Prefer exact or longest name substring match (English or Devanagari keyword mapping).
    candidates: list[tuple[int, dict[str, Any]]] = []
    for thali in thalis:
        name = str(thali.get("name", "")).lower()
        if not name:
            continue
        if name in lower_text:
            candidates.append((len(name) + 100, thali))
            continue
        tokens = [t for t in re.split(r"[\s\-_/]+", name) if len(t) >= 3 and t not in {"thali", "mess"}]
        overlap = sum(1 for tok in tokens if tok in lower_text)
        if overlap:
            candidates.append((overlap * 10, thali))

    if not candidates:
        if any(k in lower_text or k in raw_text for k in ("special", "स्पेशल", "खास")):
            for thali in thalis:
                if "special" in str(thali.get("name", "")).lower():
                    candidates.append((50, thali))
        elif any(k in lower_text or k in raw_text for k in ("jain", "जैन")):
            for thali in thalis:
                if str(thali.get("dietary_preference", "")).lower() == "jain":
                    candidates.append((50, thali))
        elif any(k in lower_text or k in raw_text for k in ("non-veg", "non veg", "chicken", "चिकन", "नॉनव्हेज")):
            for thali in thalis:
                if str(thali.get("dietary_preference", "")).lower() == "non-veg":
                    candidates.append((50, thali))
        elif any(k in lower_text or k in raw_text for k in ("veg", "व्हेज", "शाकाहारी")):
            for thali in thalis:
                if str(thali.get("dietary_preference", "")).lower() == "veg":
                    candidates.append((40, thali))

    if not candidates:
        if len(thalis) == 1:
            return thalis[0], ["inferred_only_thali"]
        return thalis[0], ["ambiguous_thali_match"]

    candidates.sort(key=lambda item: item[0], reverse=True)
    top_score, best = candidates[0]
    flags: list[str] = []
    if len(candidates) > 1 and candidates[1][0] == top_score:
        flags.append("ambiguous_thali_match")
    return best, flags


def _extract_price(text: str) -> float | None:
    currency_patterns = (
        r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d{1,2})?)",
        r"(\d+(?:\.\d{1,2})?)\s*(?:₹|rs\.?|inr|rupees?|रुपये|रुपए|रुपया)",
        r"(?:price|rate|to|at|किंमत|कीमत|किमत|दाम|भाव)\s*(?:is|to|at|be|₹|rs\.?)?\s*(\d+(?:\.\d{1,2})?)",
    )
    for pattern in currency_patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return float(match.group(1))
    numbers = re.findall(r"\b(\d+(?:\.\d{1,2})?)\b", text)
    if numbers:
        return float(numbers[-1])
    return None


def _detect_dietary(text: str) -> str:
    lower = text.lower()
    if any(k in lower or k in text for k in ("jain", "जैन")):
        return "jain"
    if any(
        k in lower or k in text
        for k in ("non-veg", "non veg", "chicken", "egg", "mutton", "fish", "चिकन", "अंडा", "मटन")
    ):
        return "non-veg"
    return "veg"


def _parse_ocr_menu_lines(raw_text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for raw_line in raw_text.splitlines():
        line = normalize_command_text(raw_line)
        if not line or len(line) < 2:
            continue
        if re.match(r"^(menu|today'?s?\s+menu|lunch|dinner|thali\s+menu|date|मेन्यू|आजचा\s+मेन्यू)\b[:\-]*$", line, re.I):
            continue
        line = re.sub(r"^[\-\*\•\d\.\)\s]+", "", line).strip()
        if not line:
            continue

        quantity_note: str | None = None
        price_hint: float | None = None
        price_match = re.search(r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s*(?:रुपये|रुपए)", line, re.I)
        if price_match:
            price_hint = float(price_match.group(1) or price_match.group(2))
            line = (line[: price_match.start()] + line[price_match.end() :]).strip(" -–:,|")

        qty_match = re.search(r"(\d+\s*(?:pcs?|pieces?|roti|chapati|bowls?|katori|plate|ml|g|gm))\b", line, re.I)
        if qty_match:
            quantity_note = qty_match.group(1).strip()
            line = (line[: qty_match.start()] + line[qty_match.end() :]).strip(" -–:,|()")

        parts = re.split(r"\s*[-–:]\s*", line, maxsplit=1)
        name = parts[0].strip(" ,.")
        if len(parts) > 1 and not quantity_note and parts[1].strip():
            quantity_note = parts[1].strip(" ,.")

        if name and len(name) >= 2:
            entry: dict[str, Any] = {
                "name": name,
                "dietary_preference": _detect_dietary(line),
                "quantity_note": quantity_note,
            }
            if price_hint is not None:
                entry["price_hint"] = price_hint
            items.append(entry)
    return items


class LocalMultilingualIntentExtractor:
    """Deterministic English, Hindi, and Marathi intent extractor (ADR-0004)."""

    def extract_intent(
        self,
        *,
        command_text: str,
        source_type: str,
        context: dict[str, Any],
    ) -> ExtractedIntent:
        normalized = normalize_command_text(command_text)
        lower = normalized.lower()
        language = detect_language(normalized)

        if not normalized:
            return ExtractedIntent(
                detected_action="manual_review",
                is_mutation=True,
                language=language,
                payload={"raw_text": ""},
                uncertainty_flags=["empty_command", "manual_review_required"],
                confidence=0.0,
            )

        # 1. Read-only analytics queries
        is_sales_query = any(
            k in lower or k in normalized
            for k in (
                "weekly sales",
                "week sales",
                "sales this week",
                "revenue this week",
                "weekly revenue",
                "hafte ki bikri",
                "hafta bikri",
                "bikri kitni",
                "is hafte",
                "आठवड्याची विक्री",
                "साप्ताहिक विक्री",
                "हफ्ते की बिक्री",
                "विक्री किती",
                "बिक्री कितनी",
            )
        )
        if is_sales_query:
            return ExtractedIntent(
                detected_action="query_weekly_sales",
                is_mutation=False,
                language=language,
                payload={"window_days": 7},
                confidence=0.95,
            )

        is_top_thali_query = any(
            k in lower or k in normalized
            for k in (
                "most ordered",
                "top thali",
                "best selling",
                "popular thali",
                "sabse zyada",
                "sabse jyada",
                "kaunsi thali",
                "sarvat jast",
                "सर्वात जास्त",
                "सबसे ज्यादा",
                "अधिक ऑर्डर",
                "मोस्ट ऑर्डर",
            )
        )
        if is_top_thali_query:
            return ExtractedIntent(
                detected_action="query_most_ordered_thali",
                is_mutation=False,
                language=language,
                payload={},
                confidence=0.95,
            )

        # 2. OCR multi-line menu extraction
        if source_type == "ocr" and ("\n" in command_text or len(command_text.splitlines()) > 1):
            ocr_items = _parse_ocr_menu_lines(command_text)
            if ocr_items:
                flags = ["ocr_extracted_review_recommended"]
                return ExtractedIntent(
                    detected_action="add_menu_item",
                    is_mutation=True,
                    language=language,
                    payload={"items": ocr_items},
                    uncertainty_flags=flags,
                    confidence=0.82,
                )

        # 3. Coupon creation
        is_coupon = any(
            k in lower or k in normalized
            for k in ("coupon", "promo", "offer code", "discount", "कूपन", "सूट", "छूट", "ऑफर", "% off", "percent off", "flat")
        )
        if is_coupon:
            flags = []
            percent_match = re.search(r"(\d+(?:\.\d{1,2})?)\s*(?:%|percent|प्रतिशत|टक्के)", lower)
            flat_match = re.search(
                r"(?:flat|off|₹|rs\.?|सूट|छूट)\s*(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s*(?:₹|rs\.?|rupees?|रुपये|रुपए)\s*(?:off|सूट|छूट|discount)?",
                lower,
            )
            if percent_match:
                discount_type = "percent"
                discount_value = float(percent_match.group(1))
            elif flat_match:
                discount_type = "flat"
                discount_value = float(flat_match.group(1) or flat_match.group(2))
            else:
                discount_type = "flat"
                discount_value = 0.0
                flags.append("missing_discount_value")

            min_match = re.search(r"(?:min(?:imum)?(?:\s+order)?|किमान|न्यूनतम)\s*(?:value|order)?\s*(?:₹|rs\.?)?\s*(\d+(?:\.\d{1,2})?)", lower)
            max_match = re.search(r"(?:max(?:imum)?(?:\s+discount)?|cap|कमाल|अधिकतम)\s*(?:cap|discount)?\s*(?:₹|rs\.?)?\s*(\d+(?:\.\d{1,2})?)", lower)
            days_match = re.search(r"(\d+)\s*(?:days?|दिवस|दिन)", lower)

            code_match = re.search(
                r"(?:coupon|code|कूपन|कोड)\s+(?:named|called|is|as|:)?\s*([A-Za-z][A-Za-z0-9]{2,18})\b",
                normalized,
                flags=re.IGNORECASE,
            )
            code: str | None = None
            if code_match and code_match.group(1).lower() not in {"for", "off", "flat", "save", "with", "min", "max", "तैयार", "तयार"}:
                code = code_match.group(1).upper()
            else:
                # Look for an explicit uppercase alphanumeric token with digits or length >= 4
                token_match = re.search(r"\b([A-Z]{2,}[A-Z0-9]*\d[A-Z0-9]*)\b", normalized)
                if token_match:
                    code = token_match.group(1).upper()
            if not code:
                suffix = int(discount_value) if discount_value else 10
                code = f"{'PCT' if discount_type == 'percent' else 'FLAT'}{suffix}"
                flags.append("inferred_coupon_code")

            min_order_value = float(min_match.group(1)) if min_match else 0.0
            max_discount_cap = float(max_match.group(1)) if max_match else None
            expiry_days = int(days_match.group(1)) if days_match else 7
            if not days_match:
                flags.append("default_expiry_7_days")

            title = (
                f"{int(discount_value)}% off" if discount_type == "percent" else f"Flat ₹{int(discount_value)} off"
            )
            return ExtractedIntent(
                detected_action="create_coupon",
                is_mutation=True,
                language=language,
                payload={
                    "code": code,
                    "title": title,
                    "discount_type": discount_type,
                    "discount_value": discount_value,
                    "min_order_value": min_order_value,
                    "max_discount_cap": max_discount_cap,
                    "expiry_days": expiry_days,
                    "usage_limit": 100,
                    "per_customer_limit": 1,
                },
                uncertainty_flags=flags,
                confidence=0.86 if not flags else 0.72,
            )

        # 4. Mess temporary closure / reopen
        mentions_mess = any(k in lower or k in normalized for k in ("mess", "मेस"))
        mentions_thali = any(k in lower or k in normalized for k in ("thali", "थाळी", "थाली"))
        close_words = ("close", "closed", "shut", "band", "बंद", "temporarily close")
        open_words = ("reopen", "open", "resume", "chalu", "suru", "उघडा", "चालू", "सुरू", "खोलो")

        if mentions_mess and not mentions_thali:
            if any(k in lower or k in normalized for k in close_words):
                return ExtractedIntent(
                    detected_action="set_mess_closure",
                    is_mutation=True,
                    language=language,
                    payload={"is_open": False, "reason": normalized},
                    confidence=0.92,
                )
            if any(k in lower or k in normalized for k in open_words):
                return ExtractedIntent(
                    detected_action="set_mess_closure",
                    is_mutation=True,
                    language=language,
                    payload={"is_open": True, "reason": normalized},
                    confidence=0.92,
                )

        # 5. Thali availability toggle
        unavailable_words = (
            "unavailable",
            "out of stock",
            "sold out",
            "not available",
            "nahi hai",
            "band",
            "बंद",
            "उपलब्ध नाही",
            "उपलब्ध नहीं",
            "संपले",
            "खत्म",
        )
        available_words = (
            "mark available",
            "back in stock",
            "available again",
            "is available",
            "chalu",
            "suru",
            "उपलब्ध आहे",
            "उपलब्ध है",
            "चालू",
            "सुरू",
        )
        if mentions_thali and any(k in lower or k in normalized for k in unavailable_words):
            thali, flags = _match_thali_from_context(lower, normalized, context)
            return ExtractedIntent(
                detected_action="set_thali_availability",
                is_mutation=True,
                language=language,
                payload={
                    "thali_id": thali["id"] if thali else None,
                    "thali_name": thali["name"] if thali else None,
                    "is_available": False,
                },
                uncertainty_flags=flags,
                confidence=0.9 if not flags else 0.72,
            )
        if mentions_thali and any(k in lower or k in normalized for k in available_words):
            thali, flags = _match_thali_from_context(lower, normalized, context)
            return ExtractedIntent(
                detected_action="set_thali_availability",
                is_mutation=True,
                language=language,
                payload={
                    "thali_id": thali["id"] if thali else None,
                    "thali_name": thali["name"] if thali else None,
                    "is_available": True,
                },
                uncertainty_flags=flags,
                confidence=0.9 if not flags else 0.72,
            )

        # 6. Set Thali price
        price_words = (
            "price",
            "rate",
            "cost",
            "set",
            "update",
            "change",
            "₹",
            "rs",
            "rupee",
            "किंमत",
            "कीमत",
            "किमत",
            "दाम",
            "रुपये",
            "रुपए",
        )
        if (mentions_thali or "price" in lower or "किंमत" in normalized or "कीमत" in normalized) and any(
            k in lower or k in normalized for k in price_words
        ):
            price = _extract_price(normalized)
            thali, flags = _match_thali_from_context(lower, normalized, context)
            if price is None:
                flags.append("missing_price")
            elif price <= 0 or price > 2000:
                flags.append("unusual_price_value")
            return ExtractedIntent(
                detected_action="set_thali_price",
                is_mutation=True,
                language=language,
                payload={
                    "thali_id": thali["id"] if thali else None,
                    "thali_name": thali["name"] if thali else None,
                    "original_price": price,
                },
                uncertainty_flags=flags,
                confidence=0.92 if not flags else 0.65,
            )

        # 7. Add menu item(s)
        add_words = ("add ", "include ", "put ", "new item", "जोडा", "जोड़ो", "घ्या", "डालो", "ऐड", "add karo", "add kara")
        if any(k in lower or k in normalized for k in add_words):
            cleaned = re.sub(
                r"\b(add|include|put|new item|to menu|in menu|on menu|today'?s?\s+menu|menu mein|menu me|menu|karo|kara|please|plz|jodo|dalo)\b",
                " ",
                normalized,
                flags=re.IGNORECASE,
            )
            for dev_word in ("आजच्या मेन्यूमध्ये", "मेन्यूमध्ये", "आज के मेन्यू में", "मेन्यू में", "मेनू में", "जोडा", "जोड़ो", "डालो", "घ्या"):
                cleaned = cleaned.replace(dev_word, " ")
            cleaned = normalize_command_text(cleaned).strip(" ,.-:")

            raw_parts = [part.strip(" ,.-:") for part in re.split(r",|\band\b|आणि|और", cleaned) if part.strip(" ,.-:")]
            items = []
            for part in raw_parts:
                if len(part) >= 2 and part.lower() not in _ACTION_STOP_WORDS:
                    items.append(
                        {
                            "name": part,
                            "dietary_preference": _detect_dietary(part),
                            "quantity_note": None,
                        }
                    )
            flags = [] if items else ["missing_item_name"]
            return ExtractedIntent(
                detected_action="add_menu_item",
                is_mutation=True,
                language=language,
                payload={"items": items},
                uncertainty_flags=flags,
                confidence=0.88 if items else 0.4,
            )

        # 8. Unrecognized command -> manual review proposal (never mutates live DB)
        return ExtractedIntent(
            detected_action="manual_review",
            is_mutation=True,
            language=language,
            payload={"raw_text": normalized},
            uncertainty_flags=["unrecognized_intent", "manual_review_required"],
            confidence=0.25,
        )


class GroqLLMIntentExtractor:
    """Optional Groq OpenAI-compatible LLM adapter with deterministic fallback."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "llama-3.1-8b-instant",
        fallback: LLMIntentExtractor | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._fallback = fallback or LocalMultilingualIntentExtractor()

    def extract_intent(
        self,
        *,
        command_text: str,
        source_type: str,
        context: dict[str, Any],
    ) -> ExtractedIntent:
        system_prompt = (
            "You parse Mess Owner commands in English, Hindi, or Marathi into strict JSON. "
            "Return keys: detected_action (one of set_thali_price, add_menu_item, "
            "set_thali_availability, create_coupon, set_mess_closure, query_weekly_sales, "
            "query_most_ordered_thali, manual_review), is_mutation (bool), language (en|hi|mr), "
            "payload (object), uncertainty_flags (string array), confidence (0..1)."
        )
        try:
            with httpx.Client(timeout=12.0) as client:
                response = client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json={
                        "model": self._model,
                        "temperature": 0,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {
                                "role": "user",
                                "content": json.dumps(
                                    {
                                        "source_type": source_type,
                                        "command_text": command_text,
                                        "thalis": context.get("thalis", []),
                                    },
                                    ensure_ascii=False,
                                ),
                            },
                        ],
                    },
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                return ExtractedIntent(
                    detected_action=str(parsed.get("detected_action", "manual_review")),
                    is_mutation=bool(parsed.get("is_mutation", True)),
                    language=str(parsed.get("language", detect_language(command_text))),
                    payload=dict(parsed.get("payload") or {}),
                    uncertainty_flags=[str(f) for f in (parsed.get("uncertainty_flags") or [])],
                    confidence=float(parsed.get("confidence", 0.7)),
                )
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
            logger.warning("Groq intent extraction failed, using local fallback: %s", exc)
            result = self._fallback.extract_intent(
                command_text=command_text,
                source_type=source_type,
                context=context,
            )
            flags = list(result.uncertainty_flags)
            if "llm_fallback_used" not in flags:
                flags.append("llm_fallback_used")
            return ExtractedIntent(
                detected_action=result.detected_action,
                is_mutation=result.is_mutation,
                language=result.language,
                payload=result.payload,
                uncertainty_flags=flags,
                confidence=result.confidence,
            )


def _decode_embedded_text(raw_bytes: bytes, prefix: str | None = None) -> str | None:
    if not raw_bytes:
        return None
    try:
        decoded = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return None
    stripped = decoded.strip("\x00 \r\n\t")
    if not stripped:
        return None
    if prefix and stripped.upper().startswith(prefix.upper()):
        return stripped[len(prefix) :].strip()
    printable_ratio = sum(1 for ch in stripped if ch.isprintable() or ch in "\n\r\t") / len(stripped)
    if printable_ratio >= 0.85:
        return stripped
    return None


class LocalSpeechToTextAdapter:
    """Deterministic local fallback SpeechToTextPort when Whisper is unconfigured."""

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> TranscriptionResult:
        embedded = _decode_embedded_text(audio_bytes, prefix="TRANSCRIPT:")
        if embedded:
            return TranscriptionResult(
                text=embedded,
                language=detect_language(embedded),
                confidence=0.85,
                provider="local-fallback",
                uncertainty_flags=["local_stt_fallback_used"],
            )
        return TranscriptionResult(
            text="",
            language="en",
            confidence=0.0,
            provider="local-fallback",
            uncertainty_flags=["stt_provider_not_configured", "manual_transcript_review_required"],
        )


class WhisperAPISpeechToTextAdapter:
    """HTTP adapter for Whisper-compatible transcription endpoints."""

    def __init__(
        self,
        *,
        api_url: str,
        api_key: str | None = None,
        fallback: SpeechToTextPort | None = None,
    ) -> None:
        self._api_url = api_url
        self._api_key = api_key
        self._fallback = fallback or LocalSpeechToTextAdapter()

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> TranscriptionResult:
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        files = {"file": (filename, audio_bytes, content_type or "application/octet-stream")}
        try:
            with httpx.Client(timeout=20.0) as client:
                response = client.post(
                    self._api_url,
                    headers=headers,
                    files=files,
                    data={"model": "whisper-1"},
                )
                response.raise_for_status()
                body = response.json()
                text = str(body.get("text", "")).strip()
                language = str(body.get("language") or detect_language(text))
                return TranscriptionResult(
                    text=text,
                    language=language,
                    confidence=float(body.get("confidence", 0.92)),
                    provider="whisper-api",
                    uncertainty_flags=[],
                )
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            logger.warning("Whisper API transcription failed, using local fallback: %s", exc)
            return self._fallback.transcribe(
                audio_bytes=audio_bytes,
                filename=filename,
                content_type=content_type,
            )


def _extract_pdf_text_literals(file_bytes: bytes) -> list[str]:
    text = file_bytes.decode("latin-1", errors="ignore")
    matches = re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", text)
    lines: list[str] = []
    for raw in matches:
        cleaned = raw.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\").strip()
        if cleaned:
            lines.append(cleaned)
    return lines


class LocalMenuOCRAdapter:
    """Deterministic local fallback MenuOCRPort when PaddleOCR is unconfigured."""

    def extract_menu_text(
        self,
        *,
        file_bytes: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> OCRResult:
        if filename.lower().endswith(".pdf") or (content_type and "pdf" in content_type.lower()):
            pdf_lines = _extract_pdf_text_literals(file_bytes)
            if pdf_lines:
                joined = "\n".join(pdf_lines)
                return OCRResult(
                    text=joined,
                    lines=pdf_lines,
                    language=detect_language(joined),
                    confidence=0.8,
                    provider="local-pdf-text",
                    uncertainty_flags=["local_ocr_fallback_used"],
                )

        embedded = _decode_embedded_text(file_bytes, prefix="OCR:")
        if embedded:
            lines = [ln.strip() for ln in embedded.splitlines() if ln.strip()]
            return OCRResult(
                text="\n".join(lines),
                lines=lines,
                language=detect_language(embedded),
                confidence=0.8,
                provider="local-fallback",
                uncertainty_flags=["local_ocr_fallback_used"],
            )

        return OCRResult(
            text="",
            lines=[],
            language="en",
            confidence=0.0,
            provider="local-fallback",
            uncertainty_flags=["ocr_provider_not_configured", "manual_review_required"],
        )


class PaddleOCRAPIAdapter:
    """HTTP adapter for an external PaddleOCR microservice."""

    def __init__(
        self,
        *,
        api_url: str,
        api_key: str | None = None,
        fallback: MenuOCRPort | None = None,
    ) -> None:
        self._api_url = api_url
        self._api_key = api_key
        self._fallback = fallback or LocalMenuOCRAdapter()

    def extract_menu_text(
        self,
        *,
        file_bytes: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> OCRResult:
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        files = {"file": (filename, file_bytes, content_type or "application/octet-stream")}
        try:
            with httpx.Client(timeout=20.0) as client:
                response = client.post(self._api_url, headers=headers, files=files)
                response.raise_for_status()
                body = response.json()
                raw_lines = body.get("lines")
                if isinstance(raw_lines, list):
                    lines = [str(ln).strip() for ln in raw_lines if str(ln).strip()]
                    text = "\n".join(lines)
                else:
                    text = str(body.get("text", "")).strip()
                    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                return OCRResult(
                    text=text,
                    lines=lines,
                    language=str(body.get("language") or detect_language(text)),
                    confidence=float(body.get("confidence", 0.9)),
                    provider="paddleocr-api",
                    uncertainty_flags=[],
                )
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            logger.warning("PaddleOCR API extraction failed, using local fallback: %s", exc)
            return self._fallback.extract_menu_text(
                file_bytes=file_bytes,
                filename=filename,
                content_type=content_type,
            )


def build_intent_extractor(settings: Settings) -> LLMIntentExtractor:
    local = LocalMultilingualIntentExtractor()
    if settings.groq_api_key:
        return GroqLLMIntentExtractor(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            fallback=local,
        )
    return local


def build_stt_adapter(settings: Settings) -> SpeechToTextPort:
    local = LocalSpeechToTextAdapter()
    if settings.whisper_provider and settings.whisper_api_url:
        return WhisperAPISpeechToTextAdapter(
            api_url=settings.whisper_api_url,
            api_key=settings.whisper_api_key,
            fallback=local,
        )
    return local


def build_ocr_adapter(settings: Settings) -> MenuOCRPort:
    local = LocalMenuOCRAdapter()
    if settings.ocr_provider and settings.ocr_api_url:
        return PaddleOCRAPIAdapter(
            api_url=settings.ocr_api_url,
            api_key=settings.ocr_api_key,
            fallback=local,
        )
    return local
