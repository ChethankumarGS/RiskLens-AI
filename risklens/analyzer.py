"""Document analysis: ask the client for structured findings, validate, retry, then fall back."""
from .guardrails import GuardrailError, extract_json, validate
from .llm import ExtractiveClient

PROMPT = (
    "You review financial documents. Reply with one JSON object only: "
    '{"summary": str, "risk_level": "low"|"medium"|"high", '
    '"findings": [{"issue": str, "citation": <exact sentence copied from the document>}]}. '
    "Every finding must cite a sentence that appears word for word in the document."
)


def analyze_document(text: str, client, max_retries: int = 2) -> dict:
    """Returns the validated result plus how it was produced. Never returns unvalidated model output."""
    errors = []
    for attempt in range(max_retries + 1):
        prompt = PROMPT if not errors else PROMPT + f" Previous answer was rejected: {errors[-1]}"
        try:
            out = validate(extract_json(client.complete(prompt, text)), text)
            return {**out, "source": type(client).__name__, "attempts": attempt + 1, "rejected": errors}
        except GuardrailError as e:
            errors.append(str(e))
        except Exception as e:  # network or client failure
            errors.append(f"client error: {e}")
    fallback = validate(extract_json(ExtractiveClient().complete(PROMPT, text)), text)
    return {**fallback, "source": "ExtractiveClient (fallback)", "attempts": max_retries + 1, "rejected": errors}
