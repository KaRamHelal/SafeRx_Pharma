#!/usr/bin/env python3
"""Build synthetic request/response example fixtures for every available
Enterprise operation, from shared building blocks so the envelope fields
(educational_context, source_provenance, display_obligations) stay
consistent across examples. Run with --check to verify fixtures are current.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples/enterprise"

EDUCATIONAL_CONTEXT: dict[str, Any] = {
    "classification": "pharmaceutical_education",
    "not_medical_advice": True,
    "not_dispensing_authorization": True,
    "professional_review_required": False,
    "basis": "curated_pharmaceutical_reference_data",
    "source_snapshot_id": "registry-2026-08-01",
    "generated_at": "2026-08-15T12:00:00+00:00",
    "policy_version": "2026.08.01",
    "claim_catalog_version": "2026.08.01",
    "locale": "en",
    "supported_locales": ["ar-EG", "ar", "en"],
}

SOURCE_PROVENANCE: dict[str, Any] = {
    "registry_snapshot_id": "registry-2026-08-01",
    "safety_snapshot_id": "safety-2026-08-01",
    "policy_version": "2026.08.01",
    "claim_catalog_version": "2026.08.01",
}

# As MIS builds them: must_preserve_rtl_layout is true only for an Arabic locale (ar, ar-EG,
# mixed), so it is false on these English examples.
DISPLAY_OBLIGATIONS: dict[str, Any] = {
    "must_show_educational_boundary": True,
    "must_show_professional_review_language": True,
    "must_show_source_snapshot": True,
    "must_preserve_arabic_text": True,
    "must_preserve_rtl_layout": False,
    "may_not_describe_as_medical_advice": True,
}

NOT_REQUIRED_REVIEW: dict[str, Any] = {
    "required": False,
    "status": "not_required",
    "reason_codes": [],
    "minimum_reviewer_role": "none",
    "review_deadline_policy": "not_applicable",
    "review_outcome": None,
    "reviewed_at": None,
}

# Real registry v194 products (names verbatim from the registry), so every example id resolves.
AMOXICILLIN_ID = "SRX-010-003084"
LOCALIZED_AMOXICILLIN = {"en": "AMOXYCILLIN 500MG 10 CAPS B.P.2013", "ar": "اموكسيسيلين 500 مجم 10 كبسولة"}
AMOXICILLIN_NAME_STRENGTH = {"en": "AMOXYCILLIN 500", "ar": "اموكسيسيلين 500"}
AMOXICILLIN_MANUFACTURER = {"en": "ARAB DRUG COMPANY (ADCO)", "ar": "أدكو"}
WARFARIN_ID = "SRX-010-000334"
ASPIRIN_ID = "SRX-003-000078"
ASPIRIN_NAME = {"en": "ASPIRIN PROTECT 100 MG 30 GASTRO-RESISTANT TABS.", "ar": "أسبيرين بروتكت 100 مجم 30 قرص"}
HYDROXYZINE_ID = "SRX-010-002583"
# The public prescription id format, ^RX-[0-9A-F]{12}$.
PRESCRIPTION_ID = "RX-3F9A1C2B7D4E"
LOCALIZED_ORAL = {"en": "Oral", "ar": "فموي"}
LOCALIZED_CAPSULE = {"en": "Capsule", "ar": "كبسولة"}


CAPABILITIES_RESPONSE: dict[str, Any] = {
    "auth_scheme": "api_key",
    "available_operation_ids": [
        "enterprise_capabilities",
        "enterprise_status",
        "enterprise_registry_autocomplete",
        "enterprise_registry_search",
        "enterprise_registry_resolve",
        "enterprise_registry_product_detail",
        "enterprise_registry_generic_equivalents",
        "enterprise_registry_therapeutic_peers",
        "enterprise_registry_ingredients",
        "enterprise_safety_check",
        "enterprise_safety_check_read",
        "enterprise_safety_check_batch",
        "enterprise_safety_pregnancy_lactation_peers",
        "enterprise_safety_capabilities",
        "enterprise_erx_safety_check",
        "enterprise_allergy_resolve",
        "enterprise_allergy_families",
        "enterprise_allergy_substances",
        "enterprise_ocr_prescription_create",
        "enterprise_ocr_prescription_read",
        "enterprise_ocr_prescription_events",
        "enterprise_ocr_prescription_resolve",
        "enterprise_ocr_prescription_safety",
        "enterprise_ocr_prescription_review",
        "mcp_hosted_streamable_http",
    ],
    "capability_refs": [
        {
            "capability_ref": "enterprise_metadata",
            "operation_ids": [
                "enterprise_capabilities",
                "enterprise_status",
            ],
            "status": "implemented",
        },
        {
            "capability_ref": "registry",
            "operation_ids": [
                "enterprise_registry_autocomplete",
                "enterprise_registry_search",
                "enterprise_registry_resolve",
                "enterprise_registry_product_detail",
                "enterprise_registry_generic_equivalents",
                "enterprise_registry_therapeutic_peers",
                "enterprise_registry_ingredients",
            ],
            "status": "implemented",
        },
        {
            "capability_ref": "safety",
            "operation_ids": [
                "enterprise_safety_check",
                "enterprise_safety_check_read",
                "enterprise_safety_check_batch",
                "enterprise_safety_pregnancy_lactation_peers",
                "enterprise_safety_capabilities",
                "enterprise_erx_safety_check",
            ],
            "status": "implemented",
        },
        {
            "capability_ref": "allergy",
            "operation_ids": [
                "enterprise_allergy_resolve",
                "enterprise_allergy_families",
                "enterprise_allergy_substances",
            ],
            "status": "implemented",
        },
        {
            "capability_ref": "ocr",
            "operation_ids": [
                "enterprise_ocr_prescription_create",
                "enterprise_ocr_prescription_read",
                "enterprise_ocr_prescription_events",
                "enterprise_ocr_prescription_resolve",
                "enterprise_ocr_prescription_safety",
                "enterprise_ocr_prescription_review",
            ],
            "status": "implemented",
        },
        {
            "capability_ref": "mcp",
            "operation_ids": [
                "mcp_hosted_streamable_http",
            ],
            "status": "implemented",
        },
    ],
    "degraded": False,
    "dependency_status": [
        {
            "capability_ref": "enterprise_metadata",
            "reason_code": None,
            "safe_to_retry": False,
            "status": "implemented",
        },
        {
            "capability_ref": "registry",
            "reason_code": None,
            "safe_to_retry": False,
            "status": "implemented",
        },
        {
            "capability_ref": "safety",
            "reason_code": None,
            "safe_to_retry": False,
            "status": "implemented",
        },
        {
            "capability_ref": "allergy",
            "reason_code": None,
            "safe_to_retry": False,
            "status": "implemented",
        },
        {
            "capability_ref": "ocr",
            "reason_code": None,
            "safe_to_retry": False,
            "status": "implemented",
        },
        {
            "capability_ref": "mcp",
            "reason_code": None,
            "safe_to_retry": False,
            "status": "implemented",
        },
    ],
    "generated_at_utc": "2026-10-21T01:20:22.048885+00:00",
    "metadata_kind": "capabilities",
    "operations": [
        {
            "capability_ref": "enterprise_metadata",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": False,
                "educational_context_required": False,
                "review_state_required": False,
                "source_provenance_required": False,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_capabilities",
            "path": "/api/enterprise/v1/capabilities",
        },
        {
            "capability_ref": "enterprise_metadata",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": False,
                "educational_context_required": False,
                "review_state_required": False,
                "source_provenance_required": False,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_status",
            "path": "/api/enterprise/v1/status",
        },
        {
            "capability_ref": "registry",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": False,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_registry_autocomplete",
            "path": "/api/enterprise/v1/registry/suggest",
        },
        {
            "capability_ref": "registry",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": False,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_registry_search",
            "path": "/api/enterprise/v1/registry/search",
        },
        {
            "capability_ref": "registry",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "POST",
            "operation_id": "enterprise_registry_resolve",
            "path": "/api/enterprise/v1/registry/resolve",
        },
        {
            "capability_ref": "registry",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": False,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_registry_product_detail",
            "path": "/api/enterprise/v1/registry/products/{sfrx_id}",
        },
        {
            "capability_ref": "registry",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": False,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_registry_generic_equivalents",
            "path": "/api/enterprise/v1/registry/products/{sfrx_id}/generic-equivalents",
        },
        {
            "capability_ref": "registry",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": False,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_registry_therapeutic_peers",
            "path": "/api/enterprise/v1/registry/products/{sfrx_id}/therapeutic-peers",
        },
        {
            "capability_ref": "registry",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": False,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_registry_ingredients",
            "path": "/api/enterprise/v1/registry/ingredients",
        },
        {
            "capability_ref": "safety",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": True,
            "method": "POST",
            "operation_id": "enterprise_safety_check",
            "path": "/api/enterprise/v1/safety/checks",
        },
        {
            "capability_ref": "safety",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_safety_check_read",
            "path": "/api/enterprise/v1/safety/checks/{check_id}",
        },
        {
            "capability_ref": "safety",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": True,
            "method": "POST",
            "operation_id": "enterprise_safety_check_batch",
            "path": "/api/enterprise/v1/safety/check-batches",
        },
        {
            "capability_ref": "safety",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": True,
            "method": "POST",
            "operation_id": "enterprise_safety_pregnancy_lactation_peers",
            "path": "/api/enterprise/v1/safety/pregnancy-lactation/peers",
        },
        {
            "capability_ref": "safety",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_safety_capabilities",
            "path": "/api/enterprise/v1/safety/capabilities",
        },
        {
            "capability_ref": "safety",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": True,
            "method": "POST",
            "operation_id": "enterprise_erx_safety_check",
            "path": "/api/enterprise/v1/erx/safety-checks",
        },
        {
            "capability_ref": "allergy",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "POST",
            "operation_id": "enterprise_allergy_resolve",
            "path": "/api/enterprise/v1/allergies/resolve",
        },
        {
            "capability_ref": "allergy",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_allergy_families",
            "path": "/api/enterprise/v1/allergies/families",
        },
        {
            "capability_ref": "allergy",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_allergy_substances",
            "path": "/api/enterprise/v1/allergies/substances",
        },
        {
            "capability_ref": "ocr",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": True,
            "method": "POST",
            "operation_id": "enterprise_ocr_prescription_create",
            "path": "/api/enterprise/v1/ocr/prescriptions",
        },
        {
            "capability_ref": "ocr",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_ocr_prescription_read",
            "path": "/api/enterprise/v1/ocr/prescriptions/{prescription_id}",
        },
        {
            "capability_ref": "ocr",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "GET",
            "operation_id": "enterprise_ocr_prescription_events",
            "path": "/api/enterprise/v1/ocr/prescriptions/{prescription_id}/events",
        },
        {
            "capability_ref": "ocr",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "POST",
            "operation_id": "enterprise_ocr_prescription_resolve",
            "path": "/api/enterprise/v1/ocr/prescriptions/{prescription_id}/medications/resolve",
        },
        {
            "capability_ref": "ocr",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "POST",
            "operation_id": "enterprise_ocr_prescription_safety",
            "path": "/api/enterprise/v1/ocr/prescriptions/{prescription_id}/safety-checks",
        },
        {
            "capability_ref": "ocr",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": True,
                "educational_context_required": True,
                "review_state_required": True,
                "source_provenance_required": True,
            },
            "idempotency_required": False,
            "method": "POST",
            "operation_id": "enterprise_ocr_prescription_review",
            "path": "/api/enterprise/v1/ocr/prescriptions/{prescription_id}/review",
        },
        {
            "capability_ref": "mcp",
            "dependency_status": "implemented",
            "display_obligations": {
                "bilingual_required": False,
                "educational_context_required": False,
                "review_state_required": False,
                "source_provenance_required": False,
            },
            "idempotency_required": False,
            "method": "POST",
            "operation_id": "mcp_hosted_streamable_http",
            "path": "/api/enterprise-mcp/v1/mcp",
        },
    ],
    "quota_classes": [
        "autocomplete",
        "drug_lookups",
        "mcp_calls",
        "ocr_prescriptions",
        "safety_boards",
    ],
    "request_id": "req_example_0001",
    "trace_id": "trc_example_0001",
}

STATUS_RESPONSE: dict[str, Any] = {
    **copy.deepcopy(CAPABILITIES_RESPONSE),
    "generated_at_utc": "2026-10-21T01:20:52.059142+00:00",
    "metadata_kind": "status",
}


def envelope(**overrides: Any) -> dict[str, Any]:
    base = {
        "request_id": "req_example_0001",
        "schema_version": "1.0.0",
        "locale": "en",
        "educational_context": EDUCATIONAL_CONTEXT,
        "source_provenance": SOURCE_PROVENANCE,
    }
    base.update(overrides)
    return base


def build() -> dict[str, dict[str, Any]]:
    examples: dict[str, dict[str, Any]] = {}

    examples["enterprise_registry_resolve"] = {
        "request": {
            "body": {
                "locale": "en",
                "medications": [{"client_medication_id": "line-1", "input_text": "amoxicillin 500mg"}],
            },
        },
        "response": {
            **envelope(),
            "display_obligations": DISPLAY_OBLIGATIONS,
            "items": [
                {
                    "request_id": "req_example_0001",
                    "result_id": "res_example_0001",
                    # 3.7.0: the entry's own client_medication_id, echoed (null when none was sent).
                    "client_medication_id": "line-1",
                    "schema_version": "1.0.0",
                    "surface": "enterprise_api",
                    "locale": "en",
                    "educational_context": EDUCATIONAL_CONTEXT,
                    "source_provenance": SOURCE_PROVENANCE,
                    "query": {"raw_text": "amoxicillin 500mg", "locale_hint": None},
                    "candidates": [
                        {
                            "candidate_id": "cand_example_0001",
                            "sfrx_id": AMOXICILLIN_ID,
                            "registry_concept_id": None,
                            "confidence": 0.97,
                            "display_name": LOCALIZED_AMOXICILLIN,
                            "normalized_name": {"en": "amoxycillin 500 capsule", "ar": "اموكسيسيلين 500 كبسولة"},
                            "strength": "500mg",
                            # 3.6.0: the registry tier (pharma | semi | non_pharma).
                            "product_tier": "pharma",
                            "dosage_form": LOCALIZED_CAPSULE,
                            "route": LOCALIZED_ORAL,
                            "manufacturer": AMOXICILLIN_MANUFACTURER,
                            "ingredient_names": [{"en": "Amoxicillin", "ar": "أموكسيسيلين"}],
                            "match_reasons": [
                                {"en": "Generic name matched", "ar": "تطابق الاسم العلمي"},
                                {"en": "Strength matched", "ar": "تطابق التركيز"},
                            ],
                            # 3.1.0: the same product in other pack sizes is one medicine,
                            # published beside the selection as objects with a reason.
                            "equivalent_candidates": [
                                {
                                    "sfrx_id": "SRX-010-004743",
                                    "registry_concept_id": None,
                                    "display_name": {
                                        "en": "AMOXYCILLIN 500MG 12 CAPS B.P.2013",
                                        "ar": "اموكسيسللين 500مجم 12 كبسول",
                                    },
                                    "equivalence_reason": {
                                        "en": "The same product in another pack size",
                                        "ar": "المنتج نفسه بحجم عبوة آخر",
                                    },
                                }
                            ],
                            "review": NOT_REQUIRED_REVIEW,
                            "source_provenance": SOURCE_PROVENANCE,
                        },
                    ],
                    # selected_candidate_id is the candidate_id of the selected candidate.
                    "selected_candidate_id": "cand_example_0001",
                    # 3.2.0: how the selection was made (shape captured from production).
                    "match": {
                        "basis": "exact_product",
                        "evidence": {
                            "name": "exact",
                            "strength": "matched",
                            "strength_unit_inferred": None,
                            "form": "inferred",
                            "route": "inferred",
                            "salt": "absent",
                            "release": "inferred",
                        },
                    },
                    "review": NOT_REQUIRED_REVIEW,
                    "limitations": [],
                    "display_obligations": DISPLAY_OBLIGATIONS,
                }
            ],
        },
    }

    examples["enterprise_registry_search"] = {
        "request": {"query_params": {"q": "amoxicillin", "locale": "en", "limit": 10}},
        "response": {
            **envelope(),
            "items": [
                {
                    "sfrx_id": AMOXICILLIN_ID,
                    "tradename": LOCALIZED_AMOXICILLIN,
                    "generic": {"en": "Amoxicillin", "ar": "أموكسيسيلين"},
                    "manufacturer": AMOXICILLIN_MANUFACTURER,
                    "match_reason": {"en": "Prefix match", "ar": "تطابق بداية الاسم"},
                    "name_strength": AMOXICILLIN_NAME_STRENGTH,
                    "product_tier": "pharma",
                    "strength": "500mg",
                    "route": LOCALIZED_ORAL,
                    "dosage_form": LOCALIZED_CAPSULE,
                    "score": 102,
                }
            ],
            "pagination": {"limit": 10, "cursor": None, "next_cursor": None, "has_more": False},
            "display_obligations": DISPLAY_OBLIGATIONS,
        },
    }

    examples["enterprise_registry_autocomplete"] = {
        "request": {"query_params": {"q": "amox", "locale": "en", "limit": 5}},
        "response": {
            **envelope(),
            "items": [
                {
                    "sfrx_id": AMOXICILLIN_ID,
                    "tradename": LOCALIZED_AMOXICILLIN,
                    "dosage_form": LOCALIZED_CAPSULE,
                    "route": LOCALIZED_ORAL,
                    "product_tier": "pharma",
                    "name_strength": AMOXICILLIN_NAME_STRENGTH,
                    "match_reason": {"en": "Trade name prefix match", "ar": "تطابق بداية الاسم التجاري"},
                    "match": {"score": 102, "type": "prefix"},
                    "score": 102,
                }
            ],
            "display_obligations": DISPLAY_OBLIGATIONS,
        },
    }

    examples["enterprise_registry_product_detail"] = {
        "request": {"path_params": {"sfrx_id": AMOXICILLIN_ID}},
        "response": {
            **envelope(),
            "display_obligations": DISPLAY_OBLIGATIONS,
            "sfrx_id": AMOXICILLIN_ID,
            "parent_sfrx_id": None,
            "product_tier": "pharma",
            "tradename": LOCALIZED_AMOXICILLIN,
            "primary_name": None,
            "generic": {"en": "Amoxicillin", "ar": "أموكسيسيلين"},
            "strength": "500mg",
            "dosage_form": LOCALIZED_CAPSULE,
            "route": LOCALIZED_ORAL,
            "manufacturer": None,
            "supplier": None,
            "package": {"en": "10 CAPSULES", "ar": "10 كبسولات"},
            "barcode": None,
            "category_trail": [
                {"level": "class", "label": {"en": "Antibiotics", "ar": "المضادات الحيوية"}},
            ],
            "clinical_uses": {"en": "Bacterial infections", "ar": "الالتهابات البكتيرية"},
            "pharmacology": {"details": None},
            "prose_details": {"description": None, "ingredients": None, "dosing": None},
            "warnings": {"requires_professional_review": False},
            "domain_availability": {
                "ddi": "available", "pllr": "available", "food_interactions": "available",
                "meal_timing": "available", "allergy": "available", "clinical_dose": "available",
            },
        },
    }

    # 3.5.0 (2026-12-10): two separate lists for one product. Generic equivalents (T0 same
    # strength, T1 another strength: not interchangeable without a prescriber's dose review)
    # and therapeutic peers (T2 same subgroup, T3 same wider class), which are never
    # equivalents and carry no equivalence_rationale. Rationales are the MIS strings.
    def alternative(sfrx_id: str, tradename: dict[str, str], name_strength: dict[str, str], generic: dict[str, str],
                    strength: str, form: dict[str, str], in_stock: bool, tier: str,
                    rationale: dict[str, str] | None) -> dict[str, Any]:
        item = {
            "sfrx_id": sfrx_id, "tradename": tradename, "name_strength": name_strength, "generic": generic,
            "strength": strength, "dosage_form": form, "route": LOCALIZED_ORAL, "manufacturer": None,
            "in_stock": in_stock, "product_tier": "pharma", "tier": tier,
            "match_reason": "same_generic_component" if tier in ("T0", "T1") else "same_therapeutic_class",
        }
        if tier in ("T0", "T1"):
            item["equivalence_rationale"] = rationale
        return item

    amoxicillin = {"en": "Amoxicillin", "ar": "أموكسيسيلين"}
    examples["enterprise_registry_generic_equivalents"] = {
        "request": {"path_params": {"sfrx_id": AMOXICILLIN_ID}, "query_params": {"limit": 10}},
        "response": {
            **envelope(),
            "display_obligations": DISPLAY_OBLIGATIONS,
            "equivalent_source": "registry_generic_component",
            "items": [
                alternative("SRX-010-004749", {"en": "E-MOX 500 MG 16 CAPS.", "ar": "إيموكس 500 مجم 16 كبسولة"},
                            {"en": "E-MOX 500", "ar": "إيموكس 500"}, amoxicillin, "500 MG", LOCALIZED_CAPSULE, True, "T0",
                            {"en": "Shares the same generic component and dosage form.",
                             "ar": "يشترك في نفس المكون الفعال وشكل الجرعة."}),
                alternative("SRX-010-003715", {"en": "E-MOX 250MG/5ML SUSP. 80ML", "ar": "إيموكس 250 مجم / 5 مل مسحوق لعمل معلق فموي 80 مل"},
                            {"en": "E-MOX 250", "ar": "إيموكس 250"}, amoxicillin, "250 MG/5 ML",
                            {"en": "Oral Suspension", "ar": "شراب معلق"}, True, "T1",
                            {"en": "Shares the same generic component in another dosage form.",
                             "ar": "يشترك في نفس المكون الفعال بشكل جرعة آخر."}),
            ],
            "pagination": {"limit": 10, "cursor": None, "next_cursor": None, "has_more": False},
        },
    }

    examples["enterprise_registry_therapeutic_peers"] = {
        "request": {"path_params": {"sfrx_id": AMOXICILLIN_ID}, "query_params": {"limit": 10}},
        "response": {
            **envelope(),
            "display_obligations": DISPLAY_OBLIGATIONS,
            "status": "available",
            "peer_source": "registry_medication_grouping",
            "items": [
                alternative("SRX-010-004739", {"en": "EPICOCILLIN 500MG 16 CAPS.", "ar": "إبيكوسيللين 500 مجم 16 كبسولة"},
                            {"en": "EPICOCILLIN 500", "ar": "إبيكوسيللين 500"}, {"en": "Ampicillin", "ar": "أمبيسيلين"},
                            "500 MG", LOCALIZED_CAPSULE, True, "T2", None),
                alternative("SRX-001-000168", {"en": "OSPEN 1.0 MIU 12 F.C.TABS.", "ar": "اوسبين 1مليون وحدة 12 قرص"},
                            {"en": "OSPEN 1.0 MIU", "ar": "اوسبين 1.0 مليون وحدة دولية"},
                            {"en": "Phenoxymethylpenicillin", "ar": "فينوكسي ميثيل بنسلين"},
                            "1.0 MIU", {"en": "Oral Tablet", "ar": "أقراص"}, False, "T3", None),
            ],
            "pagination": {"limit": 10, "cursor": None, "next_cursor": None, "has_more": False},
        },
    }

    examples["enterprise_registry_ingredients"] = {
        "request": {"query_params": {"q": "amoxicillin", "locale": "en"}},
        "response": {
            **envelope(),
            "display_obligations": DISPLAY_OBLIGATIONS,
            "items": [
                {
                    "ingredient_id": "ING-000123",
                    "ingredient_type": "active",
                    "display_name": {"en": "Amoxicillin", "ar": "أموكسيسيلين"},
                    "linked_product_count": 5,
                    "linked_sfrx_ids": [AMOXICILLIN_ID],
                }
            ],
            "pagination": {"limit": 10, "cursor": None, "next_cursor": None, "has_more": False},
        },
    }

    examples["enterprise_safety_capabilities"] = {
        "request": {},
        "response": {
            "request_id": "req_example_0001",
            "schema_version": "1.0.0",
            "domains": {
                "ddi": {"available": True, "status": "active"},
                "pllr": {"available": True, "status": "active"},
                "food_interactions": {"available": True, "status": "active"},
                "meal_timing": {"available": True, "status": "active"},
                "allergy": {"available": True, "status": "active"},
                "clinical_dose": {"available": True, "status": "active"},
            },
            "available": True,
            "status": "ready",
            "safety_snapshot_id": "safety-2026-08-01",
            "registry_snapshot_id": "registry-2026-08-01",
        },
    }

    # Metadata discovery responses (synthetic identifiers).
    examples["enterprise_capabilities"] = {"request": {}, "response": CAPABILITIES_RESPONSE}
    examples["enterprise_status"] = {"request": {}, "response": STATUS_RESPONSE}

    # 3.0.0 (2026-10-26): the v2 result (schema_version 2), real registry product ids.
    # Warfarin + aspirin is Major in safety-ddi-2026-10-26. The finding title is SafeRx-authored
    # example wording; the Arabic severity label is contracts/severity-mapping.yaml's (ddi 3).
    def v2_result(check_id: str, medications: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "schema_version": 2,
            "check_id": check_id,
            "request_id": "req_example_0002",
            "created_at": "2026-10-26T12:00:00+00:00",
            "outcome": {"highest_severity": "high", "action": "urgent_review", "finding_count": 1,
                        "alert_count": 1, "blocked": False},
            "release": {"safety_snapshot_id": "safety-2026-10-26", "registry_snapshot_id": "registry-2026-10-26"},
            "medications": medications,
            "domains": [{
                "domain": "ddi", "name": {"en": "Drug interactions", "ar": "التداخلات الدوائية"},
                "status": "evaluated", "finding_count": 1, "reason": None, "missing_context": [],
                "release_id": "safety-ddi-2026-10-26",
            }],
            "findings": [{
                "finding_id": f"ddi_{WARFARIN_ID}_{ASPIRIN_ID}",
                "domain": "ddi",
                "kind": "alert",
                "severity": "high",
                "action": "urgent_review",
                "title": {"en": "Taking aspirin with warfarin increases the risk of bleeding.",
                          "ar": "تناول الأسبرين مع الوارفارين يزيد خطر النزيف."},
                "explanation": None,
                "recommendation": {"en": "Monitor INR/PT. Watch for signs of bleeding (bruising, blood in urine/stool).",
                                   "ar": "راقب INR/PT. انتبه لعلامات النزيف (كدمات، دم في البول/البراز)."},
                "medication_refs": [medications[0]["ref"], medications[1]["ref"]],
                "subjects": [],
                "evidence": {
                    "grade": "curated_reference",
                    "source": {"en": "DDI release", "ar": "إصدار تداخلات الأدوية"},
                    "source_rating": {"value": 3, "label": {"en": "Major", "ar": "شديد"}},
                },
                "confidence": 0.8,
                "based_on_context": [],
                "review_required": True,
                "route_context": {
                    "product_routes": [
                        {"medication_ref": medications[0]["ref"], "route": "oral", "absorption": "systemic"},
                        {"medication_ref": medications[1]["ref"], "route": "oral", "absorption": "systemic"},
                    ],
                    "database_route_relevance": "systemic",
                    "database_adjustment": 0,
                    "base_severity": "high",
                    "has_local_product": False,
                    "note": None,
                },
            }],
            "review": {
                "required": True,
                "reasons": [{"code": "severe_or_uncertain_signal", "message": {
                    "en": "A finding of moderate or higher severity, or with uncertain evidence, needs professional review.",
                    "ar": "نتيجة بشدة متوسطة أو أعلى، أو بدليل غير مؤكد، تحتاج مراجعة مهنية."}}],
                "minimum_reviewer_role": "qualified_professional",
            },
            "patient_context": {"status": "none", "applied_fields": []},
            # 3.5.0: optional; outside outcome, blocked, findings and review.
            "duplicate_therapy": {
                "duplicate_scope": "generic_duplicates",
                "unevaluated_products": [],
                "status": "evaluated",
                "findings": [],
                "provenance": {"registry_snapshot_id": "registry-2026-10-26",
                               "policy_version": "saferx.medication_grouping.v1:1"},
            },
            "disclaimer": {
                "en": "Educational pharmaceutical information for qualified professionals. It is not medical advice or a dispensing authorization; review before relying on it.",
                "ar": "معلومات دوائية تعليمية للمختصين المؤهلين. ليست نصيحة طبية ولا تفويضًا بصرف الدواء؛ راجعها قبل الاعتماد عليها.",
            },
        }

    # As production returns them (live 2026-10-26): the generic is bilingual.
    V2_GENERICS = {
        "WARFARIN": {"en": "WARFARIN", "ar": "وارفارين"},
        "ACETYLSALICYLIC ACID": {"en": "ACETYLSALICYLIC ACID", "ar": "حمض أسيتيل الساليسيليك"},
    }

    def v2_medication(ref: str, role: str, given: str, sfrx_id: str, name_en: str, name_ar: str,
                      generic: str, strength: str, selection: str) -> dict[str, Any]:
        return {
            "ref": ref, "role": role, "input": given, "status": "resolved", "selection": selection,
            "product": {"sfrx_id": sfrx_id, "name": {"en": name_en, "ar": name_ar}, "generic": V2_GENERICS[generic],
                        "strength": strength, "form": {"en": "Oral Tablet", "ar": "أقراص"}, "product_tier": "pharma"},
        }

    # 3.6.0 (2026-12-10): a resolved line whose product is not a plain medicine names it in
    # `reason`. non_pharma (cosmetic, device or food product) is left out of every domain and adds
    # the review reason non_pharma_product; semi (herbal, vitamin, supplement) stays in the check.
    TIER_NOTICES = {
        "non_pharma": ("Identified as {label}, a non-pharmaceutical product (cosmetic, device or food product); it is not part of the safety check.",
                       "تم التعرف عليه على أنه {label}، وهو منتج غير دوائي (مستحضر تجميل أو جهاز أو منتج غذائي)؛ وهو ليس جزءًا من فحص السلامة."),
        "semi": ("Identified as {label}, a herbal, vitamin or supplement product; included in the safety check.",
                 "تم التعرف عليه على أنه {label}، وهو منتج عشبي أو فيتامين أو مكمل غذائي؛ وهو مشمول في فحص السلامة."),
    }

    def tiered_medication(ref: str, given: str, sfrx_id: str, name: dict[str, str], generic: dict[str, str] | None,
                          strength: str | None, form: dict[str, str], tier: str) -> dict[str, Any]:
        en, ar = TIER_NOTICES[tier]
        return {
            "ref": ref, "role": "new", "input": given, "status": "resolved", "selection": "exact",
            "product": {"sfrx_id": sfrx_id, "name": name, "generic": generic, "strength": strength, "form": form,
                        "product_tier": tier},
            "reason": {"en": en.format(label=name["en"]), "ar": ar.format(label=name["ar"])},
        }

    examples["enterprise_safety_check"] = {
        "request": {
            "body": {
                "locale": "en",
                "medications": [
                    {"client_medication_id": "rx-line-1", "input_text": "Warfarin 5 mg tablet", "role": "target_medication"},
                    {"client_medication_id": "current-1", "sfrx_id": ASPIRIN_ID, "role": "current_medication"},
                    {"client_medication_id": "rx-line-2", "input_text": "Dermedic Hydrain3 cleansing gel 200 ml", "role": "target_medication"},
                    {"client_medication_id": "rx-line-3", "input_text": "Nature's Way vitamin D3 2000 IU", "role": "target_medication"},
                ],
                "requested_domains": ["ddi"],
                "idempotency_key": "example-safety-check-0001",
            },
            "headers": {"Idempotency-Key": "example-safety-check-0001"},
        },
        "response": v2_result("chk_0f1e2d3c4b5a69788796a5b4c3d2e1f0", [
            v2_medication("rx-line-1", "new", "Warfarin 5 mg tablet", WARFARIN_ID, "MAREVAN 5 MG 102 TABS.",
                          "ماريفان 5 مجم 102 قرص", "WARFARIN", "5 MG", "exact"),
            v2_medication("current-1", "current", ASPIRIN_ID, ASPIRIN_ID, ASPIRIN_NAME["en"],
                          ASPIRIN_NAME["ar"], "ACETYLSALICYLIC ACID", "100 MG", "by_id"),
            tiered_medication("rx-line-2", "Dermedic Hydrain3 cleansing gel 200 ml", "SRX-N-008-005063",
                              {"en": "Dermedic Hydrain3 Hialuro Creamy Cleansing Gel 200 ml",
                               "ar": "ديرميديك هايدرين 3 هيالورو غسول جل كريمي 200 مل"}, None, None,
                              {"en": "Topical Gel", "ar": "جيل"}, "non_pharma"),
            tiered_medication("rx-line-3", "Nature's Way vitamin D3 2000 IU", "SRX-S-010-001679",
                              {"en": "NATURE'S WAY VITAMIN D3 120 SOFTGELS", "ar": "ناتشرز واي فيتامين د3 120 كبسولة جيلاتينية رخوة"},
                              {"en": "CHOLECALCIFEROL", "ar": "فيتامين د3"}, "2000 IU", LOCALIZED_CAPSULE, "semi"),
        ]),
    }
    # The non_pharma line adds its review reason; the semi line adds none.
    examples["enterprise_safety_check"]["response"]["review"]["reasons"].append({"code": "non_pharma_product", "message": {
        "en": "A product identified as non-pharmaceutical (cosmetic, device or food product) is not part of the safety check.",
        "ar": "منتج تم التعرف عليه على أنه غير دوائي (مستحضر تجميل أو جهاز أو منتج غذائي) ليس جزءًا من فحص السلامة."}})

    # eRx (2.0.5; v2 result in 3.0.0): lines plus current medications mapped onto the safety
    # check; each medication is named by the caller's line_ref / medication_ref, plus the echo.
    erx_response = v2_result("chk_a1b2c3d4e5f60718293a4b5c6d7e8f90", [
        v2_medication("1", "new", "Warfarin", WARFARIN_ID, "MAREVAN 5 MG 102 TABS.", "ماريفان 5 مجم 102 قرص",
                      "WARFARIN", "5 MG", "exact"),
        v2_medication("home-1", "current", "Aspirin", ASPIRIN_ID, ASPIRIN_NAME["en"],
                      ASPIRIN_NAME["ar"], "ACETYLSALICYLIC ACID", "100 MG", "default_variant"),
    ])
    erx_response["review"]["reasons"].append({"code": "default_variant_selected", "message": {
        "en": "A medicine named in several variants was evaluated as its default product; confirm the product.",
        "ar": "تم تقييم دواء له عدة أشكال على أنه المنتج الافتراضي؛ تأكد من المنتج."}})
    erx_response["erx"] = {
        "prescription_ref": "RX-7781",
        "lines": [{"line_ref": "1", "medication_ref": "1", "sfrx_id": WARFARIN_ID, "status": "resolved",
                   "frequency_text": "once daily", "duration_text": "30 days"}],
    }
    examples["enterprise_erx_safety_check"] = {
        "request": {
            "body": {
                "locale": "en",
                "requested_domains": ["ddi"],
                "idempotency_key": "RX-7781-v1",
                "erx_payload": {
                    "prescription_ref": "RX-7781",
                    "lines": [
                        {
                            "line_ref": "1",
                            "input_text": "Warfarin",
                            "dose_text": "5 mg",
                            "route": "oral",
                            "dosage_form": "tablet",
                            "frequency_text": "once daily",
                            "duration_text": "30 days",
                        }
                    ],
                    "current_medications": [{"medication_ref": "home-1", "input_text": "Aspirin"}],
                },
            },
            "headers": {"Idempotency-Key": "RX-7781-v1"},
        },
        "response": erx_response,
    }

    examples["enterprise_ocr_prescription_create"] = {
        "request": {
            "multipart_fields": {
                "file": {"filename": "prescription.jpg", "content_type": "image/jpeg", "note": "binary image bytes"},
                "pipeline_profile": "auto",
                "include_ddi": True,
                "include_allergy": True,
            },
            "headers": {"Idempotency-Key": "example-ocr-create-0001"},
        },
        "response": {
            "request_id": "req_example_0001",
            "prescription_id": PRESCRIPTION_ID,
            "status": "accepted",
            "educational_context": EDUCATIONAL_CONTEXT,
            "source_provenance": SOURCE_PROVENANCE,
            "review": NOT_REQUIRED_REVIEW,
        },
    }

    # ── 3.1.0 (2026-10-28): a prescription read awaiting review, then completed by review ──
    # Line 1 is read with certainty (both reads agree): selected, no review; one of several
    # brands of the same clinical identity was chosen (informational only). Line 2's two reads
    # disagree on the name and touch a known look-alike pair: nothing selected, a person
    # chooses. winner.confidence is reading certainty; final_score is the registry match.
    pending_review = {
        "required": True,
        "status": "pending",
        "reason_codes": ["ocr_candidate_review_required"],
        "minimum_reviewer_role": "trained_operator",
        "review_deadline_policy": "before_relying_on_output",
        "reviewed_at": None,
    }
    hydroxyzine = {"en": "ATARAX 25 MG 25 TABS.", "ar": "أتراكس 25 MG قرص"}
    hydralazine = {"en": "APRESOLINE 25MG 84 TAB", "ar": "ابريزولين 25 مجم 84 قرص"}
    prescription_result = {
        "request_id": "req_example_0001",
        "prescription_id": PRESCRIPTION_ID,
        "workflow_id": "wf_example_0001",
        "status": "awaiting_review",
        "pipeline_profile": "auto",
        "reason_code": None,
        "created_at": "2026-10-28T12:00:00+00:00",
        "updated_at": "2026-10-28T12:00:09+00:00",
        "transitions": [
            {
                "event_type": "ocr.pipeline.completed",
                "from_state": "ocr_running",
                "to_state": "resolving_medications",
                "reason_code": None,
                "payload": {},
                "occurred_at": "2026-10-28T12:00:08+00:00",
            },
            {
                "event_type": "prescription.medications.resolved",
                "from_state": "resolving_medications",
                "to_state": "awaiting_review",
                "reason_code": None,
                "payload": {},
                "occurred_at": "2026-10-28T12:00:09+00:00",
            },
        ],
        "locale": "en",
        "educational_context": EDUCATIONAL_CONTEXT,
        "source_provenance": SOURCE_PROVENANCE,
        "review": pending_review,
        "document_context": {
            "document_type": "prescription",
            "is_prescription": True,
            "medications_present": True,
            "medication_section": "body",
        },
        "candidate_medications": [
            {
                "line_id": "line_0001",
                "position": 0,
                "raw_span": "Amoxicillin 500mg cap",
                "winner": {
                    "sfrx_id": AMOXICILLIN_ID,
                    "display_name": LOCALIZED_AMOXICILLIN,
                    "generic": {"en": "Amoxicillin", "ar": "أموكسيسيلين"},
                    "final_score": 0.97,
                    "confidence": 1.0,
                    "review_state": "resolved",
                },
                "ocr_candidates": [
                    {"rank": 1, "recognized_text": "Amoxicillin 500 mg", "locale": "en", "confidence": 1.0, "agreeing_reads": 2}
                ],
                "alternatives": [
                    {
                        "rank": 1,
                        "sfrx_id": "SRX-010-004744",
                        "display_name": {"en": "AMOXIL 500MG 12 CAPS.", "ar": "اموكسيل 500 مجم 12 كبسولات"},
                        "generic": {"en": "Amoxicillin", "ar": "أموكسيسيلين"},
                        "final_score": 0.95,
                        "selection_reason": "same_ingredient_names",
                    }
                ],
                "review_required": False,
                "review_state": "resolved",
                "review_reason_codes": [],
                "informational_reason_codes": ["equivalent_product_selected"],
                "correction_anchor_id": None,
                # 3.3.0: both reads agreed on every field; one of several brands of a certain
                # clinical identity was chosen.
                "certainty": {
                    "reading": {"value": 1.0, "fields": {"name": 1.0, "dose": 1.0, "unit": 1.0}, "reads": 2},
                    "match": {
                        "basis": "equivalent_product",
                        "evidence": {"name": "exact", "strength": "matched", "strength_unit_inferred": None,
                                     "form": "matched", "route": "inferred", "salt": "absent", "release": "absent"},
                    },
                },
            },
            {
                "line_id": "line_0002",
                "position": 1,
                "raw_span": "Hydroxyzine 25mg tab",
                "winner": None,
                "ocr_candidates": [
                    {"rank": 1, "recognized_text": "Hydroxyzine 25 mg", "locale": "en", "confidence": 0.73, "agreeing_reads": 1},
                    {"rank": 2, "recognized_text": "Hydralazine 25 mg", "locale": "en", "confidence": 0.73, "agreeing_reads": 1},
                ],
                "alternatives": [
                    {
                        "rank": 1,
                        "sfrx_id": HYDROXYZINE_ID,
                        "display_name": hydroxyzine,
                        "generic": {"en": "Hydroxyzine", "ar": "هيدروكسيزين"},
                        "final_score": 0.92,
                        "selection_reason": "ocr_alternative_match",
                    },
                    {
                        "rank": 2,
                        "sfrx_id": "SRX-012-000359",
                        "display_name": hydralazine,
                        "generic": {"en": "Hydralazine", "ar": "هيدرالازين"},
                        "final_score": 0.88,
                        "selection_reason": "ocr_alternative_match",
                    },
                ],
                "review_required": True,
                "review_state": "pending",
                "review_reason_codes": ["lookalike_risk", "ocr_reading_uncertain"],
                "informational_reason_codes": [],
                "correction_anchor_id": None,
                # 3.3.0: the reads disagree on the name only; nothing was selected.
                "certainty": {
                    "reading": {"value": 0.73, "fields": {"name": 0.73, "dose": 1.0, "unit": 1.0}, "reads": 2},
                    "match": {"basis": "offered_only", "evidence": None},
                },
            },
        ],
        "display_obligations": DISPLAY_OBLIGATIONS,
    }

    examples["enterprise_ocr_prescription_read"] = {
        "request": {"path_params": {"prescription_id": PRESCRIPTION_ID}},
        "response": prescription_result,
    }

    # Resolution and the safety check run inside the workflow; these two operations report
    # the same durable state.
    examples["enterprise_ocr_prescription_resolve"] = {
        "request": {"path_params": {"prescription_id": PRESCRIPTION_ID}, "body": {}},
        "response": json.loads(json.dumps(prescription_result)),
    }
    examples["enterprise_ocr_prescription_safety"] = {
        "request": {"path_params": {"prescription_id": PRESCRIPTION_ID}, "body": {}},
        "response": json.loads(json.dumps(prescription_result)),
    }

    # The reviewer chooses hydroxyzine for line 2; no line still needs a person, so the review
    # completes: the safety check runs over both lines and the prescription is completed.
    reviewed_result = json.loads(json.dumps(prescription_result))
    reviewed_result["status"] = "completed"
    reviewed_result["updated_at"] = "2026-10-28T12:05:02+00:00"
    reviewed_result["review"] = {
        "required": False,
        "status": "not_required",
        "reason_codes": [],
        "minimum_reviewer_role": "none",
        "review_deadline_policy": "not_applicable",
        "reviewed_at": None,
    }
    reviewed_result["transitions"] += [
        {
            "event_type": "prescription.review.decisions_applied",
            "from_state": "awaiting_review",
            "to_state": "awaiting_review",
            "reason_code": None,
            "payload": {},
            "occurred_at": "2026-10-28T12:05:00+00:00",
        },
        {
            "event_type": "prescription.review.completed",
            "from_state": "awaiting_review",
            "to_state": "safety_running",
            "reason_code": None,
            "payload": {},
            "occurred_at": "2026-10-28T12:05:00+00:00",
        },
        {
            "event_type": "prescription.completed",
            "from_state": "safety_running",
            "to_state": "completed",
            "reason_code": None,
            "payload": {},
            "occurred_at": "2026-10-28T12:05:02+00:00",
        },
    ]
    line_two = reviewed_result["candidate_medications"][1]
    line_two["winner"] = {
        "sfrx_id": HYDROXYZINE_ID,
        "display_name": hydroxyzine,
        "generic": {"en": "Hydroxyzine", "ar": "هيدروكسيزين"},
        "final_score": 0.92,
        # A person chose the product; the reading certainty is still what was measured.
        "confidence": 0.73,
        "review_state": "reviewed",
    }
    line_two["review_required"] = False
    line_two["review_state"] = "reviewed"
    line_two["review_reason_codes"] = []

    examples["enterprise_ocr_prescription_review"] = {
        "request": {
            "path_params": {"prescription_id": PRESCRIPTION_ID},
            "body": {
                "decisions": [
                    {"line_id": "line_0002", "action": "select_candidate", "sfrx_id": HYDROXYZINE_ID}
                ],
            },
        },
        "response": reviewed_result,
    }

    # ── 2.1.0 (2026-10-25): allergy reference, stored checks, async batches ────────────
    # Every check is stored and returns its check_id (read it back for 90 days).
    allergy_envelope = {
        **envelope(),
        "display_obligations": DISPLAY_OBLIGATIONS,
        "review": {**NOT_REQUIRED_REVIEW},
        "evidence_refs": [
            {
                "evidence_id": "allergy_release_2026_10",
                "domain": "allergy",
                "source_snapshot_id": "safety-2026-08-01",
                "evidence_grade": "primary_label",
                "citation_label": {"en": "Allergy release", "ar": "إصدار الحساسية"},
                "reason": {"en": "Allergy families, ingredients and products from the active allergy release.",
                           "ar": "عائلات الحساسية والمواد الفعالة والمنتجات من إصدار الحساسية النشط."},
                "justification": {"en": "Allergy families, ingredients and products from the active allergy release.",
                                  "ar": "عائلات الحساسية والمواد الفعالة والمنتجات من إصدار الحساسية النشط."},
            }
        ],
        "allergy_release_id": "allergy-2026-10-25",
    }
    for key in ("review_outcome", "reviewed_at"):
        allergy_envelope["review"].pop(key, None)
    penicillins = {"family_id": "BETA_LACTAM_PENICILLIN", "name": {"en": "Penicillins (Beta-Lactam)", "ar": "البنسلينات (بيتا لاكتام)"}}
    side_chain = {"family_id": "BETA_LACTAM_AMINOBENZYL_SIDECHAIN",
                  "name": {"en": "Beta-Lactams (Aminobenzyl Side Chain)", "ar": "بيتا لاكتام (سلسلة أمينوبنزيل الجانبية)"}}
    cephalosporin_cross = {
        "family_id": "BETA_LACTAM_CEPHALOSPORIN_1G",
        "name": {"en": "Cephalosporins (1st Generation)", "ar": "السيفالوسبورينات (الجيل الأول)"},
        "pair_id": "PEN_CEPH1G", "severity": 4, "severity_label": {"en": "Severe", "ar": "شديدة"},
        "bidirectional": True,
        "mechanism": {"en": "Shared beta-lactam ring and similar side chains.", "ar": "حلقة بيتا لاكتام مشتركة وسلاسل جانبية متشابهة."},
        "clinical_note": None,
    }

    examples["enterprise_allergy_families"] = {
        "request": {"query_params": {"locale": "en"}},
        "response": {
            **allergy_envelope,
            "items": [
                {
                    **penicillins,
                    "description": {"en": "Natural and semi-synthetic penicillins.", "ar": "البنسلينات الطبيعية وشبه الصناعية."},
                    "clinical_significance": "high",
                    "clinical_note": None,
                    "aliases": {"en": ["penicillin", "penicillins", "penicillin antibiotics"], "ar": ["بنسلين"]},
                    "member_ingredient_count": 18,
                    "cross_reactive_families": [cephalosporin_cross],
                    "patient_context_entry": {"input_text": "Penicillins (Beta-Lactam)", "resolved_family_id": "BETA_LACTAM_PENICILLIN"},
                }
            ],
            "pagination": {"limit": 82, "cursor": None, "next_cursor": None, "has_more": False},
        },
    }

    examples["enterprise_allergy_substances"] = {
        "request": {"query_params": {"q": "amox", "kind": "ingredient,product", "limit": 2}},
        "response": {
            **allergy_envelope,
            "query": "amox",
            "items": [
                {
                    "substance_id": "ingredient:3f9c2b1a7d4e6f80",
                    "kind": "ingredient",
                    "name": {"en": "AMOXICILLIN", "ar": "أموكسيسيلين"},
                    "families": [side_chain, penicillins],
                    "sfrx_id": None,
                    "generic_name": None,
                    "dosage_form": None,
                    "patient_context_entry": {"input_text": "AMOXICILLIN"},
                },
                {
                    "substance_id": f"product:{AMOXICILLIN_ID}",
                    "kind": "product",
                    "name": LOCALIZED_AMOXICILLIN,
                    "families": [side_chain, penicillins],
                    "sfrx_id": AMOXICILLIN_ID,
                    "generic_name": {"en": "AMOXICILLIN", "ar": "أموكسيسيلين"},
                    "dosage_form": LOCALIZED_CAPSULE,
                    "patient_context_entry": {"input_text": LOCALIZED_AMOXICILLIN["en"], "resolved_sfrx_id": AMOXICILLIN_ID},
                },
            ],
            "pagination": {"limit": 2, "cursor": None, "next_cursor": "2", "has_more": True},
        },
    }

    unresolved_review = {
        "required": True, "status": "pending", "reason_codes": ["allergy_unresolved"],
        "minimum_reviewer_role": "qualified_professional", "review_deadline_policy": "before_relying_on_output",
    }
    examples["enterprise_allergy_resolve"] = {
        "request": {"body": {"locale": "en", "items": [
            {"client_allergy_id": "a1", "input_text": "penicillin"},
            {"client_allergy_id": "a2", "input_text": "amoxicillin"},
            {"client_allergy_id": "a3", "input_text": "latex gloves"},
        ]}},
        "response": {
            **allergy_envelope,
            "review": unresolved_review,
            "items": [
                {"client_allergy_id": "a1", "input_text": "penicillin", "status": "normalized", "match_kind": "family",
                 "families": [penicillins], "resolved_family_id": "BETA_LACTAM_PENICILLIN", "resolved_sfrx_id": None,
                 "resolved_substance_id": None, "matched_name": "Penicillins (Beta-Lactam)", "candidate_count": 1,
                 "cross_reactive_families": [cephalosporin_cross],
                 "patient_context_entry": {"input_text": "penicillin", "resolved_family_id": "BETA_LACTAM_PENICILLIN"}},
                {"client_allergy_id": "a2", "input_text": "amoxicillin", "status": "normalized", "match_kind": "ingredient",
                 "families": [side_chain, penicillins], "resolved_family_id": None, "resolved_sfrx_id": None,
                 "resolved_substance_id": "ingredient:3f9c2b1a7d4e6f80", "matched_name": "amoxicillin", "candidate_count": 1,
                 "cross_reactive_families": [cephalosporin_cross], "patient_context_entry": {"input_text": "amoxicillin"}},
                {"client_allergy_id": "a3", "input_text": "latex gloves", "status": "unresolved", "match_kind": None,
                 "families": [], "resolved_family_id": None, "resolved_sfrx_id": None, "resolved_substance_id": None,
                 "matched_name": None, "candidate_count": 0, "cross_reactive_families": [], "patient_context_entry": None},
            ],
            "limitations": [{"en": "Resolution matches the active allergy release vocabulary exactly. Use the substances search for partial names, then pass the returned identifier.",
                             "ar": "تتم المطابقة حرفيًا مع مفردات إصدار الحساسية النشط. استخدم بحث المواد للأسماء الجزئية ثم مرّر المعرّف المُعاد."}],
        },
    }

    stored_result = json.loads(json.dumps(examples["enterprise_safety_check"]["response"]))
    stored_result["check_id"] = "chk_0f1e2d3c4b5a69788796a5b4c3d2e1f0"
    examples["enterprise_safety_check_read"] = {
        "request": {"path_params": {"check_id": "chk_0f1e2d3c4b5a69788796a5b4c3d2e1f0"}},
        "response": {
            "request_id": "req_example_0002",
            "check_id": "chk_0f1e2d3c4b5a69788796a5b4c3d2e1f0",
            "kind": "safety_check",
            "status": "completed",
            "created_at": "2026-10-25T12:00:00+00:00",
            "completed_at": "2026-10-25T12:00:00+00:00",
            "expires_at": "2027-01-23T12:00:00+00:00",
            "inputs": examples["enterprise_safety_check"]["request"]["body"],
            "result": stored_result,
        },
    }

    examples["enterprise_safety_check_batch"] = {
        "request": {"body": {"requested_domains": ["ddi"], "items": [
            {"client_item_id": "rx-1", "medications": [{"input_text": "Warfarin"}, {"input_text": "Aspirin"}]},
            {"client_item_id": "rx-2", "medications": [{"input_text": "Ibuprofen"}, {"input_text": "Warfarin"}]},
        ]}, "headers": {"Idempotency-Key": "batch-2026-10-25-001"}},
        "response": {
            "request_id": "req_example_0003",
            "batch_id": "bat_8a7b6c5d4e3f20112233445566778899",
            "status": "accepted",
            "item_count": 2,
            "items": [
                {"client_item_id": "rx-1", "check_id": "chk_11111111111111111111111111111111"},
                {"client_item_id": "rx-2", "check_id": "chk_22222222222222222222222222222222"},
            ],
            "result_retrieval": "GET /api/enterprise/v1/safety/checks/{check_id}",
        },
    }

    examples["enterprise_safety_pregnancy_lactation_peers"] = {
        "request": {
            "body": {
                "sfrx_id": "SRX-003-000308",
                "patient_context": {
                    "pregnancy_status": "pregnant",
                    "pregnancy_context": {
                        "gestational_age_weeks": 32,
                        "gestational_age_reference_date": "2026-12-26",
                    },
                },
                "locale": "en",
            },
            "headers": {"Idempotency-Key": "example-maternal-peers-0001"},
        },
        "response": {
            "status": "evaluated",
            "reason": None,
            "disposition": "options_available",
            "active_windows": ["T3"],
            "source_sfrx_id": "SRX-003-000308",
            "source_effective_risk": 7,
            "rulebook_version": "3.0.0",
            "pllr_version": "pllr_V3.6.65",
            "registry_snapshot_id": "registry_v211",
            "brand_hydration_status": "hydrated",
            "first_line_notice": None,
            "options": [
                {
                    "rule_id": "OB-NSAID-PREG",
                    "domain": "Pain & Fever",
                    "mode": "cross_class_switch",
                    "molecule": {"en": "Paracetamol", "ar": "باراسيتامول"},
                    "route": "oral",
                    "dosage_form_release_scope": None,
                    "target_effective_risk": 2,
                    "relative_lower_risk_specialist_option": False,
                    "strength_band_note": None,
                    "indication_scope": {"en": "Pain / fever", "ar": "الألم أو ارتفاع الحرارة"},
                    "rationale": {
                        "en": "Systemic NSAIDs carry fetal renal/oligohydramnios warning from 20 weeks onward and premature ductus arteriosus closure risk in T3. Discuss paracetamol as a lower-risk option.",
                        "ar": "تحمل مضادات الالتهاب غير الستيرويدية الجهازية تحذيرًا بشأن الكلى والسائل الأمنيوسي من الأسبوع 20 وإغلاق القناة الشريانية بالثلث الثالث. يُعد الباراسيتامول خيارًا أقل خطورة للمناقشة.",
                    },
                    "citations": ["FDA", "ACOG", "NICE"],
                    "reviewed_at": "2026-12-26",
                    "brands": [
                        {
                            "sfrx_id": "SRX-003-000373",
                            "display_name": {"en": "ABIMOL 500", "ar": "أبيمول 500"},
                            "strength": "500 MG",
                            "route": {"en": "oral", "ar": "فموي"},
                            "manufacturer": {"en": "GLAXO SMITHKLINE", "ar": "جلاكسو"},
                            "in_stock": 1,
                        }
                    ],
                }
            ],
            "display_obligations": {
                "educational_boundary": {
                    "en": "Educational reference only. Discuss every medication option with your physician or pharmacist before starting, changing, or stopping any medicine.",
                    "ar": "مرجع تعليمي فقط. ناقشي كل خيار دوائي مع الطبيب أو الصيدلي قبل بدء أو تغيير أو إيقاف أي دواء.",
                },
                "rx_prescriber_review_required": True,
                "rx_review_notice": {
                    "en": "Prescription review required before any switch.",
                    "ar": "يلزم مراجعة الطبيب المختص قبل أي تغيير في الدواء.",
                },
                "do_not_abruptly_stop": False,
                "stop_warning": None,
                "attribution": "SafeRx Clinical Team",
            },
        },
    }

    return examples


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def generate(verify: bool = False) -> int:
    examples = build()
    files = {
        OUT / f"{operation_id}.json": json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        for operation_id, payload in examples.items()
    }
    if verify:
        for path, content in files.items():
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                print(f"stale example fixture: {path.relative_to(ROOT)}")
                return 1
        return 0
    for path, content in files.items():
        write(path, content)
    return 0


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    return generate(verify=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
