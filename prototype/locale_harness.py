"""Language role packets and deterministic checks; semantic approval is separate."""
import re
from pathlib import Path
from core import read_json, save_json, sha256


def check_locales(root):
    root = Path(root)
    contract = read_json(root / "locales/contract.json")
    langs = contract["language_codes"]
    packs = {lang: read_json(root / f"locales/{lang}.json") for lang in langs}
    records = read_json(root / "reviews/translations.json")["reviews"]
    errors, pending, packets = [], [], []
    from jsonschema import Draft202012Validator, FormatChecker
    validator = Draft202012Validator(read_json(root / "schemas/translation_review.schema.json") if (root / "schemas/translation_review.schema.json").exists()
                                      else read_json(Path(__file__).parent / "schemas/translation_review.schema.json"), format_checker=FormatChecker())
    valid_records = []
    for record in records:
        failures = list(validator.iter_errors(record))
        if failures:
            errors.append("Invalid translation review record: " + failures[0].message)
        elif record["status"] == "APPROVED" and record["findings"]:
            errors.append("Approved translation review contains unresolved findings")
        else:
            valid_records.append(record)
    records = valid_records
    canonical = set(packs["en"])
    for lang, pack in packs.items():
        if set(pack) != canonical:
            errors.append(f"{lang}: missing or extra keys")
        h = sha256(root / f"locales/{lang}.json")
        for key, value in pack.items():
            if not isinstance(value, str) or not value.strip() or "\ufffd" in value:
                errors.append(f"{lang}:{key}: invalid or empty text"); continue
            limit = contract["max_message_characters"] if key in contract["message_keys"] else contract["max_label_characters"]
            if len(value) > limit:
                errors.append(f"{lang}:{key}: too long ({len(value)} > {limit})")
            expected = sorted(re.findall(r"\{([^{}]+)\}", packs["en"].get(key, "")))
            if sorted(re.findall(r"\{([^{}]+)\}", value)) != expected:
                errors.append(f"{lang}:{key}: placeholder mismatch")
            if re.search(r"<[^>]+>|https?://", value):
                errors.append(f"{lang}:{key}: UI text must not contain markup or external URLs")
        for role in ["language_reviewer", "domain_reviewer"]:
            approvals = [r for r in records if r.get("language") == lang and r.get("role") == role and r.get("content_sha256") == h
                         and r.get("status") == "APPROVED" and r.get("reviewer_id") and r.get("reviewed_at") and r.get("review_method")]
            if not approvals:
                pending.append(f"{lang}:{role}")
            packets.append({"language": lang, "role": role, "content_sha256": h,
                "text": pack, "canonical_english": packs["en"], "rules": contract["semantic_rules"],
                "critical_keys": contract["critical_keys"],
                "instructions": "Check inspection meaning and concise wording. Review suggestions versus confirmed decisions and no anomaly versus conformity. Return findings per key, suggested correction and reason. Do not approve terms outside your language/domain competence.",
                "result_contract": {"language": lang, "role": role, "content_sha256": h, "reviewer_id": "REQUIRED",
                    "reviewed_at": "ISO8601_REQUIRED", "review_method": "human_or_model_WITH_ID_AND_PROMPT_HASH",
                    "status": "CHANGES_REQUESTED_or_APPROVED", "findings": [{"key": "KEY", "severity": "blocker_or_minor", "reason": "REASON", "suggested_text": "TEXT"}]}})
    # Enforce independent review. A language's two approving roles must not be the same identity.
    for lang in langs:
        h = sha256(root / f"locales/{lang}.json")
        approved = [r for r in records if r.get("language") == lang and r.get("content_sha256") == h and r.get("status") == "APPROVED"]
        linguistic = {r.get("reviewer_id") for r in approved if r.get("role") == "language_reviewer"}
        domain = {r.get("reviewer_id") for r in approved if r.get("role") == "domain_reviewer"}
        if linguistic & domain:
            errors.append(f"{lang}: language and domain reviews must be independent")
        if lang == "vi" and not any(r.get("review_method") == "factory_native_human" and r.get("role") == "domain_reviewer" for r in approved):
            pending.append("vi:factory_native_human_confirmation")
    save_json(root / "reviews/role_packets.json", {"packets": packets, "source_policy": contract["policy"]})
    report = {"structural_checks": "PASS" if not errors else "FAIL", "errors": errors,
              "semantic_release": "APPROVED" if not errors and not pending else "PENDING_REVIEW",
              "pending_roles": pending, "scope": "Structure checked automatically. No claim of native semantic correctness."}
    save_json(root / "reviews/locale_audit.json", report)
    return report


if __name__ == "__main__":
    result = check_locales(Path(__file__).parent)
    if result["errors"]:
        raise SystemExit(1)
