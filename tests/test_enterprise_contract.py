from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages/python/src"))

from saferx_pharma.client import canonical_request, sign_request  # noqa: E402


EXPECTED_OPERATIONS = {
    "enterprise_status",
    "enterprise_capabilities",
    "enterprise_registry_autocomplete",
    "enterprise_registry_search",
    "enterprise_registry_resolve",
    "enterprise_registry_product_detail",
    "enterprise_registry_ingredients",
    "enterprise_safety_capabilities",
    "enterprise_safety_check",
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
    assert "hosted_mcp" not in serialized
    assert "management_portal" not in serialized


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
    # Enterprise has no saved profile: these are Browser-only session controls and
    # must never be accepted on the Enterprise request.
    assert "request_context_mode" not in request["properties"]
    assert "include_request_medications" not in request["properties"]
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
    # operation_group/response_format/quota_metric are internal backend routing/accounting
    # vocabulary and were always emitted as a hardcoded fallback (no OpenAPI
    # x-operation-group/x-response-format/x-usage-category extension ever set them) --
    # pure private-naming leakage into every consumer's dependency tree.
    forbidden = ("operation_group", "response_format", "quota_metric", "enterprise_default", "enterprise_operation")
    py_source = (ROOT / "packages/python/src/saferx_pharma/client.py").read_text()
    ts_source = (ROOT / "packages/typescript/src/client.ts").read_text()
    cs_source = (ROOT / "packages/csharp/SafeRxClient.cs").read_text()
    for term in forbidden:
        assert term not in py_source
        assert term not in ts_source
        assert term not in cs_source
    for term in ("routeClass", "responseProfile", "quotaMetric"):
        assert term not in ts_source
    for term in ("RouteClass", "ResponseProfile", "QuotaMetric"):
        assert term not in cs_source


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
    # OPERATIONS and get no generated method -- exactly the class of bug a
    # live-contract read-the-docs-and-try-it pass is meant to catch (see specification section
    # 12). Every deferred operation id appearing as `client.<id>(` or
    # `client.request("<id>"` in any SDK doc page is that bug.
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
    # Previously required educational_context/source_provenance/locale/review/
    # display_name/summary/items -- none of which are actual fields of the real
    # backend response contract, for an actively-available operation. Also
    # confirms the two fields
    # deliberately dropped from the real contract (action_readiness, which mixes
    # in Browser/admin-only workflow names, and preload, an app-preload caching
    # implementation detail) never reappear.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schema = components["components"]["schemas"]["SafetyCapabilities"]
    assert set(schema["required"]) == {
        "request_id", "schema_version", "domains", "available", "status",
        "safety_snapshot_id", "registry_snapshot_id",
    }
    assert "action_readiness" not in schema["properties"]
    assert "preload" not in schema["properties"]
    domain_status = schema["properties"]["domains"]["additionalProperties"]["properties"]["status"]
    assert set(domain_status["enum"]) == {"active", "unavailable", "failed", "pending_implementation"}


def test_registry_response_field_names_match_the_real_backend() -> None:
    # RegistryProductDetail/RegistryProductSummaryList/RegistrySuggestionList
    # previously used invented field names (display_name, generic_name) that
    # don't exist in the real backend response ("tradename"/"generic"). A
    # client built against the old schema would fail to read every real
    # response.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schemas = components["components"]["schemas"]

    detail = schemas["RegistryProductDetail"]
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
                 "openapi/components.yaml", "packages/mcp-server/src/index.ts"):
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
    for slug in ("medication-identity", "patient-context", "safety-results", "registry", "erx", "ocr-lifecycle", "prescription-review", "allergy-reference"):
        page = ROOT / f"fern/docs/pages/concepts/{slug}.mdx"
        assert page.is_file(), f"missing guide: {slug}"
        assert f"docs/pages/concepts/{slug}.mdx" in docs_yml, f"{slug} not wired into nav"


def test_problem_details_matches_a_real_live_error_response() -> None:
    # Confirmed live against the production gateway 2026-08-15 (a real signed
    # 403 API_KEY_DENIED response to enterprise_safety_capabilities). The real
    # response carries operation_id and path -- both genuinely safe/useful and
    # now added -- and also rule_id, which is deliberately NOT added: it is
    # private-policy-engine vocabulary (e.g. "policy.enterprise_safety_capabilities")
    # that should be stripped at the gateway before reaching Enterprise callers,
    # not legitimized by documenting it as public surface.
    components = yaml.safe_load((ROOT / "openapi/components.yaml").read_text())
    schema = components["components"]["schemas"]["ProblemDetails"]
    assert "operation_id" in schema["properties"]
    assert "path" in schema["properties"]
    assert "rule_id" not in schema["properties"]


def test_mcp_adapter_uses_only_signed_enterprise_operations() -> None:
    import json

    source = (ROOT / "packages/mcp-server/src/index.ts").read_text()
    for header in (
        "X-SafeRx-API-Key",
        "X-SafeRx-Timestamp",
        "X-SafeRx-Nonce",
        "X-SafeRx-Signature",
    ):
        assert header in source
    assert "/api/enterprise/v1" in source
    assert "new URL(BASE_URL).pathname" in source
    assert "medication_safety" not in source
    pkg = json.loads((ROOT / "packages/mcp-server/package.json").read_text())
    assert pkg.get("private") is True
    assert pkg["repository"]["directory"] == "packages/mcp-server"


def test_csharp_sdk_supports_and_signs_query_parameters() -> None:
    cs_source = (ROOT / "packages/csharp/SafeRxClient.cs").read_text()
    assert "CanonicalQuery(" in cs_source
    assert "IReadOnlyDictionary<string, object>? query = null" in cs_source
    assert "signingPath, canonicalQuery, bodyHash" in cs_source
    assert 'string.IsNullOrEmpty(canonicalQuery) ? "" : "?" + canonicalQuery' in cs_source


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
        "submit_prescription_ocr",
        "get_prescription_ocr_result",
    }
    assert hosted_mcp["resources"] == []
    assert hosted_mcp["prompts"] == []
    doc = (ROOT / "fern/docs/pages/ai-integration/mcp-server.mdx").read_text()
    for forbidden in (
        "X-SafeRx-Actor-Class",
        "X-SafeRx-Partner-ID",
        "X-SafeRx-Organization-ID",
        "X-SafeRx-Quota-Reservation-ID",
    ):
        assert forbidden not in doc
