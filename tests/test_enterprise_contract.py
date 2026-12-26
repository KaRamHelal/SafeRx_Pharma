from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages/python/src"))

from saferx_pharma.client import canonical_request, sign_request  # noqa: E402

# Every non-transient code SafeRx-MIS emits on a retryable status (contracts/error-codes.yaml):
# a retry cannot succeed, so all SDKs (and eRx) must return it on the first attempt.
FINAL_PROBLEM_CODES = {
    "quota.exceeded": 429,
    "quota_exceeded": 429,
    "quota_reservation_required": 429,
    "kill_switch_active": 503,
    "quota.kill_switch_active": 503,
    "quota_mode_unsupported": 503,
    "config_invalid": 503,
    "capability_unavailable": 503,
}


EXPECTED_OPERATIONS = {
    "enterprise_status",
    "enterprise_capabilities",
    "enterprise_registry_autocomplete",
    "enterprise_registry_search",
    "enterprise_registry_resolve",
    "enterprise_registry_product_detail",
    # 4.0.0: separate lists, generic equivalents and therapeutic peers.
    "enterprise_registry_generic_equivalents",
    "enterprise_registry_therapeutic_peers",
    "enterprise_registry_ingredients",
    "enterprise_safety_capabilities",
    "enterprise_safety_check",
    "enterprise_safety_pregnancy_lactation_peers",
    "enterprise_erx_safety_check",
    "enterprise_ocr_prescription_create",
    "enterprise_ocr_prescription_read",
    "enterprise_ocr_prescription_events",
    "enterprise_ocr_prescription_resolve",
    "enterprise_ocr_prescription_safety",
    "enterprise_ocr_prescription_review",
    # 2.1.0 (2026-10-25): live and verified, no longer deferred.
    "enterprise_safety_check_read",
    "enterprise_safety_check_batch",
    "enterprise_allergy_resolve",
    "enterprise_allergy_families",
    "enterprise_allergy_substances",
}

# Present in the OpenAPI (documented, honestly marked x-status: deferred) but must
# never carry a success response or ship in a generated SDK client -- no backend
# implements these operations and no key on any plan is entitled to call them; live
# reverification (2026-08-15) confirmed 403 (policy-denied), not the previously
# documented 501, for every one of them.
DEFERRED_OPERATIONS: set[str] = set()


def test_public_projection_matches_current_enterprise_operation_set() -> None:
    spec = yaml.safe_load((ROOT / "openapi/enterprise-v1.yaml").read_text())
    operations = {
        operation["operationId"]: operation
        for item in spec["paths"].values()
        for method, operation in item.items()
        if method in {"get", "post"}
    }
    assert set(operations) == EXPECTED_OPERATIONS | DEFERRED_OPERATIONS
    available = {
        operation_id
        for operation_id, operation in operations.items()
        if operation.get("x-status", "available") == "available"
    }
    assert available == EXPECTED_OPERATIONS
    for operation_id in DEFERRED_OPERATIONS:
        success_codes = {code for code in operations[operation_id]["responses"] if str(code)[0] in "23"}
        assert not success_codes, f"{operation_id} must not carry an invented success response"
    assert spec["servers"][0]["url"] == "https://saferx.online/api/enterprise/v1"


def test_deferred_operations_are_excluded_from_generated_sdk_clients() -> None:
    ts_client = (ROOT / "packages/typescript/src/client.ts").read_text()
    cs_client = (ROOT / "packages/csharp/SafeRxClient.cs").read_text()
    py_client = (ROOT / "packages/python/src/saferx_pharma/client.py").read_text()
    for operation_id in DEFERRED_OPERATIONS:
        assert f'"{operation_id}"' not in ts_client
        assert f'"{operation_id}"' not in cs_client
        assert f"{operation_id!r}" not in py_client


def test_public_response_schemas_are_closed() -> None:
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    serialized = (ROOT / "openapi/components.yaml").read_text()
    assert "additionalProperties: true" not in serialized
    assert components["components"]["securitySchemes"]["enterpriseApiKey"]["name"] == "X-SafeRx-API-Key"
    result = components["components"]["schemas"]["EnterpriseSafetyCheckResult"]
    assert result["additionalProperties"] is False
    assert result["properties"]["schema_version"] == {"const": 2}


def test_signature_binds_the_full_enterprise_path() -> None:
    body = b'{"locale":"en"}'
    timestamp = "2026-07-26T12:00:00+00:00"
    nonce = "nonce-1"
    canonical = canonical_request(
        "POST",
        "/api/enterprise/v1/safety/checks",
        "",
        hashlib.sha256(body).hexdigest(),
        timestamp,
        nonce,
    )
    assert canonical.splitlines()[1] == "/api/enterprise/v1/safety/checks"
    assert sign_request("test-key", "POST", "/api/enterprise/v1/safety/checks", "", body, timestamp, nonce)


def test_safety_check_request_is_request_scoped_patient_context() -> None:
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schemas = components["components"]["schemas"]
    request = schemas["ClientSafetyCheckRequest"]
    assert set(request["properties"]) == {
        "idempotency_key", "locale", "medications", "patient_context", "requested_domains", "duplicate_scope",
    }
    assert request["additionalProperties"] is False
    assert "patient_context" in request["properties"]
    assert request["properties"]["patient_context"]["$ref"] == "#/components/schemas/PatientSafetyContext"
    medication_item = request["properties"]["medications"]["items"]
    assert set(medication_item["properties"]["role"]["enum"]) == {"target_medication", "current_medication"}
    patient_context = schemas["PatientSafetyContext"]
    assert patient_context["additionalProperties"] is False
    response = schemas["EnterpriseSafetyCheckResult"]["properties"]["patient_context"]
    # Enterprise has no saved profile: the result says only whether request context applied.
    assert set(response["properties"]["status"]["enum"]) == {"applied", "none"}
    assert set(response["properties"]) == {"status", "applied_fields"}


def test_sdk_clients_carry_no_private_route_metadata() -> None:
    import dataclasses
    import re

    from saferx_pharma.client import Operation

    assert [field.name for field in dataclasses.fields(Operation)] == [
        "operation_id", "method", "path", "idempotency_required",
    ]

    ts_source = (ROOT / "packages/typescript/src/client.ts").read_text()
    ts_match = re.search(r"export\s+type\s+EnterpriseOperation\s*=\s*\{([^}]*)\}", ts_source, re.DOTALL)
    assert ts_match is not None, "TypeScript EnterpriseOperation type declaration not found"
    ts_fields = re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*:", ts_match.group(1))
    assert ts_fields == ["operationId", "method", "path", "idempotencyRequired"]

    cs_source = (ROOT / "packages/csharp/SafeRxClient.cs").read_text()
    cs_match = re.search(r"public\s+sealed\s+record\s+EnterpriseOperation\(([^)]*)\)", cs_source)
    assert cs_match is not None, "C# EnterpriseOperation record declaration not found"
    cs_fields = [part.strip().split()[-1] for part in cs_match.group(1).split(",") if part.strip()]
    assert cs_fields == ["OperationId", "Method", "Path", "IdempotencyRequired"]


def test_sdk_clients_honor_retry_after_on_429() -> None:
    py_source = (ROOT / "packages/python/src/saferx_pharma/client.py").read_text()
    ts_source = (ROOT / "packages/typescript/src/client.ts").read_text()
    cs_source = (ROOT / "packages/csharp/SafeRxClient.cs").read_text()
    assert "429" in py_source and "Retry-After" in py_source
    assert "429" in ts_source and "Retry-After" in ts_source
    assert "429" in cs_source and "RetryAfter" in cs_source


def test_sdk_clients_sign_every_retry_attempt() -> None:
    """A retried attempt must carry a fresh timestamp, nonce, and signature.

    The API rejects a reused nonce as a replay, so re-sending the first attempt's
    headers turns a transient 429/5xx into a hard 401. Live-confirmed 2026-09-23 with
    the published 2.0.2 Python client: a 502 followed by the SDK's own retry produced
    403 nonce_replayed for a plain validation error.
    """
    import io
    from urllib.error import HTTPError

    import saferx_pharma.client as client_module

    nonces: list[str] = []
    calls = {"count": 0}

    class _Response:
        def __init__(self, body: bytes) -> None:
            self._body = body

        def read(self) -> bytes:
            return self._body

        def __enter__(self) -> "_Response":
            return self

        def __exit__(self, *_: object) -> None:
            return None

    def fake_urlopen(request, timeout=None):  # noqa: ANN001
        nonces.append(request.get_header("X-saferx-nonce"))
        calls["count"] += 1
        if calls["count"] == 1:
            raise HTTPError(request.full_url, 503, "unavailable", {"Retry-After": "0"}, io.BytesIO(b'{"status":503}'))
        return _Response(b'{"ok":true}')

    original_urlopen, original_sleep = client_module.urlopen, client_module.time.sleep
    client_module.urlopen, client_module.time.sleep = fake_urlopen, lambda _seconds: None
    try:
        client = client_module.SafeRxClient(base_url="https://saferx.online/api/enterprise/v1", api_key="k")
        assert client.request("enterprise_registry_search", query={"q": "amox", "locale": "en"}) == {"ok": True}
    finally:
        client_module.urlopen, client_module.time.sleep = original_urlopen, original_sleep
    assert calls["count"] == 2 and len(set(nonces)) == 2 and all(nonces)

    ts_source = (ROOT / "packages/typescript/src/client.ts").read_text()
    loop_start = ts_source.index("for (let attempt = 0;")
    assert "crypto.randomUUID(); const nonce" not in ts_source[:loop_start], "TypeScript signs before the retry loop"
    assert "const nonce = crypto.randomUUID()" in ts_source[loop_start:], "TypeScript must mint the nonce inside the retry loop"
    cs_source = (ROOT / "packages/csharp/SafeRxClient.cs").read_text()
    assert cs_source.index("for (var attempt = 0;") < cs_source.index("var nonce = "), "C# must mint the nonce inside the retry loop"


def test_sdk_clients_support_multipart_upload_signing() -> None:
    # enterprise_ocr_prescription_create is multipart/form-data-only per
    # PrescriptionUploadRequest; the gateway signs over the exact raw request bytes
    # regardless of content type, so a JSON-only client can never call
    # this operation correctly. All three SDK clients must build a real multipart
    # body and sign over those exact bytes.
    from saferx_pharma import MultipartFile, encode_multipart, sign_request

    body, content_type = encode_multipart(
        {"pipeline_profile": "auto", "file": MultipartFile("rx.jpg", b"fake-bytes", "image/jpeg")}
    )
    assert content_type.startswith("multipart/form-data; boundary=")
    assert b'name="pipeline_profile"' in body
    assert b'name="file"; filename="rx.jpg"' in body
    assert b"Content-Type: image/jpeg" in body
    assert b"fake-bytes" in body
    assert sign_request("test-key", "POST", "/api/enterprise/v1/ocr/prescriptions", "", body, "2026-08-15T00:00:00+00:00", "nonce-1")

    ts_source = (ROOT / "packages/typescript/src/client.ts").read_text()
    cs_source = (ROOT / "packages/csharp/SafeRxClient.cs").read_text()
    assert "encodeMultipart" in ts_source and "multipart/form-data" in ts_source
    assert "MultipartEncoder" in cs_source and "multipart/form-data" in cs_source


def test_sdk_doc_examples_only_call_available_operations() -> None:
    # A doc example calling a deferred operation (e.g. client.enterprise_status())
    # would raise immediately, since deferred operations are excluded from
    # OPERATIONS and get no generated method. Every deferred operation id
    # appearing as `client.<id>(` or `client.request("<id>"` in any SDK doc
    # page is that bug.
    import re

    deferred = DEFERRED_OPERATIONS
    docs_dir = ROOT / "fern/docs/pages/sdks"
    for path in docs_dir.glob("*.mdx"):
        text = path.read_text()
        for operation_id in deferred:
            assert not re.search(rf"client\.{operation_id}\s*\(", text), f"{path.name} calls deferred operation {operation_id}"
            assert f'"{operation_id}"' not in text and f"'{operation_id}'" not in text, f"{path.name} references deferred operation {operation_id}"


def test_every_operation_has_a_summary_and_description() -> None:
    spec = yaml.safe_load((ROOT / "openapi/enterprise-v1.yaml").read_text())
    for item in spec["paths"].values():
        for method, operation in item.items():
            if method not in {"get", "post"}:
                continue
            operation_id = operation["operationId"]
            assert operation.get("summary"), f"{operation_id} is missing a summary"
            assert operation.get("description"), f"{operation_id} is missing a description"


def test_medication_resolution_request_is_actually_constructible_by_a_client() -> None:
    # Previously required educational_context/source_provenance/review/summary --
    # response-shaped fields no client could construct, matching neither the
    # real backend request contract nor the hosted MCP's resolve_medications
    # tool schema, which the same backend validates against.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schema = components["components"]["schemas"]["MedicationResolutionRequest"]
    for private_field in ("educational_context", "source_provenance", "review", "summary", "display_obligations"):
        assert private_field not in schema["properties"]
    assert set(schema["required"]) == {"locale", "medications"}
    medication_item = schema["properties"]["medications"]["items"]
    # A medication may be given by text, by registry identity, or both (2.0.4).
    assert medication_item["anyOf"] == [{"required": ["input_text"]}, {"required": ["sfrx_id"]}]
    assert "required" not in medication_item
    assert {"input_text", "sfrx_id", "dose_text", "route", "dosage_form"} <= set(medication_item["properties"])
    assert schema["properties"]["medications"]["maxItems"] == 50
    # 3.1.0: production lists the same product in other pack sizes as objects with a
    # reason; 3.0.1 declared strings, so a closed-schema client rejected live responses.
    candidate = components["components"]["schemas"]["MedicationResolution"]["properties"]["candidates"]["items"]
    equivalent = candidate["properties"]["equivalent_candidates"]["items"]
    assert equivalent["type"] == "object" and equivalent["additionalProperties"] is False
    assert set(equivalent["required"]) == {"display_name", "equivalence_reason"}
    assert set(equivalent["properties"]) == {"sfrx_id", "registry_concept_id", "display_name", "equivalence_reason"}


def test_safety_check_medication_entry_matches_the_real_backend_contract() -> None:
    # 2.0.4: input_text optional with sfrx_id; dose_text/route/dosage_form are resolution-only
    # inputs the backend accepts; frequency_text was advertised but the backend refused it.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schemas = components["components"]["schemas"]
    medication_item = schemas["ClientSafetyCheckRequest"]["properties"]["medications"]["items"]
    assert medication_item["anyOf"] == [{"required": ["input_text"]}, {"required": ["sfrx_id"]}]
    assert "required" not in medication_item
    assert set(medication_item["properties"]) == {
        "client_medication_id", "input_text", "sfrx_id", "dose_text", "route", "dosage_form", "role",
    }
    assert "frequency_text" not in medication_item["properties"]
    echo = schemas["EnterpriseSafetyMedicationResult"]
    assert echo["additionalProperties"] is False
    assert set(echo["required"]) == {"ref", "role", "input", "status"}
    assert set(echo["properties"]["status"]["enum"]) == {"resolved", "ambiguous", "unresolved"}
    assert set(echo["properties"]["selection"]["enum"]) == {"exact", "by_id", "default_variant", "equivalent_product"}


def test_safety_capabilities_matches_the_real_backend_contract() -> None:
    # SafetyCapabilities must remain a closed schema with only its documented
    # public fields.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schema = components["components"]["schemas"]["SafetyCapabilities"]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "request_id", "schema_version", "domains", "available", "status",
        "safety_snapshot_id", "registry_snapshot_id",
    }
    assert set(schema["properties"]) == set(schema["required"])
    domain_status = schema["properties"]["domains"]["additionalProperties"]["properties"]["status"]
    assert set(domain_status["enum"]) == {"active", "unavailable", "failed", "pending_implementation"}


def test_registry_response_field_names_match_the_real_backend() -> None:
    # RegistryEnterpriseProductDetail/RegistryProductSummaryList/RegistrySuggestionList
    # previously used invented field names (display_name, generic_name) that
    # don't exist in the real backend response ("tradename"/"generic"). A
    # client built against the old schema would fail to read every real
    # response.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schemas = components["components"]["schemas"]

    detail = schemas["RegistryEnterpriseProductDetail"]
    assert "RegistryProductDetail" not in schemas
    # The detail lists only fields the API returns; name_strength is served.
    assert "name_strength" in detail["properties"]
    for never_served in ("price", "in_stock", "correction_anchors", "pharma_uses", "drug_type"):
        assert never_served not in detail["properties"]
    assert "tradename" in detail["required"]
    assert "display_name" not in detail["properties"]
    assert "generic_name" not in detail["properties"]
    assert "generic_components" not in detail["properties"]
    assert "supplier" in detail["properties"]

    summary_item = schemas["RegistryProductSummaryList"]["properties"]["items"]["items"]
    assert set(summary_item["required"]) == {
        "sfrx_id", "tradename", "generic", "strength", "route", "dosage_form",
        "product_tier", "name_strength", "match_reason", "score",
    }

    suggestion_item = schemas["RegistrySuggestionList"]["properties"]["items"]["items"]
    assert set(suggestion_item["required"]) == {
        "sfrx_id", "tradename", "dosage_form", "route", "match_reason", "score",
        "product_tier", "name_strength", "match",
    }


def test_prescription_result_matches_the_real_backend_contract() -> None:
    # candidate_medications was typed as an always-empty object and
    # document_context was missing entirely, despite both being real,
    # required fields of PrescriptionResult in the real backend response
    # contract. A client built against the old schema would have failed to parse any real
    # response once OCR/resolution had actually produced content.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schema = components["components"]["schemas"]["PrescriptionResult"]
    assert "document_context" in schema["required"]
    candidate_item = schema["properties"]["candidate_medications"]["items"]
    assert set(candidate_item["required"]) == {
        "line_id", "position", "raw_span", "ocr_candidates", "alternatives",
        "review_required", "review_state", "certainty",
    }
    assert candidate_item["properties"]["ocr_candidates"]["items"]["properties"]
    # 3.3.0: the line's certainty is two parts never blended -- reading, and the
    # medication-resolution match -- and each reading says how many reads produced it.
    certainty = components["components"]["schemas"]["OcrLineCertainty"]
    assert certainty["required"] == ["reading", "match"]
    assert {"$ref": "#/components/schemas/MedicationMatch"} in certainty["properties"]["match"]["oneOf"]
    assert "agreeing_reads" in candidate_item["properties"]["ocr_candidates"]["items"]["properties"]
    # 3.1.0: every line publishes why it needs review and how its product was chosen.
    for field in ("review_reason_codes", "informational_reason_codes"):
        assert candidate_item["properties"][field] == {
            "description": candidate_item["properties"][field]["description"],
            "type": "array",
            "items": {"type": "string"},
        }
    assert "reading certainty" in candidate_item["properties"]["winner"]["oneOf"][0]["properties"]["confidence"]["description"].lower()
    for reason in ("ocr_provider_unavailable", "not_a_prescription", "no_medications_read", "review_incomplete"):
        assert reason in schema["properties"]["reason_code"]["description"]


def test_prescription_review_accepts_line_decisions() -> None:
    spec = yaml.safe_load((ROOT / "openapi/enterprise-v1.yaml").read_text())
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())["components"]["schemas"]
    operation = spec["paths"]["/ocr/prescriptions/{prescription_id}/review"]["post"]
    body = operation["requestBody"]
    # An empty body still only reads the state, so the body stays optional.
    assert body["required"] is False
    assert body["content"]["application/json"]["schema"]["$ref"].endswith("/PrescriptionReviewRequest")
    request = components["PrescriptionReviewRequest"]
    assert request["additionalProperties"] is False
    assert set(request["properties"]) == {"decisions", "complete"}
    assert request["properties"]["decisions"]["maxItems"] == 50
    decision = components["PrescriptionLineDecision"]
    assert decision["additionalProperties"] is False
    assert set(decision["required"]) == {"line_id", "action"}
    assert set(decision["properties"]["action"]["enum"]) == {"select_candidate", "enter_sfrx_id", "not_a_medicine"}
    assert decision["properties"]["sfrx_id"]["pattern"] == SFRX_ID_PATTERN


# One product-id shape per registry tier: pharma SRX-, semi SRX-S-, non_pharma SRX-N-.
SFRX_ID_PATTERN = "^SRX-(?:[SN]-)?[0-9]{3}-[0-9]{6}$"


def test_every_sfrx_id_pattern_covers_every_registry_tier() -> None:
    # The API returns semi-tier ids (SRX-S-...); a narrower pattern made every
    # published schema refuse an id the API itself handed out.
    import re

    patterns: list[str] = []

    def collect(node: object) -> None:
        if isinstance(node, dict):
            pattern = node.get("pattern")
            if isinstance(pattern, str) and "SRX" in pattern:
                patterns.append(pattern)
            for value in node.values():
                collect(value)
        elif isinstance(node, list):
            for value in node:
                collect(value)

    for path in ("openapi/components.yaml", "openapi/enterprise-v1.yaml"):
        collect(yaml.safe_load((ROOT / path).read_text(encoding="utf-8")))
    assert patterns, "no sfrx_id pattern found in the public OpenAPI"
    assert set(patterns) == {SFRX_ID_PATTERN}
    for text in ("fern/docs/pages/concepts/medication-identity.mdx", "openapi/enterprise-v1.yaml",
                 "openapi/components.yaml"):
        assert "SRX-[0-9]{3}-[0-9]{6}" not in (ROOT / text).read_text(encoding="utf-8"), text
    compiled = re.compile(SFRX_ID_PATTERN)
    for ok in ("SRX-010-835310", "SRX-S-010-835310", "SRX-N-010-835310"):
        assert compiled.fullmatch(ok), ok
    for bad in ("SRX-X-010-835310", "SRX-SN-010-835310", "SRX-10-835310", "P-SRX-010-835310", "srx-010-835310"):
        assert not compiled.fullmatch(bad), bad


def test_prescription_transitions_and_evidence_refs_are_not_always_empty() -> None:
    # Same always-empty-object bug: PrescriptionResult.transitions and
    # SafetySignal.evidence_refs were both additionalProperties: false with
    # zero declared properties, which would reject any real, populated entry
    # in the real backend response contract.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schemas = components["components"]["schemas"]
    transition_item = schemas["PrescriptionResult"]["properties"]["transitions"]["items"]
    assert set(transition_item["required"]) == {"event_type", "payload", "occurred_at"}
    # 3.0.0: a finding's evidence is {grade, source, source_rating} (EnterpriseSafetyEvidence).
    evidence = schemas["EnterpriseSafetyEvidence"]
    assert set(evidence["required"]) == {"grade", "source", "source_rating"}
    # 3.4.0: additive optional closed-schema route_context on EnterpriseSafetyFinding.
    finding = schemas["EnterpriseSafetyFinding"]
    assert "route_context" in finding["properties"]
    assert "route_context" not in finding["required"]
    route_ctx = schemas["EnterpriseSafetyRouteContext"]
    assert route_ctx["additionalProperties"] is False
    assert set(route_ctx["required"]) == {
        "product_routes", "database_route_relevance", "database_adjustment",
        "base_severity", "has_local_product", "note",
    }
    product_route = schemas["EnterpriseSafetyProductRoute"]
    assert product_route["additionalProperties"] is False
    assert set(product_route["required"]) == {"medication_ref", "route", "absorption"}
    # 4.2.0: optional ingredient names a combination's component. It is the closed {en, ar}
    # text (never null, never required), so single-ingredient findings and checks stored
    # before 4.2.0 stay valid by omitting it.
    assert "ingredient" not in finding["required"]
    assert finding["properties"]["ingredient"]["$ref"] == "#/components/schemas/EnterpriseSafetyText"
    assert "oneOf" not in finding["properties"]["ingredient"]
    assert "anyOf" not in finding["properties"]["ingredient"]
    safety_text = schemas["EnterpriseSafetyText"]
    assert safety_text["additionalProperties"] is False
    assert set(safety_text["required"]) == {"en", "ar"}
    # Prove it against the real schema with the published example finding: absent and
    # {en, ar} validate; null, an empty object and a bare string do not.
    import json

    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(
        {**components, "$ref": "#/components/schemas/EnterpriseSafetyFinding"}
    )
    example = json.loads((ROOT / "examples/enterprise/enterprise_safety_check.json").read_text())
    base_finding = example["response"]["findings"][0]
    assert "ingredient" not in base_finding
    assert validator.is_valid(base_finding)
    assert validator.is_valid({**base_finding, "ingredient": {"en": "Clavulanic Acid", "ar": "حمض الكلافولانيك"}})
    for bad in (None, {}, "Clavulanic Acid", {"en": "Clavulanic Acid"}):
        assert not validator.is_valid({**base_finding, "ingredient": bad}), bad
    # 4.3.0: optional evidence.documents -- the regulator labels or studies the rule cites.
    # Never required (stored checks predate it); absent, never empty, when nothing is cited;
    # a document type outside the closed vocabulary is not a gradable citation.
    assert "documents" not in evidence["required"]
    label = {"type": "emc_smpc", "id": "15622", "title": "Pylera capsules", "section": "4.2",
             "url": "https://www.medicines.org.uk/emc/product/15622/smpc"}
    study = {"type": "pmid", "id": "22294059", "title": "Lercanidipine fasting vs fed", "section": None, "url": None}

    def with_evidence(documents: object) -> dict:
        return {**base_finding, "evidence": {**base_finding["evidence"], "documents": documents}}

    assert validator.is_valid(with_evidence([label, study]))
    for bad in ([], None, [{**study, "type": "drugbank"}], [{k: v for k, v in study.items() if k != "url"}]):
        assert not validator.is_valid(with_evidence(bad)), bad
    # 3.5.0: optional closed duplicate_therapy section. No severity, and it never joins the
    # required members (stored checks predating it stay valid).
    result = schemas["EnterpriseSafetyCheckResult"]
    assert "duplicate_therapy" not in result["required"]
    section = result["properties"]["duplicate_therapy"]
    assert section["additionalProperties"] is False
    assert section["properties"]["status"]["enum"] == ["evaluated", "unavailable", "not_applicable"]
    duplicate = schemas["EnterpriseDuplicateTherapyFinding"]
    assert duplicate["additionalProperties"] is False
    assert "severity" not in duplicate["properties"]
    assert duplicate["properties"]["kind"]["enum"] == ["generic_duplicate", "therapeutic_duplicate"]
    # 3.6.0: optional product_tier on the safety product and candidate (one shared enum) and on
    # the resolver candidate; never required, so checks stored before it stay valid.
    tier = schemas["EnterpriseSafetyProductTier"]
    assert tier["enum"] == ["pharma", "semi", "non_pharma", None]
    for name in ("EnterpriseSafetyProduct", "EnterpriseSafetyCandidate"):
        assert schemas[name]["properties"]["product_tier"] == {"$ref": "#/components/schemas/EnterpriseSafetyProductTier"}
        assert "product_tier" not in schemas[name]["required"]
    resolver_candidate = schemas["MedicationResolution"]["properties"]["candidates"]["items"]
    assert resolver_candidate["properties"]["product_tier"]["enum"] == tier["enum"]
    assert "product_tier" not in resolver_candidate["required"]
    assert "non_pharma_product" in schemas["MedicationResolution"]["properties"]["review"]["description"]
    for name in ("ClientSafetyCheckRequest", "ErxSafetyCheckRequest", "SafetyCheckBatchRequest"):
        assert schemas[name]["properties"]["duplicate_scope"] == {"$ref": "#/components/schemas/DuplicateScope"}
    assert {"duplicate_scope", "unevaluated_products"} <= set(section["required"])
    assert "overlap_scope" in duplicate["required"]
    for name, source, value, tiers in (
        ("GenericEquivalent", "equivalent_source", "registry_generic_component", ["T0", "T1"]),
        ("TherapeuticPeer", "peer_source", "registry_medication_grouping", ["T2", "T3"]),
    ):
        listing = schemas[f"Registry{name}List"]["properties"]
        item = schemas[f"Registry{name}Item"]
        assert listing["items"]["items"]["$ref"] == f"#/components/schemas/Registry{name}Item"
        assert listing[source]["enum"] == [value]
        assert item["additionalProperties"] is False
        assert item["properties"]["tier"]["enum"] == tiers
        assert ("equivalence_rationale" in item["properties"]) == (name == "GenericEquivalent")
    assert set(schemas["RegistryTherapeuticPeerList"]["properties"]["status"]["enum"]) == {"available", "identity_incomplete"}
    serialized = (ROOT / "openapi/components.yaml").read_text()
    assert "clinically_reviewed" not in serialized


def test_example_fixtures_are_current_and_valid() -> None:
    import subprocess
    import sys

    current = subprocess.run(
        [sys.executable, str(ROOT / "scripts/build_example_fixtures.py"), "--check"],
        capture_output=True, text=True,
    )
    assert current.returncode == 0, current.stdout + current.stderr
    valid = subprocess.run(
        [sys.executable, str(ROOT / "scripts/validate_examples.py")],
        capture_output=True, text=True,
    )
    assert valid.returncode == 0, valid.stdout + valid.stderr


def test_erx_safety_check_uses_its_own_request_schema() -> None:
    # Was type: object, additionalProperties: false -- an inline placeholder
    # that would reject any real request. The real backend response contract
    # takes erx_payload + locale, not the free-text medications[] shape of
    # ClientSafetyCheckRequest.
    spec = yaml.safe_load((ROOT / "openapi/enterprise-v1.yaml").read_text())
    op = spec["paths"]["/erx/safety-checks"]["post"]
    ref = op["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    assert ref.endswith("ErxSafetyCheckRequest")
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schema = components["components"]["schemas"]["ErxSafetyCheckRequest"]
    assert set(schema["required"]) == {"erx_payload", "locale"}


def test_signing_guide_worked_example_matches_the_real_implementation() -> None:
    # The authentication guide publishes a fully worked canonical-string and
    # signature example so an integrator can verify their own hand-rolled
    # implementation byte-for-byte. This re-derives it from the same
    # sign_request/canonical_request the SDKs actually ship, so the doc can't
    # silently drift from the real signing behavior.
    body = (
        b'{"locale":"en","medications":[{"input_text":"amoxicillin 500mg"}],'
        b'"requested_domains":["ddi"],"idempotency_key":"example-0001"}'
    )
    body_sha256 = hashlib.sha256(body).hexdigest()
    canonical = canonical_request(
        "POST", "/api/enterprise/v1/safety/checks", "", body_sha256,
        "2026-08-15T12:00:00+00:00", "b4f6b1f8e2a94e2c9c3d7e6f1a2b3c4d",
    )
    signature = sign_request(
        "sk_test_example_not_a_real_key", "POST", "/api/enterprise/v1/safety/checks", "",
        body, "2026-08-15T12:00:00+00:00", "b4f6b1f8e2a94e2c9c3d7e6f1a2b3c4d",
    )
    doc = (ROOT / "fern/docs/pages/authentication/overview.mdx").read_text()
    assert body_sha256 in doc
    for line in canonical.splitlines():
        assert line in doc
    assert signature in doc


def test_core_concept_guides_exist_and_are_navigated() -> None:
    docs_yml = (ROOT / "fern/docs.yml").read_text()
    for slug in ("medication-identity", "patient-context", "safety-results", "registry", "alternatives", "erx", "ocr-lifecycle", "prescription-review", "allergy-reference"):
        page = ROOT / f"fern/docs/pages/concepts/{slug}.mdx"
        assert page.is_file(), f"missing guide: {slug}"
        assert f"docs/pages/concepts/{slug}.mdx" in docs_yml, f"{slug} not wired into nav"


def test_problem_details_matches_a_real_live_error_response() -> None:
    # ProblemDetails must remain closed and expose only its documented public
    # error metadata fields.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schema = components["components"]["schemas"]["ProblemDetails"]
    assert schema["additionalProperties"] is False
    assert set(schema["properties"]) == {
        "code",
        "detail",
        "instance",
        "operation_id",
        "path",
        "quota",
        "quota_metric",
        "rate_limit",
        "request_id",
        "retry_after",
        "retry_after_seconds",
        "safe_to_retry",
        "status",
        "title",
        "type",
    }


def test_csharp_sdk_supports_and_signs_query_parameters() -> None:
    cs_source = (ROOT / "packages/csharp/SafeRxClient.cs").read_text()
    assert "CanonicalQuery(" in cs_source
    assert "IReadOnlyDictionary<string, object>? query = null" in cs_source
    assert "signingPath, canonicalQuery, bodyHash" in cs_source
    assert 'string.IsNullOrEmpty(canonicalQuery) ? "" : "?" + canonicalQuery' in cs_source


def test_cross_language_canonical_query_and_signing_parity() -> None:
    import json
    import shutil
    import subprocess
    import tempfile
    from urllib.parse import urlsplit

    from saferx_pharma.client import canonical_query

    assert shutil.which("node"), "node is required to verify TypeScript SDK runtime parity"
    assert shutil.which("dotnet"), "dotnet is required to verify C# SDK runtime parity"

    base_url = "https://saferx.online/api/enterprise/v1"
    test_signing_key = "sk_test_example_not_a_real_key"
    idem_key = "parity-idem-example"
    query_vectors: dict[str, dict[str, object]] = {
        "empty": {},
        "simple": {"q": "amox", "locale": "en"},
        "arabic_utf8": {"ق": "أوغمنتين"},
        "mixed_arabic_ascii": {"z": "1", "أ": "2", "a": "3"},
        "mixed_arabic_ascii_values": {"q": ["z", "أ", "a"]},
        "rfc3986_unreserved": {"tilde": "a~b-c.d_e!f'g(h)i*j"},
        "spaces_and_specials": {"expr": "a/b c+d"},
        "repeated_list": {"tag": ["z", "a"]},
        "prefix_hyphen": {"q": "aspirin", "q-filter": "active"},
        "prefix_hyphen_equal": {"a-b": "1", "a": "1"},
    }
    get_query: dict[str, object] = {
        "q": "أوغمنتين",
        "q-filter": "active",
        "expr": "a/b c+d",
        "tag": ["z", "a"],
    }
    special_path_param = "SRX-101 001+a%b~c"
    post_body: dict[str, object] = {
        "idempotency_key": idem_key,
        "locale": "en",
        "medications": [{"input_text": "amoxicillin 500mg"}],
        "requested_domains": ["ddi"],
    }
    payload = {
        "base_url": base_url,
        "api_key": test_signing_key,
        "idempotency_key": idem_key,
        "query_vectors": query_vectors,
        "get_query": get_query,
        "special_path_param": special_path_param,
        "post_body": post_body,
    }

    py_canonical = {name: canonical_query(vec) for name, vec in query_vectors.items()}
    assert py_canonical["prefix_hyphen_equal"] == "a=1&a-b=1"
    assert py_canonical["mixed_arabic_ascii"].startswith("%D8%A3=2&a=3&z=1")
    assert py_canonical["mixed_arabic_ascii_values"] == "q=%D8%A3&q=a&q=z"
    assert py_canonical["rfc3986_unreserved"] == "tilde=a~b-c.d_e%21f%27g%28h%29i%2Aj"
    expected_get_query = canonical_query(get_query)

    with tempfile.TemporaryDirectory(prefix="saferx-sdk-parity-") as tmp:
        tmp_dir = Path(tmp)
        payload_path = tmp_dir / "payload.json"
        payload_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        # 1. Execute TypeScript SDK (packages/typescript/src/client.ts) via Node.
        ts_client_url = (ROOT / "packages/typescript/src/client.ts").resolve().as_uri()
        ts_harness = tmp_dir / "ts_parity.mjs"
        ts_harness.write_text(
            f"""import fs from "node:fs";
import {{ canonicalQuery, SafeRxClient }} from {json.dumps(ts_client_url)};

const payload = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const canonicalQueries = {{}};
for (const [name, vec] of Object.entries(payload.query_vectors)) {{
  canonicalQueries[name] = canonicalQuery(vec);
}}

const captured = [];
const mockFetch = async (url, init = {{}}) => {{
  captured.push({{
    method: String(init.method ?? "GET"),
    url: String(url),
    headers: Object.fromEntries(Object.entries(init.headers ?? {{}})),
    body: typeof init.body === "string" ? init.body : "",
  }});
  return new Response('{{"ok":true}}', {{
    status: 200,
    headers: {{ "Content-Type": "application/json" }},
  }});
}};

const client = new SafeRxClient(payload.base_url, payload.api_key, "parity-test", mockFetch);
await client.request("enterprise_registry_search", {{ query: payload.get_query }});
await client.request("enterprise_safety_check", {{
  body: payload.post_body,
  idempotencyKey: payload.idempotency_key,
}});
await client.request("enterprise_registry_product_detail", {{
  pathParams: {{ sfrx_id: payload.special_path_param }},
}});

process.stdout.write(JSON.stringify({{ canonical_queries: canonicalQueries, requests: captured }}));
""",
            encoding="utf-8",
        )
        ts_run = subprocess.run(
            ["node", str(ts_harness), str(payload_path)],
            capture_output=True, text=True,
        )
        if ts_run.returncode != 0:
            ts_run = subprocess.run(
                ["node", "--experimental-transform-types", str(ts_harness), str(payload_path)],
                capture_output=True, text=True,
            )
        assert ts_run.returncode == 0, f"TypeScript parity harness failed:\n{ts_run.stdout}\n{ts_run.stderr}"
        ts_result = json.loads(ts_run.stdout)

        # 2. Execute C# SDK (packages/csharp/SafeRxClient.cs) via temp .csproj + HttpMessageHandler.
        cs_dir = tmp_dir / "cs_parity"
        cs_dir.mkdir()
        cs_client_path = str((ROOT / "packages/csharp/SafeRxClient.cs").resolve())
        (cs_dir / "ParityHarness.csproj").write_text(
            f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net8.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
  </PropertyGroup>
  <ItemGroup>
    <Compile Include="{cs_client_path}" Link="SafeRxClient.cs" />
  </ItemGroup>
</Project>
""",
            encoding="utf-8",
        )
        (cs_dir / "Program.cs").write_text(
            r"""using System.Net;
using System.Text;
using System.Text.Json;
using SafeRx;

static Dictionary<string, object> ToQueryDict(JsonElement element)
{
    var dict = new Dictionary<string, object>();
    foreach (var prop in element.EnumerateObject())
    {
        if (prop.Value.ValueKind == JsonValueKind.Array)
        {
            var list = new List<string>();
            foreach (var item in prop.Value.EnumerateArray())
            {
                list.Add(item.ToString());
            }
            dict[prop.Name] = list;
        }
        else
        {
            dict[prop.Name] = prop.Value.ToString();
        }
    }
    return dict;
}

var payloadText = File.ReadAllText(args[0], Encoding.UTF8);
using var doc = JsonDocument.Parse(payloadText);
var root = doc.RootElement;

var canonicalQueries = new Dictionary<string, string>();
foreach (var prop in root.GetProperty("query_vectors").EnumerateObject())
{
    canonicalQueries[prop.Name] = SafeRxClient.CanonicalQuery(ToQueryDict(prop.Value));
}

var captured = new List<Dictionary<string, object>>();
using var handler = new CapturingHandler(captured);
using var http = new HttpClient(handler);
var client = new SafeRxClient(
    http,
    new Uri(root.GetProperty("base_url").GetString()!),
    root.GetProperty("api_key").GetString()!,
    "parity-test"
);

await client.RequestAsync(
    "enterprise_registry_search",
    query: ToQueryDict(root.GetProperty("get_query"))
);
await client.RequestAsync(
    "enterprise_safety_check",
    body: root.GetProperty("post_body").Clone(),
    idempotencyKey: root.GetProperty("idempotency_key").GetString()
);
await client.RequestAsync(
    "enterprise_registry_product_detail",
    pathParams: new Dictionary<string, string>
    {
        ["sfrx_id"] = root.GetProperty("special_path_param").GetString()!,
    }
);

var output = new Dictionary<string, object>
{
    ["canonical_queries"] = canonicalQueries,
    ["requests"] = captured,
};
Console.OutputEncoding = Encoding.UTF8;
Console.Write(JsonSerializer.Serialize(output));

sealed class CapturingHandler : HttpMessageHandler
{
    private readonly List<Dictionary<string, object>> _captured;
    public CapturingHandler(List<Dictionary<string, object>> captured) => _captured = captured;

    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        var headers = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var header in request.Headers)
        {
            headers[header.Key] = string.Join(",", header.Value);
        }
        var body = request.Content is null
            ? ""
            : await request.Content.ReadAsStringAsync(cancellationToken);
        _captured.Add(new Dictionary<string, object>
        {
            ["method"] = request.Method.Method,
            ["url"] = request.RequestUri!.AbsoluteUri,
            ["headers"] = headers,
            ["body"] = body,
        });
        return new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent("{\"ok\":true}", Encoding.UTF8, "application/json"),
        };
    }
}
""",
            encoding="utf-8",
        )
        cs_run = subprocess.run(
            ["dotnet", "run", "--project", str(cs_dir / "ParityHarness.csproj"), "--", str(payload_path)],
            capture_output=True, text=True,
        )
        assert cs_run.returncode == 0, f"C# parity harness failed:\n{cs_run.stdout}\n{cs_run.stderr}"
        cs_result = json.loads(cs_run.stdout)

    # Assert byte-for-byte identical canonical query strings across Python, TypeScript, and C#.
    for name, expected_q in py_canonical.items():
        assert ts_result["canonical_queries"][name] == expected_q, (
            f"TypeScript canonicalQuery mismatch for {name!r}: "
            f"{ts_result['canonical_queries'][name]!r} != {expected_q!r}"
        )
        assert cs_result["canonical_queries"][name] == expected_q, (
            f"C# CanonicalQuery mismatch for {name!r}: "
            f"{cs_result['canonical_queries'][name]!r} != {expected_q!r}"
        )

    # Assert end-to-end signed request parity against Python's sign_request for GET, POST, and special path_params.
    for lang, result in (("TypeScript", ts_result), ("C#", cs_result)):
        requests = result["requests"]
        assert len(requests) == 3, f"{lang} expected 3 captured requests, got {len(requests)}"

        get_req, post_req, path_req = requests
        get_parts = urlsplit(get_req["url"])
        assert get_req["method"] == "GET", lang
        assert get_parts.path == "/api/enterprise/v1/registry/search", lang
        assert get_parts.query == expected_get_query, f"{lang} GET query mismatch: {get_parts.query!r} != {expected_get_query!r}"
        assert get_req["body"] == "", lang
        get_headers = get_req["headers"]
        assert get_headers["X-SafeRx-API-Key"] == test_signing_key, lang
        assert get_headers["X-SafeRx-Timestamp"] and get_headers["X-SafeRx-Nonce"], lang
        expected_get_sig = sign_request(
            test_signing_key,
            "GET",
            get_parts.path,
            get_parts.query,
            b"",
            get_headers["X-SafeRx-Timestamp"],
            get_headers["X-SafeRx-Nonce"],
        )
        assert get_headers["X-SafeRx-Signature"] == expected_get_sig, (
            f"{lang} GET X-SafeRx-Signature mismatch: {get_headers['X-SafeRx-Signature']!r} != {expected_get_sig!r}"
        )

        post_parts = urlsplit(post_req["url"])
        assert post_req["method"] == "POST", lang
        assert post_parts.path == "/api/enterprise/v1/safety/checks", lang
        assert post_parts.query == "", lang
        assert json.loads(post_req["body"]) == post_body, lang
        post_headers = post_req["headers"]
        assert post_headers["X-SafeRx-API-Key"] == test_signing_key, lang
        assert post_headers["Idempotency-Key"] == idem_key, lang
        assert post_headers["X-SafeRx-Timestamp"] and post_headers["X-SafeRx-Nonce"], lang
        expected_post_sig = sign_request(
            test_signing_key,
            "POST",
            post_parts.path,
            post_parts.query,
            post_req["body"].encode("utf-8"),
            post_headers["X-SafeRx-Timestamp"],
            post_headers["X-SafeRx-Nonce"],
        )
        assert post_headers["X-SafeRx-Signature"] == expected_post_sig, (
            f"{lang} POST X-SafeRx-Signature mismatch: {post_headers['X-SafeRx-Signature']!r} != {expected_post_sig!r}"
        )

        path_parts = urlsplit(path_req["url"])
        assert path_req["method"] == "GET", lang
        assert path_parts.path == "/api/enterprise/v1/registry/products/SRX-101%20001%2Ba%25b~c", (
            f"{lang} path_params double-encoding or mismatch: {path_parts.path!r}"
        )
        assert "%2520" not in path_parts.path and "%2525" not in path_parts.path, lang
        path_headers = path_req["headers"]
        assert path_headers.get("Accept") == "application/json", f"{lang} missing Accept: application/json"
        expected_path_sig = sign_request(
            test_signing_key,
            "GET",
            path_parts.path,
            "",
            b"",
            path_headers["X-SafeRx-Timestamp"],
            path_headers["X-SafeRx-Nonce"],
        )
        assert path_headers["X-SafeRx-Signature"] == expected_path_sig, (
            f"{lang} path_params X-SafeRx-Signature mismatch: {path_headers['X-SafeRx-Signature']!r} != {expected_path_sig!r}"
        )


def test_sdk_readmes_include_hmac_warning_and_clinical_disclaimer() -> None:
    for rel in ("packages/python/README.md", "packages/typescript/README.md", "packages/csharp/README.md"):
        text = (ROOT / rel).read_text().lower()
        assert "server-side use only" in text, f"{rel} missing server-side HMAC warning"
        assert "not a medical device" in text, f"{rel} missing clinical disclaimer"
        assert "saferx.online/terms" in text, f"{rel} missing terms/licensing note"


def test_hosted_mcp_release_manifest_matches_the_promoted_tools() -> None:
    release = yaml.safe_load((ROOT / "release/current.yaml").read_text())
    hosted_mcp = release["hosted_mcp"]
    assert hosted_mcp["status"] == "preview"
    assert hosted_mcp["endpoint"] == "https://saferx.online/api/enterprise-mcp/v1/mcp"
    assert set(hosted_mcp["tools"]) == {
        "resolve_medications",
        "check_medication_safety",
        "get_safety_capabilities",
        "resolve_allergies",
        "search_allergy_substances",
        "get_safety_check",
        "find_generic_equivalents",
        "find_therapeutic_peers",
        "find_pregnancy_lactation_peers",
        "submit_prescription_ocr",
        "get_prescription_ocr_result",
    }
    assert hosted_mcp["resources"] == []
    assert hosted_mcp["prompts"] == []
    import re

    doc = (ROOT / "fern/docs/pages/ai-integration/mcp-server.mdx").read_text()
    public_saferx_headers = {
        "X-SafeRx-API-Key",
        "X-SafeRx-Signature",
        "X-SafeRx-Nonce",
        "X-SafeRx-Timestamp",
        "X-SafeRx-Request-ID",
    }
    mentioned_headers = set(re.findall(r"X-SafeRx-[A-Za-z0-9-]+", doc))
    assert mentioned_headers <= public_saferx_headers, (
        f"unexpected X-SafeRx-* headers in mcp-server.mdx: {sorted(mentioned_headers - public_saferx_headers)}"
    )


def test_fern_docs_internal_links_anchors_and_public_urls_are_valid() -> None:
    """Validate Fern canonical routes, redirect targets, heading anchors, and public docs URLs."""
    import re
    from urllib.parse import urlsplit

    fern_dir = ROOT / "fern"
    docs_cfg = yaml.safe_load((fern_dir / "docs.yml").read_text(encoding="utf-8"))

    def fern_kebab_case(label: str) -> str:
        # Mirrors lodash kebabCase used by Fern when an explicit slug is omitted.
        text = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", label)
        text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1-\2", text)
        return re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()

    def strip_fenced_code_blocks(markdown: str) -> str:
        return re.sub(r"```.*?```", "", markdown, flags=re.DOTALL)

    def heading_anchor_id(raw_heading: str) -> str:
        explicit = re.search(r"\s*\{#([A-Za-z0-9_-]+)\}\s*$", raw_heading)
        if explicit:
            return explicit.group(1)
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw_heading)
        text = re.sub(r"<[^>]+>", "", text)
        text = text.replace("`", "").replace("*", "").strip().lower()
        text = re.sub(r"[^a-z0-9\s_-]", "", text)
        return re.sub(r"\s+", "-", text).strip("-")

    def extract_heading_anchors(mdx_path: Path) -> set[str]:
        cleaned = strip_fenced_code_blocks(mdx_path.read_text(encoding="utf-8"))
        anchors: set[str] = set()
        seen: dict[str, int] = {}
        for match in re.finditer(r"^#{2,6}\s+(.+?)\s*$", cleaned, flags=re.MULTILINE):
            base = heading_anchor_id(match.group(1))
            if not base:
                continue
            count = seen.get(base, 0)
            slug = base if count == 0 else f"{base}-{count}"
            seen[base] = count + 1
            anchors.add(slug)
        # Explicit anchors, e.g. the errors page's <a id="<problem slug>"></a> per entry.
        anchors.update(re.findall(r'<a id="([^"]+)"', cleaned))
        return anchors

    tabs_cfg = docs_cfg.get("tabs", {})
    route_to_file: dict[str, Path] = {}
    valid_tab_roots: set[str] = set()

    def collect_nav_items(items: list[dict], prefix_segments: list[str]) -> None:
        for item in items:
            if not isinstance(item, dict):
                continue
            if "section" in item:
                section_slug = item.get("slug") or fern_kebab_case(str(item["section"]))
                collect_nav_items(item.get("contents", []), [*prefix_segments, section_slug])
            elif "page" in item and "path" in item:
                page_slug = item.get("slug") or fern_kebab_case(str(item["page"]))
                route = "/" + "/".join([*prefix_segments, page_slug])
                mdx_path = (fern_dir / str(item["path"])).resolve()
                assert mdx_path.is_file(), f"docs.yml references missing page file: {item['path']}"
                route_to_file[route] = mdx_path
            elif "api" in item:
                # The API reference section root; `fern check` accepts no deeper endpoint link.
                api_routes.add("/" + "/".join([*prefix_segments, fern_kebab_case(str(item["api"]))]))

    api_routes: set[str] = set()
    for nav_entry in docs_cfg.get("navigation", []):
        tab_key = nav_entry.get("tab")
        if not tab_key:
            continue
        tab_meta = tabs_cfg.get(tab_key, {}) if isinstance(tabs_cfg, dict) else {}
        tab_slug = tab_meta.get("slug") or fern_kebab_case(str(tab_key))
        valid_tab_roots.add(f"/{tab_slug}")
        collect_nav_items(nav_entry.get("layout", []), [tab_slug])

    assert {"/api-reference", "/guides", "/sdks"} <= valid_tab_roots

    # Validate redirects point to real canonical routes and are never circular.
    redirect_sources: set[str] = set()
    redirect_destinations: set[str] = set()
    for redirect in docs_cfg.get("redirects", []):
        source = str(redirect["source"])
        destination = str(redirect["destination"])
        assert source != destination, f"circular redirect in fern/docs.yml: {source}"
        # A destination may carry an anchor, e.g. /api-reference/errors#:slug.
        destination = urlsplit(destination).path
        assert destination in route_to_file or destination in valid_tab_roots, (
            f"redirect destination in fern/docs.yml is not a canonical route: {source} -> {destination}"
        )
        redirect_sources.add(source)
        redirect_destinations.add(destination)
    assert not (redirect_sources & redirect_destinations), (
        f"chained/circular redirect sources and destinations overlap: {sorted(redirect_sources & redirect_destinations)}"
    )

    valid_routes = set(route_to_file) | valid_tab_roots | redirect_destinations | api_routes
    anchors_by_route = {route: extract_heading_anchors(path) for route, path in route_to_file.items()}
    file_to_route = {path: route for route, path in route_to_file.items()}

    errors: list[str] = []

    def check_target(source_label: str, raw_target: str, *, allow_root: bool, current_route: str | None = None) -> None:
        parts = urlsplit(raw_target)
        path = parts.path
        fragment = parts.fragment

        if not path and fragment and current_route is not None:
            path = current_route
        elif path in ("", "/") and allow_root:
            if fragment:
                errors.append(f"{source_label}: root docs URL has unexpected anchor {raw_target!r}")
            return

        if path in redirect_sources:
            errors.append(
                f"{source_label}: link {raw_target!r} points to retired redirect source {path!r}"
            )
            return

        if path not in valid_routes:
            errors.append(f"{source_label}: link {raw_target!r} resolves to unknown Fern route {path!r}")
            return

        if fragment:
            if path not in anchors_by_route:
                errors.append(
                    f"{source_label}: link {raw_target!r} uses anchor #{fragment} on non-page route {path!r}"
                )
            elif fragment not in anchors_by_route[path]:
                errors.append(
                    f"{source_label}: link {raw_target!r} targets missing anchor #{fragment} "
                    f"(available: {sorted(anchors_by_route[path])})"
                )

    # 1. Scan every internal markdown link across all .mdx files under fern/docs/pages/.
    md_link_re = re.compile(r"(?<!!)\[[^\]]*\]\(((/[^)\s]*)|(#[^)\s]+))\)")
    for mdx_path in sorted((fern_dir / "docs/pages").rglob("*.mdx")):
        rel = mdx_path.relative_to(ROOT).as_posix()
        current_route = file_to_route.get(mdx_path.resolve())
        cleaned = strip_fenced_code_blocks(mdx_path.read_text(encoding="utf-8"))
        cleaned = re.sub(r"`[^`\n]*`", "", cleaned)
        for match in md_link_re.finditer(cleaned):
            raw_target = match.group(1)
            check_target(rel, raw_target, allow_root=False, current_route=current_route)

    # 2. Scan every https://docs.saferx.online/... URL across public entrypoints.
    public_url_re = re.compile(r"https://docs\.saferx\.online(?:/[^\s)\"'<>\]\\]*)?")
    for rel in (
        "README.md",
        "llms.txt",
        "postman/SafeRx-Enterprise-API.postman_collection.json",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        for match in public_url_re.finditer(text):
            raw_url = match.group(0).rstrip(".,;:")
            check_target(rel, raw_url, allow_root=True)

    assert not errors, "Broken Fern docs links/anchors found:\n" + "\n".join(f"- {err}" for err in errors)


def test_python_sdk_resilience_sse_multipart_and_retry_safety() -> None:
    import io
    from email.utils import format_datetime
    from datetime import UTC, datetime, timedelta
    from urllib.error import HTTPError

    import pytest
    import saferx_pharma.client as client_module

    # 1. Multipart header injection guard (PH-04)
    body, _ = client_module.encode_multipart(
        {
            'field"\r\nX-Evil: 1\\': "val",
            'file"\r\nInjected': client_module.MultipartFile(
                'rx.jpg"\r\nContent-Type: text/html\\',
                b"img",
                'image/jpeg\r\nX-Bad: 1"\\',
            ),
        }
    )
    decoded = body.decode("utf-8")
    assert "\r\nX-Evil:" not in decoded
    assert "\r\nInjected" not in decoded
    assert "\r\nContent-Type: text/html" not in decoded
    assert "\r\nX-Bad:" not in decoded
    assert 'filename="rx.jpg\\"Content-Type: text/html\\\\"' in decoded
    assert "Content-Type: image/jpegX-Bad: 1\r\n" in decoded

    # 2. Retry-After is delta-seconds only (the gateway sends nothing else; S3b 2026-12-19):
    #    an HTTP-date or a body-only value falls back to bounded full-jitter backoff.
    future_http_date = format_datetime(datetime.now(UTC) + timedelta(seconds=5), usegmt=True)
    assert 0.0 <= client_module._retry_delay(future_http_date, 0) <= client_module.RETRY_BACKOFF_BASE_SECONDS
    assert client_module._retry_delay("3", 0) == 3.0

    # 3. HTML 502 retries cleanly on idempotent op + SSE returns raw string (PH-01)
    class _HeadersResponse:
        def __init__(self, payload: bytes, headers: dict[str, str] | None = None) -> None:
            self._payload = payload
            self.headers = headers or {}

        def read(self) -> bytes:
            return self._payload

        def __enter__(self) -> "_HeadersResponse":
            return self

        def __exit__(self, *_: object) -> None:
            return None

    calls: list[dict[str, object]] = []
    sleeps: list[float] = []

    def make_client():
        return client_module.SafeRxClient(base_url="https://saferx.online/api/enterprise/v1", api_key="k")

    original_urlopen, original_sleep = client_module.urlopen, client_module.time.sleep
    client_module.time.sleep = lambda sec: sleeps.append(sec)
    try:
        # 3a. HTML 502 then 200 JSON
        calls.clear()
        def fake_html_502(request, timeout=None):  # noqa: ANN001
            calls.append({"url": request.full_url, "accept": request.get_header("Accept")})
            if len(calls) == 1:
                raise HTTPError(request.full_url, 502, "Bad Gateway", {}, io.BytesIO(b"<html>502 Bad Gateway</html>"))
            return _HeadersResponse(b'{"status":"ok"}', {"Content-Type": "application/json"})

        client_module.urlopen = fake_html_502
        assert make_client().enterprise_status() == {"status": "ok"}
        assert len(calls) == 2

        # 3b. SSE returns raw string and sends text/event-stream Accept header
        calls.clear()
        def fake_sse(request, timeout=None):  # noqa: ANN001
            calls.append({"accept": request.get_header("Accept")})
            return _HeadersResponse(b"event: status\ndata: {\"state\":\"done\"}\n\n", {"Content-Type": "text/event-stream"})

        client_module.urlopen = fake_sse
        sse_out = make_client().enterprise_ocr_prescription_events(path_params={"prescription_id": "rx-1"})
        assert sse_out == 'event: status\ndata: {"state":"done"}\n\n'
        assert calls[0]["accept"] == "text/event-stream, application/json"

        # 3c. Non-dict JSON error body guarded cleanly
        def fake_non_dict_error(request, timeout=None):  # noqa: ANN001
            raise HTTPError(request.full_url, 400, "Bad Request", {}, io.BytesIO(b'["unexpected"]'))

        client_module.urlopen = fake_non_dict_error
        with pytest.raises(client_module.SafeRxProblemDetailsError) as exc_info:
            make_client().enterprise_status()
        assert exc_info.value.status == 400
        assert isinstance(exc_info.value.problem, dict)

        # 3d. Non-idempotent review must NOT retry on 502, 504, or TimeoutError (PH-06)
        for scenario in ("502", "504", "timeout"):
            calls.clear()
            def fake_review_fail(request, timeout=None, _sc=scenario):  # noqa: ANN001
                calls.append({"sc": _sc})
                if _sc == "timeout":
                    raise TimeoutError("timed out")
                raise HTTPError(request.full_url, int(_sc), "err", {}, io.BytesIO(b"<html>err</html>"))

            client_module.urlopen = fake_review_fail
            with pytest.raises(client_module.SafeRxProblemDetailsError):
                make_client().enterprise_ocr_prescription_review(
                    path_params={"prescription_id": "rx-1"},
                    body={"complete": True},
                )
            assert len(calls) == 1, f"non-idempotent review retried on {scenario}"

        # 3e. 503 capability_unavailable and safe_to_retry=False must NOT retry (PH-06)
        for body_bytes in (
            b'{"status":503,"code":"capability_unavailable","title":"Disabled"}',
            b'{"status":503,"title":"Busy","safe_to_retry":false}',
        ):
            calls.clear()
            def fake_non_retryable(request, timeout=None, _b=body_bytes):  # noqa: ANN001
                calls.append({})
                raise HTTPError(request.full_url, 503, "Unavailable", {}, io.BytesIO(_b))

            client_module.urlopen = fake_non_retryable
            with pytest.raises(client_module.SafeRxProblemDetailsError):
                make_client().enterprise_status()
            assert len(calls) == 1
    finally:
        client_module.urlopen, client_module.time.sleep = original_urlopen, original_sleep


def test_typescript_and_csharp_sdk_runtime_resilience() -> None:
    import json
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory(prefix="saferx-sdk-resilience-") as tmp:
        tmp_dir = Path(tmp)

        # 1. TypeScript runtime resilience tests (PH-01, PH-02, PH-04, PH-06, PH-10)
        ts_client_url = (ROOT / "packages/typescript/src/client.ts").resolve().as_uri()
        ts_test = tmp_dir / "ts_resilience.mjs"
        ts_test.write_text(
            f"""import assert from "node:assert/strict";
import {{ canonicalJson, encodeMultipart, SafeRxClient, SafeRxProblemDetailsError }} from {json.dumps(ts_client_url)};

// PH-02 canonicalJson
assert.equal(canonicalJson({{ b: undefined, a: 1, z: 2, A: 3, "أ": 4 }}), '{{"A":3,"a":1,"z":2,"أ":4}}');
assert.equal(canonicalJson([1, undefined, 2]), "[1,null,2]");
assert.equal(canonicalJson({{ d: new Date("2026-12-07T00:00:00.000Z"), skip: {{ toJSON() {{ return undefined; }} }} }}), '{{"d":"2026-12-07T00:00:00.000Z"}}');

// PH-04 multipart header injection guard
const mp = encodeMultipart({{
  'k"\\r\\nX-Bad: 1\\\\': "v",
  file: {{ filename: 'a.jpg"\\r\\nX-File: 1\\\\', content: new Uint8Array([1, 2]), contentType: 'image/jpeg\\r\\nX-CT: 1"\\\\' }},
}});
const mpText = new TextDecoder().decode(mp.body);
assert.ok(!mpText.includes("\\r\\nX-Bad:"));
assert.ok(!mpText.includes("\\r\\nX-File:"));
assert.ok(!mpText.includes("\\r\\nX-CT:"));
assert.ok(mpText.includes('filename="a.jpg\\\\"X-File: 1\\\\\\\\"'));

// PH-01 HTML 502 retry on idempotent op
let calls = 0;
const clientHtml = new SafeRxClient("https://saferx.online/api/enterprise/v1", "k", "t", async () => {{
  calls++;
  if (calls === 1) return new Response("<html>502 Bad Gateway</html>", {{ status: 502, headers: {{ "Content-Type": "text/html", "Retry-After": "0" }} }});
  return new Response('{{"ok":true}}', {{ status: 200, headers: {{ "Content-Type": "application/json" }} }});
}});
assert.deepEqual(await clientHtml.request("enterprise_status"), {{ ok: true }});
assert.equal(calls, 2);

// PH-01 SSE raw string + Accept header
let seenAccept = "";
const clientSse = new SafeRxClient("https://saferx.online/api/enterprise/v1", "k", "t", async (_url, init) => {{
  seenAccept = init.headers.Accept;
  return new Response("data: hello\\n\\n", {{ status: 200, headers: {{ "Content-Type": "text/event-stream" }} }});
}});
assert.equal(await clientSse.request("enterprise_ocr_prescription_events", {{ pathParams: {{ prescription_id: "rx-1" }} }}), "data: hello\\n\\n");
assert.equal(seenAccept, "text/event-stream, application/json");

// PH-01 non-object JSON error body guard
const clientArrErr = new SafeRxClient("https://saferx.online/api/enterprise/v1", "k", "t", async () =>
  new Response('["bad"]', {{ status: 400, headers: {{ "Content-Type": "application/json" }} }}));
await assert.rejects(() => clientArrErr.request("enterprise_status"), (err) => err instanceof SafeRxProblemDetailsError && err.status === 400);

// PH-06 non-idempotent review must not retry 502/504/network error
for (const status of [502, 504]) {{
  let reviewCalls = 0;
  const c = new SafeRxClient("https://saferx.online/api/enterprise/v1", "k", "t", async () => {{
    reviewCalls++;
    return new Response("<html>err</html>", {{ status }});
  }});
  await assert.rejects(() => c.request("enterprise_ocr_prescription_review", {{ pathParams: {{ prescription_id: "rx-1" }}, body: {{ complete: true }} }}), SafeRxProblemDetailsError);
  assert.equal(reviewCalls, 1);
}}

// PH-06 503 capability_unavailable & safe_to_retry=false must not retry
for (const body of ['{{"status":503,"code":"capability_unavailable"}}', '{{"status":503,"safe_to_retry":false}}']) {{
  let n = 0;
  const c = new SafeRxClient("https://saferx.online/api/enterprise/v1", "k", "t", async () => {{
    n++;
    return new Response(body, {{ status: 503, headers: {{ "Content-Type": "application/json" }} }});
  }});
  await assert.rejects(() => c.request("enterprise_status"), SafeRxProblemDetailsError);
  assert.equal(n, 1);
}}

// PH-06 AbortSignal rethrows natively without retrying
const ac = new AbortController();
let abortCalls = 0;
const cAbort = new SafeRxClient("https://saferx.online/api/enterprise/v1", "k", "t", async () => {{
  abortCalls++;
  ac.abort(new DOMException("aborted", "AbortError"));
  throw ac.signal.reason;
}});
await assert.rejects(() => cAbort.request("enterprise_status", {{ signal: ac.signal }}), (err) => !(err instanceof SafeRxProblemDetailsError) && err.name === "AbortError");
assert.equal(abortCalls, 1);
""",
            encoding="utf-8",
        )
        ts_run = subprocess.run(["node", str(ts_test)], capture_output=True, text=True)
        if ts_run.returncode != 0:
            ts_run = subprocess.run(["node", "--experimental-transform-types", str(ts_test)], capture_output=True, text=True)
        assert ts_run.returncode == 0, f"TypeScript resilience test failed:\n{ts_run.stdout}\n{ts_run.stderr}"

        # 2. C# runtime resilience tests (PH-01, PH-04, PH-06, PH-10)
        cs_dir = tmp_dir / "cs_resilience"
        cs_dir.mkdir()
        cs_client_path = str((ROOT / "packages/csharp/SafeRxClient.cs").resolve())
        (cs_dir / "ResilienceHarness.csproj").write_text(
            f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net8.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <TreatWarningsAsErrors>true</TreatWarningsAsErrors>
  </PropertyGroup>
  <ItemGroup>
    <Compile Include="{cs_client_path}" Link="SafeRxClient.cs" />
  </ItemGroup>
</Project>
""",
            encoding="utf-8",
        )
        (cs_dir / "Program.cs").write_text(
            r"""using System.Net;
using System.Text;
using System.Text.Json;
using SafeRx;

// PH-01: SafeRxProblemDetailsException non-string detail guard
var nonStringDetail = JsonSerializer.Deserialize<JsonElement>("{\"detail\":123,\"title\":\"FallbackTitle\"}");
var ex1 = new SafeRxProblemDetailsException(HttpStatusCode.BadRequest, nonStringDetail);
if (ex1.Message != "FallbackTitle") throw new Exception($"Expected FallbackTitle, got {ex1.Message}");

// PH-04: MultipartEncoder header injection guard
var (mpBytes, _) = MultipartEncoder.Encode(new Dictionary<string, object>
{
    ["field\"\r\nX-Bad: 1\\"] = "v",
    ["file"] = new MultipartFilePart("rx.jpg\"\r\nX-File: 1\\", new byte[] { 1, 2 }, "image/jpeg\r\nX-CT: 1\"\\"),
});
var mpText = Encoding.UTF8.GetString(mpBytes);
if (mpText.Contains("\r\nX-Bad:") || mpText.Contains("\r\nX-File:") || mpText.Contains("\r\nX-CT:"))
    throw new Exception("Multipart header injection not sanitized");

// PH-01: HTML 502 retries cleanly on idempotent op
var htmlCalls = 0;
using (var http = new HttpClient(new DelegateHandler(_ =>
{
    htmlCalls++;
    if (htmlCalls == 1)
    {
        var resp = new HttpResponseMessage(HttpStatusCode.BadGateway)
        {
            Content = new StringContent("<html>502 Bad Gateway</html>", Encoding.UTF8, "text/html"),
        };
        resp.Headers.TryAddWithoutValidation("Retry-After", "0");
        return Task.FromResult(resp);
    }
    return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
    {
        Content = new StringContent("{\"ok\":true}", Encoding.UTF8, "application/json"),
    });
})))
{
    var client = new SafeRxClient(http, new Uri("https://saferx.online/api/enterprise/v1"), "k");
    var el = await client.RequestAsync("enterprise_status");
    if (!el.GetProperty("ok").GetBoolean() || htmlCalls != 2) throw new Exception("HTML 502 retry failed");
}

// PH-01: SSE returns JsonValueKind.String from RequestAsync and raw text from RequestTextAsync
string? seenAccept = null;
using (var http = new HttpClient(new DelegateHandler(req =>
{
    seenAccept = string.Join(", ", req.Headers.GetValues("Accept"));
    return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
    {
        Content = new StringContent("data: ok\n\n", Encoding.UTF8, "text/event-stream"),
    });
})))
{
    var client = new SafeRxClient(http, new Uri("https://saferx.online/api/enterprise/v1"), "k");
    var el = await client.RequestAsync("enterprise_ocr_prescription_events", pathParams: new Dictionary<string, string> { ["prescription_id"] = "rx-1" });
    if (el.ValueKind != JsonValueKind.String || el.GetString() != "data: ok\n\n") throw new Exception("SSE JsonElement mismatch");
    if (seenAccept != "text/event-stream, application/json") throw new Exception($"Unexpected Accept: {seenAccept}");
    var rawText = await client.RequestTextAsync("enterprise_ocr_prescription_events", pathParams: new Dictionary<string, string> { ["prescription_id"] = "rx-1" });
    if (rawText != "data: ok\n\n") throw new Exception("RequestTextAsync mismatch");
}

// PH-06: non-idempotent review must not retry 502/504 or timeout; 503 capability_unavailable must not retry
var reviewCalls = 0;
using (var http = new HttpClient(new DelegateHandler(_ =>
{
    reviewCalls++;
    return Task.FromResult(new HttpResponseMessage(HttpStatusCode.BadGateway)
    {
        Content = new StringContent("<html>502</html>", Encoding.UTF8, "text/html"),
    });
})))
{
    var client = new SafeRxClient(http, new Uri("https://saferx.online/api/enterprise/v1"), "k");
    try
    {
        await client.RequestAsync("enterprise_ocr_prescription_review", body: new { complete = true }, pathParams: new Dictionary<string, string> { ["prescription_id"] = "rx-1" });
        throw new Exception("Expected exception");
    }
    catch (SafeRxProblemDetailsException) { }
    if (reviewCalls != 1) throw new Exception($"Review retried: {reviewCalls}");
}

var capCalls = 0;
using (var http = new HttpClient(new DelegateHandler(_ =>
{
    capCalls++;
    return Task.FromResult(new HttpResponseMessage(HttpStatusCode.ServiceUnavailable)
    {
        Content = new StringContent("{\"status\":503,\"code\":\"capability_unavailable\"}", Encoding.UTF8, "application/json"),
    });
})))
{
    var client = new SafeRxClient(http, new Uri("https://saferx.online/api/enterprise/v1"), "k");
    try
    {
        await client.RequestAsync("enterprise_status");
        throw new Exception("Expected exception");
    }
    catch (SafeRxProblemDetailsException) { }
    if (capCalls != 1) throw new Exception($"capability_unavailable retried: {capCalls}");
}

// PH-10: TaskCanceledException timeout retries on idempotent op when not caller-cancelled
var timeoutCalls = 0;
using (var http = new HttpClient(new DelegateHandler(_ =>
{
    timeoutCalls++;
    if (timeoutCalls == 1) throw new TaskCanceledException("HttpClient timeout");
    return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
    {
        Content = new StringContent("{\"ok\":true}", Encoding.UTF8, "application/json"),
    });
})))
{
    var client = new SafeRxClient(http, new Uri("https://saferx.online/api/enterprise/v1"), "k");
    var el = await client.RequestAsync("enterprise_status");
    if (!el.GetProperty("ok").GetBoolean() || timeoutCalls != 2) throw new Exception("Timeout retry failed");
}

sealed class DelegateHandler : HttpMessageHandler
{
    private readonly Func<HttpRequestMessage, Task<HttpResponseMessage>> _fn;
    public DelegateHandler(Func<HttpRequestMessage, Task<HttpResponseMessage>> fn) => _fn = fn;
    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) => _fn(request);
}
""",
            encoding="utf-8",
        )
        cs_run = subprocess.run(
            ["dotnet", "run", "--project", str(cs_dir / "ResilienceHarness.csproj")],
            capture_output=True, text=True,
        )
        assert cs_run.returncode == 0, f"C# resilience test failed:\n{cs_run.stdout}\n{cs_run.stderr}"


def test_python_sdk_retry_discipline() -> None:
    """Retry discipline, identical in all three SDKs (S3b, 2026-12-19).

    (a) A ``quota.exceeded`` 429 is final: retrying cannot succeed before the quota
        window resets, so the SDK must not spend more attempts on it. A ``rate_limited``
        429 is transient and is retried.
    (b) Every attempt of one logical POST carries the same ``Idempotency-Key`` (generated
        once when the caller supplies none), so a retry after a timeout whose first attempt
        actually completed is de-duplicated by the server and never charged twice. A new
        call gets a new key; a caller-supplied key is sent verbatim; a GET carries none.
    (c) ``Retry-After`` (delta-seconds) is honoured exactly and clamped to the 60 s cap,
        so an epoch-looking value cannot produce a multi-year sleep.
    TypeScript also applies a default per-attempt timeout (signal present without one).
    """
    import io
    import json
    from urllib.error import HTTPError

    import pytest
    import saferx_pharma.client as client_module

    class _Response:
        def __init__(self, payload: bytes) -> None:
            self._payload = payload
            self.headers = {"Content-Type": "application/json"}

        def read(self) -> bytes:
            return self._payload

        def __enter__(self) -> "_Response":
            return self

        def __exit__(self, *_: object) -> None:
            return None

    def http_error(request, status: int, body: dict, headers: dict[str, str] | None = None) -> HTTPError:  # noqa: ANN001
        return HTTPError(request.full_url, status, "err", headers or {}, io.BytesIO(json.dumps(body).encode()))

    keys: list[str | None] = []
    sleeps: list[float] = []

    def make_client():
        return client_module.SafeRxClient(base_url="https://saferx.online/api/enterprise/v1", api_key="k")

    original_urlopen, original_sleep = client_module.urlopen, client_module.time.sleep
    client_module.time.sleep = lambda seconds: sleeps.append(seconds)
    try:
        # (a) quota.exceeded is final; rate_limited is retried.
        attempts = {"n": 0}

        def quota_exceeded(request, timeout=None):  # noqa: ANN001
            attempts["n"] += 1
            raise http_error(request, 429, {"status": 429, "code": "quota.exceeded"}, {"Retry-After": "1"})

        client_module.urlopen = quota_exceeded
        with pytest.raises(client_module.SafeRxProblemDetailsError) as quota_error:
            make_client().enterprise_status()
        assert quota_error.value.problem["code"] == "quota.exceeded"
        assert attempts["n"] == 1, "quota.exceeded must not be retried"

        for code, status in FINAL_PROBLEM_CODES.items():
            attempts["n"] = 0

            def final_code(request, timeout=None, _c=code, _s=status):  # noqa: ANN001
                attempts["n"] += 1
                raise http_error(request, _s, {"status": _s, "code": _c}, {"Retry-After": "0"})

            client_module.urlopen = final_code
            with pytest.raises(client_module.SafeRxProblemDetailsError):
                make_client().enterprise_status()
            assert attempts["n"] == 1, f"{code} must not be retried"

        attempts["n"] = 0

        def rate_limited_once(request, timeout=None):  # noqa: ANN001
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise http_error(request, 429, {"status": 429, "code": "rate_limited"}, {"Retry-After": "0"})
            return _Response(b'{"ok":true}')

        client_module.urlopen = rate_limited_once
        assert make_client().enterprise_status() == {"ok": True}
        assert attempts["n"] == 2

        # (b) one key per logical POST, reused across a timeout and a 503 retry.
        def flaky_then_ok(request, timeout=None):  # noqa: ANN001
            keys.append(request.get_header("Idempotency-key"))
            if len(keys) % 3 == 1:
                raise TimeoutError("timed out")
            if len(keys) % 3 == 2:
                raise http_error(request, 503, {"status": 503}, {"Retry-After": "0"})
            return _Response(b'{"ok":true}')

        client_module.urlopen = flaky_then_ok
        resolve_body = {"medications": [{"input_text": "Augmentin 1g"}]}
        make_client().enterprise_registry_resolve(body=resolve_body)
        make_client().enterprise_registry_resolve(body=resolve_body)
        first, second = keys[:3], keys[3:6]
        assert first[0] and len(set(first)) == 1, f"retries of one call must reuse its key: {first}"
        assert second[0] and len(set(second)) == 1
        assert first[0] != second[0], "two logical calls must not share a key"
        keys.clear()
        make_client().enterprise_registry_resolve(body=resolve_body, idempotency_key="caller-key-0001")
        assert keys == ["caller-key-0001"] * 3

        keys.clear()

        def record_get(request, timeout=None):  # noqa: ANN001
            keys.append(request.get_header("Idempotency-key"))
            return _Response(b'{"ok":true}')

        client_module.urlopen = record_get
        make_client().enterprise_status()
        assert keys == [None], "a GET carries no Idempotency-Key"

        # (c) Retry-After honoured exactly, clamped to the cap.
        for header, expected in (("2", 2.0), ("1766000000", 60.0)):
            sleeps.clear()
            attempts["n"] = 0

            def limited_then_ok(request, timeout=None, _h=header):  # noqa: ANN001
                attempts["n"] += 1
                if attempts["n"] == 1:
                    raise http_error(request, 429, {"status": 429, "code": "rate_limited"}, {"Retry-After": _h})
                return _Response(b'{"ok":true}')

            client_module.urlopen = limited_then_ok
            make_client().enterprise_status()
            assert sleeps == [expected], f"Retry-After {header}: slept {sleeps}"
    finally:
        client_module.urlopen, client_module.time.sleep = original_urlopen, original_sleep


def test_typescript_sdk_retry_discipline() -> None:
    """The TypeScript half of the retry discipline above, plus the default timeout."""
    import json
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory(prefix="saferx-sdk-retry-") as tmp:
        tmp_dir = Path(tmp)
        ts_client_url = (ROOT / "packages/typescript/src/client.ts").resolve().as_uri()
        ts_test = tmp_dir / "ts_retry.mjs"
        ts_test.write_text(
            f"""import assert from "node:assert/strict";
import {{ SafeRxClient, SafeRxProblemDetailsError }} from {json.dumps(ts_client_url)};

// SSE: the per-attempt timeout covers only the wait for headers. A fetch that honours its
// signal (like the real one) streams for 150 ms against a 50 ms timeout and must complete.
let sseCalls = 0;
const sse = new SafeRxClient("https://saferx.online/api/enterprise/v1", "k", "t", async (_url, init) => {{
  sseCalls++;
  const chunks = ["event: status\\ndata: 1\\n\\n", "event: status\\ndata: 2\\n\\n"];
  const stream = new ReadableStream({{
    start(controller) {{
      init.signal.addEventListener("abort", () => controller.error(init.signal.reason), {{ once: true }});
      controller.enqueue(new TextEncoder().encode(chunks[0]));
      setTimeout(() => {{ if (!init.signal.aborted) {{ controller.enqueue(new TextEncoder().encode(chunks[1])); controller.close(); }} }}, 150);
    }},
  }});
  return new Response(stream, {{ status: 200, headers: {{ "Content-Type": "text/event-stream" }} }});
}}, 50);
assert.equal(await sse.request("enterprise_ocr_prescription_events", {{ pathParams: {{ prescription_id: "rx-1" }} }}), "event: status\\ndata: 1\\n\\nevent: status\\ndata: 2\\n\\n");
assert.equal(sseCalls, 1, "an SSE stream longer than the timeout must not be aborted and retried");

// Record retry sleeps without waiting: the SDK's sleep() uses the global setTimeout.
const delays = [];
globalThis.setTimeout = (fn, ms) => {{ delays.push(ms); queueMicrotask(fn); return 0; }};
const base = "https://saferx.online/api/enterprise/v1";
const json = (status, body, headers = {{}}) => new Response(JSON.stringify(body), {{ status, headers: {{ "Content-Type": "application/json", ...headers }} }});

// (a)
let n = 0;
const quota = new SafeRxClient(base, "k", "t", async () => {{ n++; return json(429, {{ status: 429, code: "quota.exceeded" }}, {{ "Retry-After": "1" }}); }});
await assert.rejects(() => quota.request("enterprise_status"), (err) => err instanceof SafeRxProblemDetailsError && err.problem.code === "quota.exceeded");
assert.equal(n, 1, "quota.exceeded must not be retried");
for (const [code, status] of Object.entries({json.dumps(FINAL_PROBLEM_CODES)})) {{
  n = 0;
  const c = new SafeRxClient(base, "k", "t", async () => {{ n++; return json(status, {{ status, code }}, {{ "Retry-After": "0" }}); }});
  await assert.rejects(() => c.request("enterprise_status"), SafeRxProblemDetailsError);
  assert.equal(n, 1, `${{code}} must not be retried`);
}}

// timeoutMs must be a positive finite number.
for (const bad of [0, -1, NaN, Infinity]) assert.throws(() => new SafeRxClient(base, "k", "t", fetch, bad), RangeError);
n = 0;
const rate = new SafeRxClient(base, "k", "t", async () => (++n === 1 ? json(429, {{ status: 429, code: "rate_limited" }}, {{ "Retry-After": "0" }}) : json(200, {{ ok: true }})));
assert.deepEqual(await rate.request("enterprise_status"), {{ ok: true }});
assert.equal(n, 2);

// (b)
const keys = [];
const flaky = new SafeRxClient(base, "k", "t", async (_url, init) => {{
  keys.push(init.headers["Idempotency-Key"]);
  if (keys.length % 3 === 1) throw new TypeError("fetch failed");
  if (keys.length % 3 === 2) return json(503, {{ status: 503 }}, {{ "Retry-After": "0" }});
  return json(200, {{ ok: true }});
}});
const body = {{ medications: [{{ input_text: "Augmentin 1g" }}] }};
await flaky.request("enterprise_registry_resolve", {{ body }});
await flaky.request("enterprise_registry_resolve", {{ body }});
const first = keys.slice(0, 3), second = keys.slice(3, 6);
assert.ok(first[0] && new Set(first).size === 1, `retries must reuse one key: ${{first}}`);
assert.ok(second[0] && new Set(second).size === 1);
assert.notEqual(first[0], second[0]);
keys.length = 0;
await flaky.request("enterprise_registry_resolve", {{ body, idempotencyKey: "caller-key-0001" }});
assert.deepEqual(keys, ["caller-key-0001", "caller-key-0001", "caller-key-0001"]);
let getKey = "unset", getSignal;
const getter = new SafeRxClient(base, "k", "t", async (_url, init) => {{ getKey = init.headers["Idempotency-Key"]; getSignal = init.signal; return json(200, {{ ok: true }}); }});
await getter.request("enterprise_status");
assert.equal(getKey, undefined, "a GET carries no Idempotency-Key");
assert.ok(getSignal instanceof AbortSignal, "a default per-attempt timeout applies without a caller signal");

// (c)
for (const [header, expectedMs] of [["2", 2000], ["1766000000", 60000]]) {{
  delays.length = 0; n = 0;
  const c = new SafeRxClient(base, "k", "t", async () => (++n === 1 ? json(429, {{ status: 429, code: "rate_limited" }}, {{ "Retry-After": header }}) : json(200, {{ ok: true }})));
  await c.request("enterprise_status");
  assert.deepEqual(delays, [expectedMs], `Retry-After ${{header}}: slept ${{delays}}`);
}}
""",
            encoding="utf-8",
        )
        ts_run = subprocess.run(["node", str(ts_test)], capture_output=True, text=True)
        if ts_run.returncode != 0:
            ts_run = subprocess.run(["node", "--experimental-transform-types", str(ts_test)], capture_output=True, text=True)
        assert ts_run.returncode == 0, f"TypeScript retry discipline failed:\n{ts_run.stdout}\n{ts_run.stderr}"


def test_csharp_sdk_retry_discipline() -> None:
    """The C# half of the retry discipline above."""
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory(prefix="saferx-sdk-retry-") as tmp:
        tmp_dir = Path(tmp)
        cs_dir = tmp_dir / "cs_retry"
        cs_dir.mkdir()
        cs_client_path = str((ROOT / "packages/csharp/SafeRxClient.cs").resolve())
        (cs_dir / "RetryHarness.csproj").write_text(
            f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net8.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <TreatWarningsAsErrors>true</TreatWarningsAsErrors>
  </PropertyGroup>
  <ItemGroup>
    <Compile Include="{cs_client_path}" Link="SafeRxClient.cs" />
  </ItemGroup>
</Project>
""",
            encoding="utf-8",
        )
        (cs_dir / "Program.cs").write_text(
            r"""using System.Net;
using System.Net.Http.Headers;
using System.Reflection;
using System.Text;
using SafeRx;

static HttpResponseMessage Json(HttpStatusCode status, string body, string? retryAfter = null)
{
    var response = new HttpResponseMessage(status) { Content = new StringContent(body, Encoding.UTF8, "application/json") };
    if (retryAfter is not null) response.Headers.TryAddWithoutValidation("Retry-After", retryAfter);
    return response;
}
var baseUri = new Uri("https://saferx.online/api/enterprise/v1");

// (a) quota.exceeded is final.
var quotaCalls = 0;
using (var http = new HttpClient(new DelegateHandler(_ => { quotaCalls++; return Task.FromResult(Json(HttpStatusCode.TooManyRequests, "{\"status\":429,\"code\":\"quota.exceeded\"}", "1")); })))
{
    try { await new SafeRxClient(http, baseUri, "k").RequestAsync("enterprise_status"); throw new Exception("expected quota error"); }
    catch (SafeRxProblemDetailsException) { }
    if (quotaCalls != 1) throw new Exception($"quota.exceeded retried: {quotaCalls} calls");
}

foreach (var (code, status) in new[] { ("quota.exceeded", 429), ("quota_exceeded", 429), ("quota_reservation_required", 429), ("kill_switch_active", 503), ("quota.kill_switch_active", 503), ("quota_mode_unsupported", 503), ("config_invalid", 503), ("capability_unavailable", 503) })
{
    var calls = 0;
    using var http = new HttpClient(new DelegateHandler(_ => { calls++; return Task.FromResult(Json((HttpStatusCode)status, $"{{\"status\":{status},\"code\":\"{code}\"}}", "0")); }));
    try { await new SafeRxClient(http, baseUri, "k").RequestAsync("enterprise_status"); throw new Exception($"expected {code} error"); }
    catch (SafeRxProblemDetailsException) { }
    if (calls != 1) throw new Exception($"{code} retried: {calls} calls");
}

// A timeout on the last attempt surfaces as the 503 problem (as in Python/TypeScript);
// the caller's own cancellation still propagates as cancellation.
var timeoutCalls = 0;
using (var http = new HttpClient(new DelegateHandler(_ => { timeoutCalls++; throw new TaskCanceledException("HttpClient timeout"); })))
{
    try { await new SafeRxClient(http, baseUri, "k").RequestAsync("enterprise_status"); throw new Exception("expected timeout problem"); }
    catch (SafeRxProblemDetailsException problem) when ((int)problem.StatusCode == 503) { }
    if (timeoutCalls != 3) throw new Exception($"timeout attempts: {timeoutCalls}");
}
using (var cts = new CancellationTokenSource())
using (var http = new HttpClient(new DelegateHandler(_ => { cts.Cancel(); throw new TaskCanceledException("caller cancelled"); })))
{
    try { await new SafeRxClient(http, baseUri, "k").RequestAsync("enterprise_status", cancellationToken: cts.Token); throw new Exception("expected cancellation"); }
    catch (OperationCanceledException) { }
}

// (b) one key per logical POST, reused across a network failure and a 503.
var keys = new List<string?>();
using (var http = new HttpClient(new DelegateHandler(request =>
{
    keys.Add(request.Headers.TryGetValues("Idempotency-Key", out var values) ? values.Single() : null);
    if (keys.Count % 3 == 1) throw new HttpRequestException("connection reset");
    if (keys.Count % 3 == 2) return Task.FromResult(Json(HttpStatusCode.ServiceUnavailable, "{\"status\":503}", "0"));
    return Task.FromResult(Json(HttpStatusCode.OK, "{\"ok\":true}"));
})))
{
    var client = new SafeRxClient(http, baseUri, "k");
    var body = new { medications = new[] { new { input_text = "Augmentin 1g" } } };
    await client.RequestAsync("enterprise_registry_resolve", body);
    await client.RequestAsync("enterprise_registry_resolve", body);
    var first = keys.Take(3).ToList();
    var second = keys.Skip(3).Take(3).ToList();
    if (first[0] is null || first.Distinct().Count() != 1) throw new Exception("retries of one call must reuse its key: " + string.Join(",", first));
    if (second[0] is null || second.Distinct().Count() != 1) throw new Exception("second call keys differ across retries");
    if (first[0] == second[0]) throw new Exception("two logical calls share a key");
    keys.Clear();
    await client.RequestAsync("enterprise_registry_resolve", body, idempotencyKey: "caller-key-0001");
    if (keys.Count != 3 || keys.Any(k => k != "caller-key-0001")) throw new Exception("caller key not sent verbatim: " + string.Join(",", keys));
}
string? getKey = "unset";
using (var http = new HttpClient(new DelegateHandler(request =>
{
    getKey = request.Headers.TryGetValues("Idempotency-Key", out var values) ? values.Single() : null;
    return Task.FromResult(Json(HttpStatusCode.OK, "{\"ok\":true}"));
})))
{
    await new SafeRxClient(http, baseUri, "k").RequestAsync("enterprise_status");
    if (getKey is not null) throw new Exception("a GET carries no Idempotency-Key");
}

// (c) Retry-After honoured exactly and clamped to the 60 s cap.
var delay = typeof(SafeRxClient).GetMethod("RetryDelaySeconds", BindingFlags.NonPublic | BindingFlags.Static)!;
foreach (var (header, expected) in new[] { ("2", 2.0), ("1766000000", 60.0) })
{
    var seconds = (double)delay.Invoke(null, new object?[] { RetryConditionHeaderValue.Parse(header), 0 })!;
    if (seconds != expected) throw new Exception($"Retry-After {header}: delay {seconds}, expected {expected}");
}

sealed class DelegateHandler : HttpMessageHandler
{
    private readonly Func<HttpRequestMessage, Task<HttpResponseMessage>> _fn;
    public DelegateHandler(Func<HttpRequestMessage, Task<HttpResponseMessage>> fn) => _fn = fn;
    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) => _fn(request);
}
""",
            encoding="utf-8",
        )
        cs_run = subprocess.run(
            ["dotnet", "run", "--project", str(cs_dir / "RetryHarness.csproj")],
            capture_output=True, text=True,
        )
        assert cs_run.returncode == 0, f"C# retry discipline failed:\n{cs_run.stdout}\n{cs_run.stderr}"


def test_supply_chain_allergy_schemas_postman_and_ci_hardening() -> None:
    import json
    import re

    # PH-03: Postman does not double-encode pathname
    postman_text = (ROOT / "postman/SafeRx-Enterprise-API.postman_collection.json").read_text(encoding="utf-8")
    assert "encodeURI(parsed.pathname)" not in postman_text
    assert "const path = parsed.pathname;" in postman_text

    # PH-05: SLSA v1 provenance structure
    provenance = json.loads((ROOT / "packages/provenance.intoto.json").read_text(encoding="utf-8"))
    assert provenance["_type"] == "https://in-toto.io/Statement/v1"
    assert provenance["predicateType"] == "https://slsa.dev/provenance/v1"
    predicate = provenance["predicate"]
    assert set(predicate) == {"buildDefinition", "runDetails"}
    assert predicate["buildDefinition"]["buildType"].startswith("https://")
    assert predicate["buildDefinition"]["resolvedDependencies"]
    assert predicate["runDetails"]["builder"]["id"].startswith("https://")
    assert predicate["runDetails"]["metadata"]["invocationId"]

    # PH-07: Flattened closed Allergy schemas (no allOf)
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text(encoding="utf-8"))
    schemas = components["components"]["schemas"]
    for name in ("AllergyReferenceEnvelope", "AllergyFamilyList", "AllergyResolutionResponse", "AllergySubstanceList"):
        schema = schemas[name]
        assert schema["type"] == "object", name
        assert schema["additionalProperties"] is False, name
        assert "allOf" not in schema, name

    # PH-10: TS package.json types export + lockfile version sync
    release = yaml.safe_load((ROOT / "release/current.yaml").read_text(encoding="utf-8"))
    ts_pkg = json.loads((ROOT / "packages/typescript/package.json").read_text(encoding="utf-8"))
    ts_lock = json.loads((ROOT / "packages/typescript/package-lock.json").read_text(encoding="utf-8"))
    assert ts_pkg["exports"]["."]["types"] == "./dist/client.d.ts"
    assert ts_pkg["version"] == str(release["release_version"])
    assert ts_lock["version"] == str(release["release_version"])
    assert ts_lock["packages"][""]["version"] == str(release["release_version"])

    # PH-08: Workflows SHA-pinned, sdk-publish.yml filename & split jobs preserved, docs-publish fetch-depth: 0
    workflows_dir = ROOT / ".github/workflows"
    assert (workflows_dir / "sdk-publish.yml").is_file()
    sha_re = re.compile(r"uses:\s*[^@\s]+@([0-9a-f]{40})\b")
    for wf_path in sorted(workflows_dir.glob("*.yml")):
        text = wf_path.read_text(encoding="utf-8")
        for line in text.splitlines():
            if "uses:" in line and not line.lstrip().startswith("#"):
                assert sha_re.search(line), f"unpinned action in {wf_path.name}: {line.strip()}"
    docs_wf = (workflows_dir / "docs-publish.yml").read_text(encoding="utf-8")
    assert "fetch-depth: 0" in docs_wf
    sdk_wf = yaml.safe_load((workflows_dir / "sdk-publish.yml").read_text(encoding="utf-8"))
    assert {"validate", "publish-pypi", "publish-npm", "publish-nuget", "github-release"} <= set(sdk_wf["jobs"])
    sdk_wf_text = (workflows_dir / "sdk-publish.yml").read_text(encoding="utf-8")
    assert "npm ci" in sdk_wf_text and "npm install\n" not in sdk_wf_text
    for asset in ("packages/sbom.cdx.json", "packages/provenance.intoto.json", "packages/release-manifest.json"):
        assert asset in sdk_wf_text
    preflight_wf = yaml.safe_load((workflows_dir / "public-release-preflight.yml").read_text(encoding="utf-8"))
    preflight_on = preflight_wf.get("on") or preflight_wf.get(True)
    for event in ("pull_request", "push"):
        paths = preflight_on[event]["paths"]
        assert "llms.txt" in paths and "CITATION.cff" in paths


def test_ocr_winner_carries_product_tier() -> None:
    text = (ROOT / "openapi/components.yaml").read_text()
    winner = text[text.index("              winner:"):text.index("              ocr_candidates:")]
    assert "product_tier:" in winner and "EnterpriseSafetyProductTier" in winner


def test_3_7_0_resolve_echo_alternatives_trim_and_mcp_result_wording() -> None:
    schemas = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())["components"]["schemas"]
    # Resolve echoes the caller's id on each item: optional, string or null.
    resolution = schemas["MedicationResolution"]
    assert "client_medication_id" not in resolution["required"]
    assert resolution["properties"]["client_medication_id"]["type"] == ["string", "null"]
    # A candidate may carry no single product, so its sfrx_id is nullable and not required.
    candidate = resolution["properties"]["candidates"]["items"]
    assert "sfrx_id" not in candidate["required"]
    assert candidate["properties"]["sfrx_id"]["type"] == ["string", "null"]
    # An unusable entry is a documented 422 naming medications[i].
    assert "medications[i]" in schemas["MedicationResolutionRequest"]["description"]
    operations = yaml.safe_load((ROOT / "openapi/enterprise-v1.yaml").read_text())["paths"]
    assert "medications[i]" in operations["/registry/resolve"]["post"]["description"]
    for name in ("RegistryGenericEquivalentItem", "RegistryTherapeuticPeerItem"):
        assert not {"primary_name", "package"} & set(schemas[name]["properties"])
    # MCP docs: text content carries the result, no OAuth promise, POST-only, no stdio server.
    doc = (ROOT / "fern/docs/pages/ai-integration/mcp-server.mdx").read_text()
    assert "short human-readable status only" not in doc
    assert "compact JSON" in doc and "readOnlyHint: false" in doc
    assert "OAuth/OIDC is the preferred" not in doc and "OIDC" not in doc
    assert "- Methods:" not in doc and "stdio server" in doc


def test_3_7_0_docs_blackbox_fixes_stay_fixed() -> None:
    import re

    pages = ROOT / "fern/docs/pages"
    docs = [ROOT / "README.md", *ROOT.glob("packages/*/README.md"), *pages.rglob("*.mdx")]
    # The signing guide hashes fixed example bytes (digest asserted elsewhere), so it keeps its literal.
    docs = [d for d in docs if d.name != "changelog.mdx" and d != pages / "authentication/overview.mdx"]
    # The opaque attribution watermark header is documented where response headers are.
    assert "X-SafeRx-Watermark" in (pages / "authentication/rate-limits.mdx").read_text()
    # SRX-101-000042 does not exist in production; docs must not use it as a product id.
    # Docs code blocks never hard-code an idempotency key: a fixed key conflicts the moment
    # a second request (or an edited body) reuses it.
    literal = re.compile(r"""(?:idempotency_key\s*[=:]\s*|idempotencyKey\s*[=:]\s*|"idempotency_key":\s*)"(?!<)[^"]*\"""")
    for doc in docs:
        text = doc.read_text()
        # Neither synthetic fixture id exists in production.
        assert "SRX-101-000042" not in text and "SRX-101-000043" not in text, doc
        assert not literal.search(text), (doc, literal.search(text).group(0))
    # The documented product-detail example id lives in one place: a real, active product.
    assert 'sfrx_id": "SRX-010-000058"' in (pages / "sdks/csharp.mdx").read_text().replace('["sfrx_id"] = "', 'sfrx_id": "')
    assert "sfrx_id: \"SRX-010-000058\"" in (pages / "sdks/typescript.mdx").read_text()
    assert '"sfrx_id": "SRX-010-000058"' in (pages / "ai-integration/mcp-server.mdx").read_text()


def test_3_8_0_mcp_keys_and_bearer_are_documented() -> None:
    pages = ROOT / "fern/docs/pages"
    doc = (pages / "ai-integration/mcp-server.mdx").read_text()
    # The signed key is no longer described as the only MCP credential.
    assert "only credential" not in doc
    assert "Authorization: Bearer" in doc and "API_KEY_PRESENTATION_NOT_ALLOWED" in doc
    # An MCP key is refused on REST, and the refusal codes are documented.
    assert "API_KEY_NOT_ENTITLED" in doc and "never works on the REST API" in doc
    guide = (pages / "ai-integration/connect-ai-tools.mdx").read_text()
    for needle in ("bearer_token_env_var", "claude mcp add", "authorization_token", "server_url"):
        assert needle in guide
    assert "ai-integration/connect-ai-tools.mdx" in (ROOT / "fern/docs.yml").read_text()
    # The public signed-header name is the one the gateway reads.
    spec = (ROOT / "openapi/enterprise-v1.yaml").read_text()
    assert "name: X-SafeRx-API-Key" in spec and "name: X-SafeRx-Key" not in spec
    # The server is stateless: GET shares the authentication rules but is not a call method.
    assert "`GET` behaves the same" not in doc and "`GET` uses the same" in doc
    assert "anthropic-beta: mcp-client-2025-11-20" in guide and "mcp_toolset" in guide


def test_3_9_0_mcp_oauth_is_documented() -> None:
    pages = ROOT / "fern/docs/pages"
    doc = (pages / "ai-integration/mcp-server.mdx").read_text()
    for needle in ("resource_metadata", "mcp:connect", "offline_access", "S256",
                   "mcp.token_invalid", "mcp.no_organization", "https://saferx.online/realms/saferx",
                   "error=\"invalid_token\""):
        assert needle in doc
    guide = (pages / "ai-integration/connect-ai-tools.mdx").read_text()
    assert "Sign in with OAuth" in guide and "Connected AI apps" in guide
    # No tool is claimed as verified until its connector test has passed.
    for host in ("claude.ai", "ChatGPT", "Cursor"):
        assert host not in guide.split("## Connect with an MCP key")[0]


def test_4_5_0_sdk_transport_and_input_security_guards() -> None:
    import pytest
    import saferx_pharma.client as client_module

    # Non-HTTPS, userinfo, query, and fragment base URLs must be rejected upfront.
    for bad_url in (
        "http://saferx.online/api/enterprise/v1",
        "https://user:pass@saferx.online/api/enterprise/v1",
        "https://saferx.online/api/enterprise/v1?x=1",
        "https://saferx.online/api/enterprise/v1?",
        "https://saferx.online/api/enterprise/v1#frag",
        "https://saferx.online/api/enterprise/v1#",
        "https://saferx.online/api\r\n/v1",
    ):
        with pytest.raises(ValueError):
            client_module.SafeRxClient(base_url=bad_url, api_key="k")

    # CRLF and non-ASCII header injection must be rejected upfront.
    for bad_key in ("", "bad\r\nkey", "bad key", "k\u00e9"):
        with pytest.raises(ValueError):
            client_module.SafeRxClient(base_url="https://saferx.online/api/enterprise/v1", api_key=bad_key)

    client = client_module.SafeRxClient(base_url="https://saferx.online/api/enterprise/v1", api_key="DUMMY_PLACEHOLDER_KEY")
    assert "DUMMY_PLACEHOLDER_KEY" not in repr(client)
    assert "<redacted>" in repr(client)

    with pytest.raises(ValueError):
        client.request("enterprise_registry_product_detail", path_params={})
    for bad_param in ("", ".", "..", "a/b", "a\\b", "a\x00b"):
        with pytest.raises(ValueError):
            client.request("enterprise_registry_product_detail", path_params={"sfrx_id": bad_param})

    with pytest.raises(ValueError):
        client.request("enterprise_registry_search", query={"q": "amox", "locale": "en"}, idempotency_key="ok\r\nInjected: 1")

    # 3xx responses must be refused immediately (never following redirects with signed headers).
    class _RedirectResponse:
        status = 302
        headers = {"Location": "https://evil.example/steal"}

        def read(self) -> bytes:
            return b""

        def __enter__(self) -> "_RedirectResponse":
            return self

        def __exit__(self, *_: object) -> None:
            return None

    calls = {"count": 0}

    def fake_redirect(request, timeout=None):  # noqa: ANN001
        calls["count"] += 1
        return _RedirectResponse()

    handler = client_module._NoRedirectHandler()
    assert handler.redirect_request(None, None, 302, "Found", {}, "https://evil.example/") is None

    original_urlopen = client_module.urlopen
    client_module.urlopen = fake_redirect
    try:
        with pytest.raises(client_module.SafeRxProblemDetailsError) as exc_info:
            client.request("enterprise_registry_search", query={"q": "amox", "locale": "en"})
    finally:
        client_module.urlopen = original_urlopen
    assert exc_info.value.status == 302
    assert calls["count"] == 1

    # TypeScript and C# clients enforce the same redirect refusal & secret encapsulation.
    ts_source = (ROOT / "packages/typescript/src/client.ts").read_text(encoding="utf-8")
    assert 'redirect: "manual"' in ts_source
    assert "#apiKey" in ts_source
    assert 'opaqueredirect' in ts_source

    cs_source = (ROOT / "packages/csharp/SafeRxClient.cs").read_text(encoding="utf-8")
    assert "AllowAutoRedirect = false" in cs_source
    assert "CreateHttpClient()" in cs_source
    assert "UriPartial.Authority" in cs_source
