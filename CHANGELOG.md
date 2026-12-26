# Changelog

All notable changes to the SafeRx Enterprise API, SDKs, and Hosted MCP surface are
documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/);
releases are tagged `vX.Y.Z`.

Release history before this file existed (2026-08) predates consistent GitHub
Releases tracking. For the complete published version history, see
[PyPI (saferx-pharma)](https://pypi.org/project/saferx-pharma/#history),
[npm (saferx-pharma-sdk)](https://www.npmjs.com/package/saferx-pharma-sdk?activeTab=versions),
and [NuGet (SafeRx)](https://www.nuget.org/packages/SafeRx#versions-body-tab).
Entries below are not a backfilled reconstruction of that history.

## [4.5.0] - 2026-12-26

Additive: pregnancy and lactation therapeutic peer options (`operation_count` 23 → 24).

- **`POST /safety/pregnancy-lactation/peers`** (`enterprise_safety_pregnancy_lactation_peers`):
  accepts `{sfrx_id, patient_context?, locale?}` with a required `Idempotency-Key` header and
  returns `MaternalPeersResponse` containing `disposition` (`options_available`,
  `guidance_only`, `first_line_keep`, `no_rule_match`, `unavailable`, `none`), active windows
  (`T1`, `T2`, `T3`, `LACT`), curated lower-risk options hydrated with registered Egyptian brand
  cards (no prices, no proprietary classification codes, no cancelled brands), and bilingual
  `display_obligations` (`rx_prescriber_review_required`, `do_not_abruptly_stop`,
  `educational_boundary`, `attribution`).
- **Hosted MCP adds `find_pregnancy_lactation_peers`** (requires `safety_standard` entitlement)
  exposing the same contract. The hosted endpoint remains the only MCP surface.
- **SDK security hardening:** all three SDKs refuse `3xx` redirects (preventing `X-SafeRx-API-Key` /
  `X-SafeRx-Signature` forwarding), require `https://` `base_url` without userinfo/query/fragment,
  validate path parameters against dot-segment traversal and unreplaced placeholders, validate ASCII
  header values upfront before retry loops, and keep the TypeScript API key in a private `#apiKey`
  field (with a redacting Python `__repr__` and `SafeRxClient.CreateHttpClient()` in C#).
- **Docs & OpenAPI parity:** updated plan quotas, rolling-hour ceilings across all tiers, active key
  limits, `10` (free) / `20` (paid) list page caps, zero-tolerance `enterprise_free` protection,
  `24` operation / `11` MCP tool counts, and regenerated public error reference.

## [4.4.0] - 2026-12-19

SDK retry discipline, the same in the Python, TypeScript and C# SDKs. No operation or schema
change.

- **`quota.exceeded` is never retried.** A spent quota stays spent until its window resets, so
  the SDK raises the `429` at once instead of spending its remaining attempts. The same holds for
  every code a retry cannot fix: `quota_exceeded`, `quota_reservation_required`,
  `kill_switch_active`, `quota.kill_switch_active`, `quota_mode_unsupported`, `config_invalid`
  and `capability_unavailable`. A rate-limit
  `429` (`rate_limited`, `abuse_rate_limited`, `edge_rate_limited`), `502`, `503`, `504` and a
  network failure or timeout are still retried, at most 3 attempts in total.
- **`Retry-After` is honoured as sent.** The header (delta-seconds) is the server's real wait and
  is used as given, capped at 60 s, so an implausible value can never stall a call for longer.
  Without it, retries use full-jitter exponential backoff (uniform up to 0.1 s, 0.2 s, ...,
  capped at 2 s). The SDKs no longer read `Retry-After` as an HTTP date or from the problem
  body's `retry_after_seconds`/`retry_after`; the API always sends the header with the body.
- **Every POST carries one `Idempotency-Key` for all its retries.** When you pass none, the SDK
  generates one per call and reuses it on every retry, so a retry after a timeout whose first
  attempt did complete is recognised by the API and not charged again. Operations that require a
  key still require yours; pass your own to make a call safe to repeat across process restarts.
- **TypeScript: a 30 s per-attempt timeout by default**, the same as Python. Set it with the
  new fifth constructor argument `timeoutMs` (a positive finite number; anything else throws
  `RangeError`). For the OCR event stream it bounds only the wait for headers, so a long stream
  is not cut off. A caller's `AbortSignal` still cancels at once and is not retried.
- **C#: a network failure or timeout on the last attempt** raises `SafeRxProblemDetailsException`
  with the same `503 UPSTREAM_UNAVAILABLE` problem as Python and TypeScript, instead of the raw
  `HttpRequestException` or `TaskCanceledException`. Cancelling your own token still throws
  `OperationCanceledException`.

## [4.3.0] - 2026-12-17

- Additive: a safety-check finding's `evidence` can carry an optional `documents` array, each `{type, id, title, section, url}`: the regulator labels (`spl_set_id`, `ema_product_information`, `emc_smpc`, `cima_nregistro`, `ansm_rcp`, `hpra_smpc`) or literature (`pmid`, `pmcid`) the finding's rule cites. `section` and `url` are `null` when the source has none. Meal-timing findings carry it. It is absent, never empty or null, when the rule cites none, for other domains, and in checks stored before this release.
- Meal-timing `evidence.grade` now follows those documents: `primary_label` only when one is a regulator label, `curated_reference` when they are PubMed/PMC only, otherwise `secondary_reference` (or `unrated` for an unrated rule). A meal rule marked as label-sourced without a label document no longer grades `primary_label`.

## [4.2.0] - 2026-12-16

- Additive: a safety-check finding can carry an optional `ingredient` (`{en, ar}`) naming the combination component it belongs to, in the registry's naming. A combination's meal timings, food rules, allergy families and maximum daily dose come one per component, so Galvus Met's metformin "Take with food" sits beside vildagliptin's "With or without food", and Augmentin's 375 mg maximum is clavulanic acid's. A combination's drug-drug interaction names the component that interacts (Augmentin with methotrexate is amoxicillin's), and each combination's component, joined " + ", when both medications are combinations. It is absent, never empty or null, for a single-ingredient medication, for pregnancy, lactation, population and condition findings, for an interaction whose component the drug-interaction release does not identify, and in checks stored before this release.
- A combination's maximum daily dose explanation names the component ("Maximum listed daily dose of Clavulanic Acid: 375 mg per day (adult).").

## [4.1.0] - 2026-12-15

- Pregnancy findings can include an overall rating, the assessment basis, and all three trimester ratings with bilingual labels and notes. A missing grade remains unavailable even when an overall rating exists.
- Allergy entries returned by the resolver can be submitted with the resolved fields. The allergy lookup and resolution operations document validation errors.

## [4.0.1] - 2026-12-15

Breaking for integrators that stored allergy `substance_id` values before 2026-11-20; no
operation, schema or hosted MCP tool change. The operation table stays at 23 operations and
installed SDKs keep working unchanged.

### Removed
- **Legacy allergy `substance_id` values from before 2026-11-20 are no longer accepted.**
  The unkeyed `ingredient:` ids issued before that date now resolve as `unresolved` on
  `POST /allergies/resolve`, like any id the API never issued. Re-resolve each stored allergy
  by name through `GET /allergies/substances` or `POST /allergies/resolve` and store the
  `substance_id` the current API returns. Ids returned since 2026-11-20 are unchanged.
- **Migration: send the name without the old id.** When re-resolving, send `input_text` and
  omit the stored `substance_id`. An item that carries an unknown `substance_id` is
  `unresolved` without the text being tried, even when `input_text` is present.

### Changed
- **SDK release `4.0.1`** (`saferx-pharma==4.0.1`, `saferx-pharma-sdk@4.0.1`,
  `SafeRx==4.0.1`): version strings and README text only.

## [4.0.0] - 2026-12-14


Upgrade the SDK and change the final path segment under `/registry/products/{sfrx_id}`.
Update saved operation names and tool allowlists together.

| 3.x path | 4.0.0 path | SDK operation | Hosted MCP tool |
|---|---|---|---|
| `/alternatives` | `/generic-equivalents` | `enterprise_registry_generic_equivalents` | `find_generic_equivalents` |
| `/therapeutic-alternatives` | `/therapeutic-peers` | `enterprise_registry_therapeutic_peers` | `find_therapeutic_peers` |

Replace `alternative_source` with `equivalent_source` or `peer_source`. Only equivalents
carry `equivalence_rationale`. Treat peer status `identity_incomplete` as unavailable.

Replace the old three duplicate kinds with `generic_duplicate` (drug or nutrient overlap)
and opt-in `therapeutic_duplicate`. Set `duplicate_scope` to `include_therapeutic_duplicates`
to request both. Display `unevaluated_products` separately. For OCR, keep the line's
`alternatives` array and handle `EnterpriseOcrReadingCandidate` with `same_ingredient_names`
in place of `same_generic_name`.

## [3.9.0] - 2026-12-12

Additive: the hosted MCP supports OAuth 2.1 sign-in, so an AI tool can connect with a SafeRx
account instead of a key. No operation is added (the table stays at 23), the ten MCP tools are
unchanged, MCP keys and signed requests work as before, and installed SDKs keep working unchanged.

### Added
- **OAuth 2.1 on the hosted MCP.** MCP clients that support OAuth 2.1 with dynamic client
  registration discover the server from the `401` challenge
  (`WWW-Authenticate: Bearer resource_metadata=..., scope="mcp:connect offline_access"`) and the
  RFC 9728 protected-resource metadata, register themselves (allowlisted redirect addresses only),
  and sign the person in with PKCE `S256`, requesting the `mcp:connect` and `offline_access`
  scopes. The authorization server is `https://saferx.online/realms/saferx`. A connection is
  refreshable and lasts up to 30 days.
- **Who can sign in.** A SafeRx account that belongs to an organization with an active Enterprise
  plan that includes the MCP; calls count against that organization's plan, quotas and rate limits.
  An account with no organization is refused with `403 mcp.no_organization`, whose text links to the
  sign-up page.
- **New refusals.** `401 mcp.token_invalid` for an OAuth access token that is expired, malformed
  or not issued for this endpoint; the challenge adds `error="invalid_token"`. An OAuth token is
  refused on the REST API.
- **Revoking access.** A person ends a connection under "Connected AI apps" on the SafeRx account
  page; changing the password ends every connection.

### Documentation
- "Connect an AI tool" starts with the OAuth path, described for any MCP client that supports it
  (add the server URL as a custom connector, sign in, approve); the MCP-key guides are unchanged.
  Per-tool OAuth steps are added as each tool is verified.
- The MCP Server guide documents the three credentials, the OAuth discovery flow and the error
  responses of the endpoint.
- **SDK release `3.9.0`** (`saferx-pharma==3.9.0`, `saferx-pharma-sdk@3.9.0`,
  `SafeRx==3.9.0`): version strings only.

## [3.8.0] - 2026-12-11

Additive: the hosted MCP accepts a dedicated MCP key as a bearer token. No operation is added
(the table stays at 23), the ten MCP tools are unchanged, and installed SDKs keep working
unchanged.

### Added
- **MCP keys.** In the Partner Portal, the Keys page can create an "MCP key (for AI
  tools)" besides the standard key. It works only on the hosted MCP endpoint and inherits the
  organization's plan (every MCP tool the plan includes, the OCR tools when the plan has OCR).
  On the REST API it is refused: a signed request with `403 API_KEY_NOT_ENTITLED`, a bearer
  request with `401 API_KEY_REQUIRED`.
- **Bearer presentation on the hosted MCP.** An MCP key may be sent as
  `Authorization: Bearer <key>` (the scheme is case-insensitive, exactly one `Authorization`
  header). A standard key sent as a bearer token is `401 API_KEY_PRESENTATION_NOT_ALLOWED`. A
  signed request still works for both kinds on the MCP endpoint, is used when both the signed
  headers and `Authorization` are present, and remains the only way to call REST. Every `401`
  on the MCP endpoint carries `WWW-Authenticate: Bearer`; a revoked key is `403 API_KEY_DENIED`.
- **Connect guide.** A new page, "Connect an AI tool", gives the minimal configuration for
  Codex CLI, Claude Code, the Claude API MCP connector and the OpenAI Responses API.

### Documentation
- The MCP Server guide no longer says the signed key is the only credential; it documents both
  key kinds. A bearer key has no per-request replay protection: keep it secret, use one per
  tool, revoke it from the console if exposed; requests are rate limited per key and per network.
- **SDK release `3.8.0`** (`saferx-pharma==3.8.0`, `saferx-pharma-sdk@3.8.0`,
  `SafeRx==3.8.0`): version strings only.

## [3.7.1] - 2026-12-11

Documentation only: no API, SDK or hosted MCP behaviour change. Installed SDKs and generated
clients keep working unchanged, and the operation table stays at 23 operations.

### Documentation
- **`X-SafeRx-Watermark` is documented.** The response header and what it means for a
  consumer are described in the API guides.
- **Examples use real active product ids.** Docs examples now use resolvable ids
  (`SRX-010-000058` NORVASC 10, `SRX-010-000334` MAREVAN 5, `SRX-003-175820` PANADOL EXTRA)
  instead of ids that do not exist.
- **Examples generate a unique idempotency key per request.** Every docs and package README
  example creates a fresh key for each request; reuse a key only when retrying the same
  request.
- **SDK release `3.7.1`** (`saferx-pharma==3.7.1`, `saferx-pharma-sdk@3.7.1`,
  `SafeRx==3.7.1`): version strings and README text only.

## [3.7.0] - 2026-12-11

Additive for responses, with one behavioural change: a medication entry that cannot be
resolved at all is now refused instead of silently dropped. Two optional fields that were
declared but never returned are removed from the alternatives item. Installed SDKs keep
working unchanged; **regenerate strict typed clients** if you generated validating models
from the 3.6.x spec.

### Added
- **Resolve echoes `client_medication_id`.** Each item of `enterprise_registry_resolve` and
  of the hosted MCP `resolve_medications` result carries the `client_medication_id` you sent
  for that entry (`null` when you sent none), so results correlate without relying on
  position.

### Changed
- **An unusable `medications[]` entry is refused, not dropped.** An entry with neither a
  readable (non-blank) `input_text` nor an `sfrx_id`, or one that is not an object, is now
  `422 invalid_request` naming `medications[i]`. It used to be dropped silently, which
  shortened the response and shifted every later position. Applies to REST and MCP.
- **Hosted MCP text content carries the result.** `content[0].text` is the same result as
  compact JSON, so a host that forwards only `content` to the model still receives it. The
  two prescription OCR tools add a second text block with the notice that the result is
  patient data and a review aid. `structuredContent` stays authoritative. This replaces the
  earlier short status sentence.
- **Hosted MCP tool metadata.** Every advertised `outputSchema` is self-contained (local
  `$defs` only), so a client can validate results offline and `tools/list` is much smaller.
  `check_medication_safety` and `submit_prescription_ocr` are annotated
  `readOnlyHint: false` because they store a record.
- **Hosted MCP errors are more useful.** A refusal carries `request_id` and, when present,
  `retry_after` and `safe_to_retry`. An invalid argument names the failing field paths,
  never the submitted values.
- **A resolver candidate's `sfrx_id` may be `null`** (it is no longer a required string), and
  the `equivalent_candidates[]` item is documented as the shape the API returns.
- **Documentation.** The hosted endpoint is the only SafeRx MCP: there is no local or stdio
  package. Authentication is the signed API key only; the sentence about OAuth/OIDC as a
  preferred credential mode is removed. A client uses `POST` for every call and does not
  need `GET`. `equivalence_rationale` is omitted (not `null`) for `T2`/`T3` alternatives.
- **SDK release `3.7.0`** (`saferx-pharma==3.7.0`, `saferx-pharma-sdk@3.7.0`,
  `SafeRx==3.7.0`): version strings only; the operation table is unchanged at 23 operations.

### Removed
- **`primary_name` and `package` are removed from the alternatives item**
  (`RegistryAlternativeList` and `RegistryTherapeuticAlternativeList`). They were declared
  but never returned, so no response changes.

## [3.6.0] - 2026-12-10

Additive only: no field, operation or tool was removed or renamed, and every published SDK
version keeps working against the live API. Installed SDKs parse the new optional fields
unchanged; **regenerate strict typed clients** if you generated validating models from the
3.5.x spec.

### Added
- **Non-pharmaceutical and supplement products are identified and reported.** Every
  `EnterpriseSafetyCheckResult` `medications[].product` and `candidates[]` carries an optional
  `product_tier` (`EnterpriseSafetyProductTier`: `pharma`, `semi` or `non_pharma`; `null` in a
  check stored before 2026-12-10). Safety checks, eRx checks, batch items, stored checks and
  the hosted MCP `check_medication_safety` / `get_safety_check` carry it.
  - A resolved **`non_pharma`** line (a cosmetic or other non-medicine product) carries a `reason`
    naming the product ("... a non-pharmaceutical product ...; it is not part of the safety
    check"), is left out of every safety domain and of `duplicate_therapy` (so it no longer
    turns a domain `unmapped`), and `review.reasons` gains `non_pharma_product`.
  - A resolved **`semi`** line (a herbal, vitamin or supplement product) carries a `reason`
    naming it ("... included in the safety check"), adds no review reason and stays in the
    check unchanged.
  - Use it to spot non-pharmaceutical items on a prescription, for example on an insurance
    claim. See
    [Non-pharmaceutical and supplement products](https://docs.saferx.online/api-reference/core-concepts/safety-results#non-pharmaceutical-and-supplement-products).
- **Resolver candidates carry `product_tier`** (`enterprise_registry_resolve` and the hosted MCP
  `resolve_medications`), and the review-reason vocabulary gains `non_pharma_product` (the
  selected product is `non_pharma`: identified, but left out of the safety check).
- **OCR `candidate_medications[].winner` carries optional `product_tier`** (`pharma`, `semi`,
  `non_pharma` or `null`), the same registry tier a safety check publishes.
- **Registry product detail returns `name_strength`** (the product name with its strength,
  bilingual), the display field every other registry shape already carries.
- **SDK release `3.6.0`** (`saferx-pharma==3.6.0`, `saferx-pharma-sdk@3.6.0`,
  `SafeRx==3.6.0`): version strings only; the operation table is unchanged at 23 operations;
  `67` closed schemas; the safety-check example gains one `non_pharma` and one `semi` line.

### Changed
- **The product detail type is now `RegistryEnterpriseProductDetail` (was
  `RegistryProductDetail`) and lists only fields the API returns (they were never
  populated).** No served field changed; the on-the-wire response is the same plus
  `name_strength`. Regenerate typed clients if you reference the old type name.
- **OCR `generic` for a combination product reads "A + B"** (it was the internal "A|B"), on
  the winner and the alternatives, as the safety check already did.
- **A prescription line whose product is `non_pharma` is `not_a_medicine`**: decided (no review
  required), the `winner` names the product, `review_reason_codes` carries `non_pharma_product`,
  and the line is left out of the safety check.
- **A `non_pharma` `sfrx_id` is no longer described as refused.** The
  `422 product_tier.not_eligible_for_medication_workflow` refusal documented in 3.3.4 was never
  applied by any Enterprise route and its code is retired; a `non_pharma` product is reported
  and excluded as above.

## [3.5.0] - 2026-12-10

Additive only: no field, operation or tool was removed or renamed, and every published SDK
version keeps working against the live API. Installed SDKs parse the new optional section
unchanged; **regenerate strict typed clients for the new optional section** (and for the two
new response schemas) if you generated validating models from the 3.4.x spec.

### Added
- **Two alternatives lists per registry product (`enterprise_registry_alternatives`,
  `enterprise_registry_therapeutic_alternatives`).**
  `GET /registry/products/{sfrx_id}/alternatives` (`RegistryAlternativeList`) returns the
  generic equivalents: the same generic ingredients and route, `T0` at the same dose and
  `T1` at another dose or form, closest dose first. `GET
  /registry/products/{sfrx_id}/therapeutic-alternatives` (`RegistryTherapeuticAlternativeList`)
  returns the therapeutic alternatives: different medicines of the same class, `T2` same
  subgroup then `T3` same wider class, which are **never equivalents**. Both take an
  optional `limit` (1-50, default 10) that caps each tier, share one closed item shape
  (`tier`, `match_reason`, `equivalence_rationale` for `T0`/`T1` only) and cost one
  `drug_lookups` unit per call. See the new
  [Alternatives](https://docs.saferx.online/api-reference/core-concepts/alternatives) guide.
- **Hosted MCP tools `find_medication_alternatives` and `find_therapeutic_alternatives`**
  (preview, `mcp_standard`), over the two operations above; the hosted MCP now has ten tools.
- **Optional `duplicate_therapy` section on `EnterpriseSafetyCheckResult`
  (`EnterpriseDuplicateTherapyFinding`).** Safety checks, eRx checks, batch items and stored
  checks (`GET /safety/checks/{check_id}`) compare the resolved medications with each other:
  `status` is `evaluated`, `unavailable` (unknown, never "no duplicates") or
  `not_applicable` (fewer than two resolved medications); each finding names two
  `medications[].ref` with `kind` `same_medicine`, `same_class_subgroup` or
  `same_class_group`, a bilingual `title` and `reason`, and the section carries
  `provenance`. It has no severity and does not change `outcome`, `blocked`, `findings` or
  `review`. Checks stored before it existed do not carry it. `check_medication_safety` and
  `get_safety_check` return it too.
- **SDK release `3.5.0`** (`saferx-pharma==3.5.0`, `saferx-pharma-sdk@3.5.0`,
  `SafeRx==3.5.0`): the operation table now has 23 operations; `66` closed schemas;
  schema-validated example fixtures for both new operations and the new section.

### Changed
- **One error body on every Enterprise route (server-side; no schema or SDK release).**
  Request-validation failures (`422`) and unexpected server errors (`500`) now answer
  `application/problem+json` with the same `ProblemDetails` members as every other error:
  a stable `code` (`request_schema_rejected`, `internal_error`), `title`, `status`,
  `detail` and `request_id`. The former `{"detail": [{"loc", "msg", "input"}]}` body is
  gone: a `422` no longer echoes submitted values or internal field names, and its
  `detail` is a fixed sentence; quote the `request_id` to support for the field-level
  reason. Contract validators that name public request fields
  (`enterprise.safety.request_invalid`) are unchanged. A problem that was nested inside
  `detail` now carries its `code` at the top level. `safe_to_retry` is `true` on `429`,
  `502`, `503` and `504` unless the problem says otherwise, matching what the SDKs
  already retry; `503 capability_unavailable` stays non-retryable. No member was added or
  renamed, so every published SDK version parses these responses unchanged, and Hosted
  MCP tools no longer relay validator text or field names to agents.

## [3.4.1] - 2026-12-07

### Fixed
- **SDK non-JSON, SSE, retry safety, and runtime resilience (`saferx-pharma==3.4.1`, `saferx-pharma-sdk@3.4.1`, `SafeRx==3.4.1`).**
  - Inspect retryable HTTP statuses (`429`, `502`, `503`, `504`) before JSON parsing so HTML proxy responses never crash with parse errors; guard non-object JSON payloads and C# `detail` value kinds; return raw text for SSE (`enterprise_ocr_prescription_events`) while preserving the 4-field `Operation`/`EnterpriseOperation` ABI and C# `Task<JsonElement>` return type (with additive `RequestTextAsync`).
  - Sort canonical query parameters as `(encoded_key, encoded_value)` 2-tuples after RFC 3986 percent-encoding across Python, TypeScript, and C#, and remove path-parameter double percent-encoding in Python, TypeScript, and the Postman collection.
  - Fix TypeScript `canonicalJson` to omit `undefined` object keys, serialize array `undefined` as `null`, honor `.toJSON()`, and sort keys by UTF-16 code units.
  - Escape/sanitize `\r`, `\n`, `"`, and `\` in multipart `name`, `filename`, and `content_type` headers across all three SDKs.
  - Stop auto-retrying non-idempotent `enterprise_ocr_prescription_review` on `502`/`504`/timeout, honor `problem.safe_to_retry === false` and non-retryable `503 capability_unavailable`, and respect `AbortSignal` natively in TypeScript before sleeping/retrying.
  - Support HTTP-date `Retry-After` headers and problem-body `retry_after` / `retry_after_seconds` across all three SDKs; add `"types": "./dist/client.d.ts"` to TypeScript `package.json` `exports` and refresh `package-lock.json`; cache C# `JsonSerializerOptions`, send `Accept: application/json`, and retry idempotent `TaskCanceledException` timeouts cleanly.
- **Closed Allergy schemas (`openapi/components.yaml`).** Flattened `AllergyReferenceEnvelope`'s 9 fields directly into `AllergyFamilyList`, `AllergyResolutionResponse`, and `AllergySubstanceList` with `additionalProperties: false` (Draft 2020-12 `allOf`-safe) and added an AST closed-schema check to `scripts/release_preflight.py`.
- **SLSA v1 provenance & `--check` verification (`scripts/generate_enterprise_sdks.py`).** Emitted compliant SLSA v1 `buildDefinition` and `runDetails` in `packages/provenance.intoto.json` and fixed `--check` to verify `release-manifest.json`, `sbom.cdx.json`, and `provenance.intoto.json`.
- **CI workflow hardening & documentation terminology alignment.** Pinned all GitHub Actions to commit SHAs, added `fetch-depth: 0` to `docs-publish.yml`, split `validate` from registry publish jobs and attached SBOM/provenance/manifest assets to GitHub Releases in `sdk-publish.yml`, expanded `public-release-preflight.yml` with TypeScript/C#/Fern checks, and aligned public documentation and SDK READMEs to pharmaceutical reference terminology with a preflight regression guard.

## [3.4.0] - 2026-12-07

### Added
- **Optional `findings[].route_context` on `EnterpriseSafetyFinding` (`EnterpriseSafetyRouteContext`, `EnterpriseSafetyProductRoute`).**
  DDI findings now surface database-sourced product routes and systemic absorption
  classifications (`local`, `mixed`, `systemic`, `unknown`), the database's own
  `database_route_relevance` and `database_adjustment`, `base_severity`,
  `has_local_product`, and a bilingual reviewer guidance `note` when a local
  formulation or database route adjustment applies. Database severity is never
  mutated or suppressed at runtime.
- **Closed schema parity (`63` closed schemas) and SDK release `3.4.0`.**
  Regenerated Python (`saferx-pharma==3.4.0`), TypeScript (`saferx-pharma-sdk@3.4.0`),
  and C# (`SafeRx==3.4.0`) SDK packages and schema-validated example fixtures.

## [3.3.6] - 2026-12-06

### Changed
- **OpenAPI 3.1.1 metadata and provenance boundary cleanup.** Tightened public
  metadata and provenance schemas (`EnterpriseCapabilities`, `EnterpriseStatus`,
  `SourceProvenance`), reducing closed component schemas from 62 to 61.
- **`PrescriptionUploadRequest.pipeline_profile` aligned with active OCR pipelines.**
  Supported values are `auto` (resolves to `v71_smart`), `v71_smart`, `v70_smart`,
  and `v50_fast`; unsupported values return `422 request.pipeline_profile_invalid`.
- **SDK parity across Python `3.3.6`, TypeScript `3.3.6`, and C# `3.3.6`.** All three
  SDKs ship aligned `CanonicalQuery` serialization and `saferx-hmac-sha256-v1`
  HMAC-SHA256 request-signing parity.

### Fixed
- **Complete OpenAPI header and path parameter references.** All 21 operations
  reference the complete signed-request headers, and all 5
  `/ocr/prescriptions/{prescription_id}*` endpoints declare the `prescription_id`
  path parameter.

### Removed
- **Removed the deprecated `packages/mcp-server/` stdio package.** Superseded by the
  Hosted Streamable HTTP MCP surface with 8 tools.

## [3.3.5] - 2026-12-02

Documentation only: no SDK method, field, type or pattern changed.

### Documentation
- **`parent_sfrx_id` is a display-only family identifier.** It was described as "the sfrx_id
  of a parent product". It is `P-` followed by the sfrx_id of the family's anchor product
  (a product that is its own family points at itself). It groups related registry entries
  for display and is not an ingredient-equivalence or substitution signal: products that
  share a `parent_sfrx_id` must not be treated as interchangeable.

## [3.3.4] - 2026-12-02

Additive: every id accepted before is still accepted. No SDK method, field or type changed.

### Fixed
- **Semi-tier product ids accepted.** The registry codes each product tier in its id:
  `SRX-` (pharma), `SRX-S-` (semi: medication-like products such as supplements and
  vitamins, 9,528 products) and `SRX-N-` (non_pharma). Every `sfrx_id` pattern in the
  OpenAPI was the pharma-only `^SRX-[0-9]{3}-[0-9]{6}$`, so passing back a semi product
  id that the API itself had returned was `422 request.sfrx_id_invalid` (and failed a
  whole safety check). The pattern is now `^SRX-(?:[SN]-)?[0-9]{3}-[0-9]{6}$` in every
  schema and error description.
- A well-formed `SRX-N-` id now passes the format check and reaches the tier check: a
  medication list or safety check refuses it with
  `422 product_tier.not_eligible_for_medication_workflow`.

### Documentation
- The medication identity guide explains the three product tiers and their id prefixes.
- Also released here (documented since 3.3.3): `blocked` is `true` when any medication did
  not resolve to a registry product; partial coverage, undeclared allergies and missing
  dose context are reported as not evaluated; a prescription and everything stored for it
  are deleted 90 days after upload.

## [3.3.3] - 2026-11-21

Hosted MCP only: no SDK field, type or request changed. The hosted tools were
live-verified on 2026-11-20 (submit, image-type refusal, polling to awaiting_review).

### Added
- **Hosted MCP prescription OCR tools** (preview): `submit_prescription_ocr` takes a
  base64 prescription photo (JPEG, PNG, WebP, HEIC or HEIF, at most 5 MiB decoded,
  magic bytes checked; no URLs or file paths) and returns a `prescription_id`;
  `get_prescription_ocr_result` returns the REST `PrescriptionResult` unchanged. Both
  need the `ocr_prescription` entitlement as well as `mcp_standard`. A submission counts
  one MCP call and one OCR page, exactly like a REST scan; a poll counts one MCP call
  and no OCR page, and is recorded as one prescription read, like a REST result read.
  Results are review aids: only a line a person reviewed is confirmed.

## [3.3.2] - 2026-10-29

Documentation only: no field, type or request changed.

### Changed
- **Bulk lookup protection is documented.** A key that sends more than 25
  `enterprise_registry_resolve` requests a minute for several minutes is temporarily
  restricted: metered routes answer `403 subject_restricted` until it lifts on its own.
  A resolve request counts once whatever its item count, so resolve in batches of up to 50.
  The earlier line that a key "can spend its plan's whole daily allowance within its
  rate" is withdrawn for registry lookups.
- **Request size.** A body over the 2 MiB JSON limit is a `413 request.body_too_large`
  problem document at any size (an HTML page was returned for some sizes until
  2026-10-29). OCR uploads may be up to 20 MiB.
- **OCR review.** `POST /prescriptions/{prescription_id}/review` refused every request with
  `422 invalid_request` until 2026-10-29; decisions now apply as documented.

## [3.3.1] - 2026-10-29

Documentation and contract text only: no field, type or request changed.

### Changed
- **A unit only one OCR read wrote is now confirmed by the registry.** This applies when
  both reads agree on the dose and the selected product's recorded strength is exactly
  that dose and unit (`OcrReadingCertainty`). A form word read into the unit field ("tab",
  "amp") counts as no unit. Reads that disagree on a unit still score 0.
- **The OCR guide gains measured field figures.** On 56 labelled handwritten
  prescriptions, every line resolved without review was the labelled medicine (18 of
  18), and 70 % of the labelled drugs appeared on some line.

## [3.3.0] - 2026-10-28

Additive: no field was removed, no meaning changed, and no request that worked before is
refused.

### Added
- **`certainty` on every OCR line** (`OcrLineCertainty`). It states the line's certainty as
  two parts that are never blended:
  - `reading` (`OcrReadingCertainty`): `value`, the per-field `fields` (`name`, `dose`,
    `unit`) and the number of `reads`. It answers whether the line was read as written, and
    is the breakdown behind `winner.confidence`.
  - `match`: the same `MedicationMatch` that medication resolution returns (`basis` and
    per-axis `evidence`). It answers how the product was chosen.
  - Either part is `null` for lines stored before 3.3.0.
- **`agreeing_reads` on each `ocr_candidates[]` reading**: how many reads produced it.
  `confidence` there is line-level and repeated; `agreeing_reads` tells readings apart.

### Changed
- **Measured precision re-run after combination-strength registry update.** The registry
  records combination strengths per ingredient. On 2,367 lines from 398 medicines:
  - 0 wrong selections out of 1,562 selections;
  - misspellings offered 99.7 % of the time;
  - lines that name one product selected 96.3 % of the time.
- **A written amount that matches a product only as a combination total is no longer held
  by a product the line could not mean.** An example of such a product is the AUGMENTIN
  1200 vial (1000/200). It cannot hold "Augmentin 1 g tablet" or "Augmentin 1000".

### Documented
- The two OCR reads are two preprocessings of one image, read by the same model family, so
  their agreement is corroboration, not independent proof.
- The 0.9 reading threshold is not yet measured against reviewed prescriptions.

## [3.2.0] - 2026-10-28

Additive: no field was removed, no meaning changed, and no request that worked before is
refused.

### Added
- **`match` on every medication resolution** (`MedicationMatch`): how the selection was
  made, and how the selected product relates to what you wrote.
  - `basis`:
    - `by_id`: your `sfrx_id`;
    - `exact_product`: the text pins one product;
    - `exact_medicine_default_variant`: the medicine is certain, and a variant was chosen
      by the published preference; review required;
    - `equivalent_product`: one of several brands of one clinical identity; review
      required;
    - `offered_only`: candidates were offered, nothing was selected;
    - `none`: nothing was found.
  - `evidence`, for a selection only, per axis (name, strength, form, route, salt,
    release):
    - `matched`: written, and the product agrees;
    - `inferred`: not written; the product supplies it;
    - `unverified`: written, but the registry records nothing to check it against;
    - `conflict`: written and contradicted, possible only through a supplied `sfrx_id`;
    - `absent`: neither written nor recorded.

    `strength_unit_inferred` names the unit assumed for a strength written without one.

### Fixed
- A strength that no product of a brand has is no longer filled by a variant of that brand
  that records no strength. "candicure 10 %" used to select CANDICURE-D.
- One written amount that matches combinations only by their total is offered, not selected,
  when another product carries that amount itself: "enalapril + lercanidipine 20 mg" names
  either 10/10 or 20/10.
- A prescription line that names one of an ISMP look-alike pair is held for review when the
  pair's other medicine is on the same prescription (hydroxyzine and hydralazine, for
  example).
- A misspelling one edit from a brand is offered even when many medicines share its first
  letters. "cefizl" offers CEFZIL.
- `UNT` is read as an international unit, and `MIU` as a million international units.
- A bracketed qualifier, as in "hepatitis b vaccine (recombinant)", no longer stops a
  match.

### Measured
- On a golden set of 2,367 lines written from 398 registry medicines:
  - 0 wrong selections out of 1,564 selections;
  - misspellings offered 99.7 % of the time;
  - lines that name one product selected 96.5 % of the time.
- The set is drawn from the registry, not from real prescriptions. It measures the
  matching rules, not handwriting or OCR.

## [3.1.0] - 2026-10-28

Additive: no field was removed and no request that worked before is refused. One field's
**meaning** changed (see Changed).

### Changed
- **`winner.confidence` on a prescription line is now reading certainty.** It says how
  sure SafeRx is that the line was *read* as written: the agreement of two independent
  reads of the line, field by field (name, dose, unit), with the weakest field governing.
  1 means both reads agree; a field only one read saw, or a line read once, is 0.5; a dose
  or unit the reads disagree on is 0. Below 0.9 the line always goes to a person.
  - Before 3.1.0 this field carried the registry **match** score. That is `final_score`,
    which is unchanged.
  - If you thresholded on `winner.confidence`, you were thresholding on the match. Use
    `review_required` to decide whether a person must look; use `final_score` for match
    quality and `confidence` for reading quality.
  - `ocr_candidates[]` now lists every distinct reading of the line (primary first), with
    its script in `locale` and the line's reading certainty in `confidence`.
- **Every prescription line is resolved under the same rules as `POST /registry/resolve`**,
  with each independent reading of the line as evidence. The readings must agree: a second
  reading that names a different medicine or product withdraws the selection
  (`ocr_readings_disagree`), and a line that touches a known look-alike pair
  (hydroxyzine/hydralazine, for example) is never selected (`lookalike_risk`).
- **Resolution decides by evidence.** A product that contradicts anything written
  (strength on the full set, such as 875/125; dosage form; route, including "im" or
  "syrup" in the text; salt; release type) is never selected. Unspecified release means
  immediate release. A misspelled name is offered, never selected.

### Added
- **Prescription outcomes are stated** in `reason_code`:

  | Outcome | `status` | `reason_code` | Billed |
  |---|---|---|---|
  | Medicines read | `completed` / `awaiting_review` | `null` | yes |
  | Not a prescription | `completed` | `not_a_prescription` | no |
  | A prescription with no readable medicine (review required) | `completed` | `no_medications_read` | no |
  | The OCR provider failed; nothing was read | `failed` | `ocr_provider_unavailable` | no |
  | Review completed with lines nobody resolved | `completed` | `review_incomplete` | yes |

  A failed read is never reported as "no medicines". `document_context.medications_present`
  is `true` only when medicines were read and is never inferred as `false`.
- **`POST /ocr/prescriptions/{id}/review` takes decisions** (`PrescriptionReviewRequest`):
  `decisions[]` of `{line_id, action, sfrx_id}` with `action` `select_candidate`,
  `enter_sfrx_id` or `not_a_medicine`, and `complete`. When no line still needs a person,
  or `complete` is true, the safety check runs and the prescription becomes `completed`.
  An empty body still only reads the state. New errors: `409 prescription_review_not_open`,
  `409 prescription_review_conflict`, `422 review.line_unknown`, `422 review.line_duplicated`,
  `422 review.candidate_not_offered`, `422 review.sfrx_id_unknown`,
  `422 request.sfrx_id_invalid`, `503 dependency_unavailable` (decisions saved; post again).
  New status `safety_incomplete`: decisions were saved but the safety check after them could
  not run.
- **Each prescription line explains itself.** `review_reason_codes` says why the line needs
  a person (resolution codes plus `ocr_reading_uncertain` and
  `ocr_line_unreadable`). `informational_reason_codes` reports
  `equivalent_product_selected` when the clinical identity is certain and one of several
  brands was chosen; it never blocks the safety check. No line is dropped: a line with no
  registry match stays, `review_state: unresolved`.
- **Alternatives are truthful.** `selection_reason: same_generic_name` is another product of
  the selected medicine. `ocr_alternative_match` is a different medicine whose name is close
  to what was read, never an equivalent.
- **New resolution reason codes**, after which nothing is selected and the item's
  `candidates` are the medicines to choose from: `strength_not_available`,
  `form_not_available`, `route_not_available`, `salt_not_available`,
  `release_not_available`, `approximate_name_match`, `ocr_readings_disagree` and
  `lookalike_risk`. Treat every one of them like `ambiguous_candidates`. In a safety check
  they make the medication `ambiguous`, with candidates and a `reason` in words.
- Request bounds on `POST /registry/resolve` are documented: more than 50 medications is
  `422 request.collection_too_large`, and a malformed `sfrx_id` is
  `422 request.sfrx_id_invalid`. A well-formed id no product carries stays the item outcome
  `sfrx_id_unknown`.

### Fixed
- **`equivalent_candidates[]` is a list of objects** (`sfrx_id`, `registry_concept_id`,
  `display_name`, `equivalence_reason`). 3.0.1 declared it as a list of strings, so a
  client validating against the closed schema rejected production responses that list the
  same product in other pack sizes.
- `candidate_medications[]` declares `review_reason_codes` and `informational_reason_codes`,
  which production returns; a 3.0.1 closed-schema client rejected them.
- `enterprise_ocr_prescription_resolve` and `enterprise_ocr_prescription_safety` are
  documented as what they are: they report the resolution and safety state that the
  workflow produces on its own, and do not run either step again.
- `selected_candidate_id` is documented as the selected candidate's `candidate_id`, not its
  `sfrx_id`; the resolve example used the wrong one.

## [3.0.1] - 2026-10-26

### Added
- **Plans are published.** Free, Starter, Growth, Scale and Custom, with prices, daily
  allowances and per-key request rates
  ([Limits and retries](https://docs.saferx.online/api-reference/authentication/rate-limits#plans)).
  - Every plan grants every capability; tiers differ only in volume and rate.
  - A plan can run for a fixed term (an annual term or a complimentary upgrade) and then
    revert on its end date. Your keys follow the plan in force without being re-issued.

- Registry suggest/search items gain optional `primary_name` (the brand) and `package`
  (the pack description).

### Changed
- **Product names follow one rule:** `{name and strength} - {dosage form} - {manufacturer}`,
  e.g. `KLACID 250 - Oral Tablet - KAHIRA`, or `WARFARIN 2 - Oral Tablet - Sanofi`, or in Arabic
  `وارفارين 2 - أقراص - سانوفى`.
  - Names no longer repeat the generic (`WARFARIN 2 WARFARIN Oral Tablet` before) and never show
    the raw `A|B` separator.
  - The ingredients are in the separate `generic` field (`A + B` for a combination).

### Fixed
- The Python and C# clients send a named `User-Agent` (`saferx-pharma-python/<version>`,
  `saferx-pharma-csharp/<version>`). .NET's `HttpClient` sends none by default, and the
  SafeRx edge refused requests without one before they reached the API.
- Docs: you issue, rotate and revoke your own keys in the Partner Portal. Earlier text said
  SafeRx handled them on request.

No request or response schema changed.

## [3.0.0] - 2026-10-26

### Changed (breaking)
- **The safety-check result is redesigned** (`EnterpriseSafetyCheckResult`, `schema_version: 2`)
  for `POST /safety/checks`, `POST /erx/safety-checks`, and the `result` of
  `GET /safety/checks/{check_id}` and of batch items. Every field is built from a stated
  source. Each text is exactly `{en, ar}`, and a value the sources do not state is `null`.

  | Before (2.x) | Now (3.0.0) |
  |---|---|
  | `signals[]` | `findings[]`, with `kind`, `severity`, `action`, `title`, `explanation`, `recommendation`, `medication_refs`, `subjects`, `evidence`, `confidence`, `based_on_context` and `review_required` |
  | `domain_coverage[]` and `unavailable_domains[]` | `domains[]`: each requested domain once, `status` (adds `reference_only`), `reason`, `missing_context` and `release_id` |
  | `resolved_medications[]` | `medications[]`: `ref`, `role` (`new`/`current`), `status`, `selection`, `product` and `candidates` |
  | `context_summary` | `patient_context` (`status`, `applied_fields`) |
  | `risk_display` | `findings[].evidence.source_rating`, the database's own rating |
  | `summary`, `limitations`, `correction_anchors`, `educational_context`, `source_provenance`, `display_obligations`, `result_id`, `surface`, `locale` | replaced by `outcome`, `review.reasons`, `release` and `disclaimer`; `check_id` identifies the result |
  | `confidence` always a number | the source's own confidence, or `null` |

- **Severity bands follow each database's own labels.** Food and allergy findings were one band
  too severe.
- **DDI reference update** rates anticoagulant + aspirin and anticoagulant + NSAID as Major
  (previously Contraindicated).
- **The 422 `enterprise.safety.target_resolution_required` body carries `medications[]`**, so
  candidates are structured instead of embedded in the text.
- **A check stored in the 2.x format returns `410 enterprise.safety.stored_check_format_retired`.**

## [2.1.1] - 2026-10-26

### Added
- **Hosted MCP: three new tools** over the 2.1.0 operations, for six in total:
  - `resolve_allergies` (`POST /allergies/resolve`) resolves reported allergies to
    families. Each result's `patient_context_entry` goes straight into
    `check_medication_safety`'s `patient_context.allergies`.
  - `search_allergy_substances` (`GET /allergies/substances`) is a bounded English and
    Arabic prefix search over families, ingredients and products.
  - `get_safety_check` (`GET /safety/checks/{check_id}`) re-reads a stored check for
    90 days within your organization.
  - Each tool needs its REST operation's entitlement, and each call is 1 `mcp_calls`
    unit.

### Changed
- The REST API, schemas and SDK clients are unchanged; only the version moves (release
  immutability).

## [2.1.0] - 2026-10-25

### Added
- **Allergy reference** (included in plans with safety checks):
  - `GET /allergies/families` lists every allergy family with English and Arabic names,
    clinical significance, reviewed aliases and cross-reactive families (0 units).
  - `GET /allergies/substances?q=` is a prefix search, in English and Arabic, over families,
    single-component ingredients and products that carry allergy data (1 `drug_lookups`
    unit). Ingredients are named by an opaque `substance_id`.
  - `POST /allergies/resolve` resolves up to 50 allergies by text, `family_id`, `sfrx_id` or
    `substance_id` (1 `safety_boards` unit).
  - Every result carries a `patient_context_entry` you can pass unchanged as one
    `patient_context.allergies[]` entry of a safety check; it resolves to the same families
    there.
- **Stored checks**: every `POST /safety/checks` and `POST /erx/safety-checks` response
  carries a `check_id`. `GET /safety/checks/{check_id}` returns the stored inputs and result
  for 90 days, to any key of your organization (0 units). Other organizations get `404`.
- **Asynchronous batches**: `POST /safety/check-batches` takes up to 100 items. It returns
  `202` with one `check_id` per item; poll each with `GET /safety/checks/{check_id}`
  (`pending`, then `completed` or `failed`). A batch costs 1 `safety_boards` unit per
  evaluated item, and nothing for a failed item.
- **Request size limits**: JSON bodies are capped at 2 MiB (`413 request.body_too_large`).
  Collections are capped at 100 batch items and at 50 medications, allergy-resolve items or
  registry-resolve items (`422 request.collection_too_large`). Oversized requests are
  refused before anything is charged.

### Fixed
- An allergy given only as text in `patient_context.allergies` (for example
  `{"input_text": "amoxicillin"}`) now produces allergy findings. Previously Enterprise
  checks matched allergies only by explicit family or product identifiers.
- Common class words now resolve to their allergy family: "penicillin", "statins",
  "PPI", "بنسلين" and 79 more reviewed aliases.

### Removed
- Nothing is deferred any more. The five operations formerly marked `x-status: deferred` are
  available and included in the SDKs.

## [2.0.5] - 2026-10-21

### Added
- `enterprise_erx_safety_check` has a working request contract. `erx_payload` is a structured
  prescription: `prescription_ref`, `lines[]` (1-50; `line_ref`, `input_text` and/or `sfrx_id`,
  `dose_text`/`route`/`dosage_form` to pick the product, `frequency_text`/`duration_text`
  echoed only), `current_medications[]` and `patient_context`. `requested_domains` is optional.
  The response is a `SafetyCheckResponse` with an `erx` echo of the prescription, line by line.
  Until this release no documented eRx body could succeed: the previous `erx_payload` was an
  empty closed object the backend refused.

### Changed
- Self-serve plans (Free, Trial) have a short-term per-key ceiling in addition to the daily
  quota. A trip returns `429 quota.exceeded` with `quota.window: "hour"`. Paid plans are
  unaffected. The rate-limits page now also states that daily quota is a rolling 24-hour
  window, not a fixed calendar day.

### Fixed
- `SafetyCheckResponse` `signals[].risk_display.raw_source_label` is nullable; production
  returns `null` when the source carries no native label.
- The five deferred operations declare the `503 capability_unavailable` they return to an
  entitled caller, beside the `403 API_KEY_NOT_ENTITLED` every other caller receives.
- Enterprise OCR responses now match the published `PrescriptionCreated` and `PrescriptionResult`
  schemas (no extra fields; complete `educational_context`). `enterprise_ocr_prescription_read`,
  `resolve`, `safety` and `review` no longer fail with a gateway 502, and
  `enterprise_ocr_prescription_events` returns `text/event-stream` as documented. A backend
  4xx on eRx or OCR now reaches the caller with its real status instead of a 503 gateway
  error. (Server-side fixes; no SDK change.)
- Quota now works as documented (server-side, 2026-10-22). Each of the five classes
  (`drug_lookups`, `autocomplete`, `safety_boards`, `ocr_prescriptions`, `mcp_calls`) is one
  shared daily allowance, and a quota error names the class in `quota.metric`. A safety or eRx
  check costs 1 unit (it cost 2), and eRx checks share the `safety_boards` pool. OCR follow-up
  calls and MCP protocol requests that run no tool cost 0, and a request SafeRx refuses
  (`4xx`) costs nothing. Before this fix each operation had its own counter and every call was
  charged an extra unit. Registry lookups are now capped at the published daily allowance.

## [2.0.4] - 2026-10-21

A support ticket could not run a DDI check at all: plain names returned
`422 target_resolution_required`, and `sfrx_id` values returned `503`. The
backend now resolves the way customers write medicines; this release carries
the contract and client side.

### Added
- **Medications may be given by `sfrx_id` alone.** `input_text` is optional
  when `sfrx_id` is present on `enterprise_safety_check` and
  `enterprise_registry_resolve` (and the hosted MCP tools). An explicit
  `sfrx_id` is authoritative and an unknown one is reported as
  `sfrx_id_unknown`, never replaced by a text match.
- **`dose_text`, `route` and `dosage_form` on safety-check medications.** They
  select the registry product (strength, route, form) and are not read by the
  safety evaluation. Inline qualifiers in `input_text` ("Warfarin 5 mg tablet",
  "Augmentin 1g", Arabic units) are parsed the same way.
- **A bare name runs the check.** "Warfarin" or "Aspirin" is evaluated as its
  default systemic variant with `review.required: true`,
  `default_variant_selected` (or `equivalent_product_selected`) in the reason
  codes, and a limitation naming the product and how to pin it.
- **`resolved_medications[]`** on `SafetyCheckResponse`: which registry product
  each request medication was evaluated as, with `resolution_status` and
  `review_reason_codes` (table in the Safety results concept page).

- **`enterprise_capabilities` and `enterprise_status` are available.** Both were
  published as deferred while production had been serving them to every entitled
  key; they are promoted with their real schemas (`EnterpriseCapabilities`,
  `EnterpriseStatus`), SDK methods and example fixtures, live-verified on
  2026-10-21. 16 operations are now available, 5 remain deferred.
- **Idempotent replay.** A retry with the same `Idempotency-Key` and body returns
  the original response with `X-SafeRx-Idempotent-Replay: true`; the same key with
  a different body is `409 quota.idempotency.conflict` (Rate limits page).
- **`SafetyCheckResponse` declares every field production returns**:
  `context_summary.context_sources`, `SafetySignal.risk_display` / `title_origin` /
  `patient_context_attribution`, `LocalizedString.ar_normalized` / `eg_ar` /
  `source_locale`, and internal provenance and metadata fields. A strict client built
  to 2.0.3 rejected real responses.

### Fixed
- A retry with the same `Idempotency-Key` returned a 503 error on every
  idempotency-governed operation (safety check, e-Rx check, OCR create), so the SDKs'
  retry loops never recovered from a transient failure. Server-side defect, fixed
  2026-10-21.
- The hosted MCP tools `check_medication_safety` and `resolve_medications`
  answered every real call with `isError: "SafeRx rejected an invalid upstream
  response"`. Server-side defect in output validation, fixed 2026-10-21.
- Deferred operations denied inconsistently: four returned `503
  capability_unavailable` to callers without the bundle, one returned the
  documented `403 API_KEY_NOT_ENTITLED`. Every route now authenticates and checks
  entitlement first; `503 capability_unavailable` is reserved for an entitled
  caller of a disabled capability (Authentication overview, "Denial order").
- Internal adapter telemetry fields leaked on every `domain_coverage` item. Removed
  server-side; the published item schema was already right.
- `frequency_text` was advertised on safety-check medications but the backend
  refused it with `422`; it is removed from the contract and the MCP server
  schema. The backend now names the refused field in `request_invalid`.
- A one-character or over-long `input_text` next to other medications no longer
  fails the whole request (it was a `503 dependency_unavailable`); that entry is
  `unresolved` with `query_rejected` and the rest are evaluated.

## [2.0.3] - 2026-09-23

External developer verification pass (published 2.0.2 packages, public repository
and docs.saferx.online only, real signed calls against production) found the
defects below. Backend corrections shipped in SafeRx production the same day;
this release carries the client and contract side.

### Fixed
- **Python and TypeScript clients reused the first attempt's nonce, timestamp,
  and signature on every retry.** The API rejects a reused nonce as a replay,
  so any transient `429`/`502`/`503`/`504` followed by the client's own retry
  ended in a hard denial instead of the retried result. Both clients now sign
  every attempt afresh (same `X-Request-ID` and `Idempotency-Key`, new nonce).
  The C# client already did this. Regression-tested behaviorally.
- **The Postman collection could never sign a request**: its pre-request
  script declared `query` twice (a syntax error, so it never ran) and signed
  an undefined `path`. It also targeted `/status` and `/capabilities`, two
  deferred operations no key can reach. Rewritten to a working
  `saferx-hmac-sha256-v1` implementation covering registry search,
  autocomplete, resolve, safety capabilities, and a safety check.
- `LocalizedString.en`/`.ar` no longer require a non-empty string: real
  registry records carry an empty string where no text exists in that
  language (for example `route.ar` on many products), so a strict validator
  rejected every live search, autocomplete, and product-detail response.
- `SourceProvenance` documents `arabic_content_snapshot_id`, present on every
  registry response; internal provenance and diagnostic fields are stripped
  server-side.
- `RegistryProductDetail`: documented `pharmacology.mechanism`,
  `pharmacology.summary`, `prose_details.directions_en`, and
  `warnings.warnings_en`, all returned live and previously undeclared;
  internal provenance and diagnostic fields are stripped server-side.
- `ProblemDetails.code` now documents the signed-request denial codes. Until
  this release every authentication or authorization failure was a single
  `403 API_KEY_DENIED`, so a wrong signature, a replayed nonce, and a missing
  entitlement were indistinguishable; the API now returns `401` with
  `API_KEY_INVALID` / `API_KEY_SIGNATURE_INVALID` / `API_KEY_TIMESTAMP_INVALID`
  / `API_KEY_NONCE_REJECTED`, and `403` with `API_KEY_NOT_ENTITLED` /
  `API_KEY_EXPIRED` / `API_KEY_DENIED`. The authentication guide carries the
  table.
- MCP guide: a key without `mcp_standard` is denied at the gateway for every
  JSON-RPC method (there is no filtered `tools/list`), and the hosted MCP
  endpoint no longer returns internal policy identifiers in its denials.
- Developer access guide: links the actual self-service signup page and states
  that `enterprise_free` grants every documented surface (registry, safety,
  eRx, OCR, hosted MCP). Keys now consistently derive their access from the
  organization's active plan.
- Key rotation and revocation are described as handled by SafeRx on request;
  the Partner portal key console is not yet self-service, and the previous
  wording told developers to use it.
- `enterprise_capabilities`, `enterprise_status`, `enterprise_safety_check_read`,
  `enterprise_safety_check_batch`, `enterprise_allergy_resolve`,
  `enterprise_allergy_families`, and `enterprise_allergy_substances` were
  documented as returning `501` once reached. No backend implements them and
  no plan grants them, so every caller gets `403` (now `API_KEY_NOT_ENTITLED`).
  Corrected the documented response for all seven.
- Registry search, autocomplete, and product-detail responses no longer carry
  undeclared internal metadata fields (stripped server-side).

### Added
- `RegistryProductSummaryList` and `RegistrySuggestionList` items document
  `manufacturer`, `product_tier`, `name_strength`, `match_reason`, `score`,
  and (for suggestions) `generic`/`strength`/`supplier`/`pharma_uses`/
  structured `match`.
- `MedicationResolution.candidates` rebuilt to the real shape
  (`candidate_id`, `confidence`, `display_name`, `normalized_name`,
  `dosage_form`, `route`, `manufacturer`, `strength`, `ingredient_names`,
  `match_reasons`, `equivalent_candidates`, `registry_concept_id`, `review`,
  `source_provenance`).

### Changed
- `scripts/release_preflight.py` fails if `release/current.yaml`'s
  `release_version` matches an already-tagged (`vX.Y.Z`) release whose
  `openapi/enterprise-v1.yaml`, `openapi/components.yaml`, or
  `release/current.yaml` content differs from what is checked in: a corrected
  contract always ships under a new version.

## [2.0.2] - 2026-08-15

### Fixed
- `ProblemDetails` was missing `operation_id` and `path`, both present on
  every real error response (confirmed against a live signed request to
  production); added both.
- `enterprise_registry_resolve`'s request schema required response-shaped
  fields no client could construct; corrected to the real
  locale + medications[] contract also used by the hosted MCP.
- `enterprise_erx_safety_check`'s request schema was an inline empty-object
  placeholder that rejected any real request; added the real
  `ErxSafetyCheckRequest` schema (`erx_payload` + `locale`).
- `SafetyCapabilities`'s response schema didn't match the real backend
  contract at all; rebuilt from the real shape (`domains`, `available`,
  `status`, snapshot IDs).
- `RegistryProductDetail`, `RegistryProductSummaryList`, and
  `RegistrySuggestionList` used invented field names (`display_name`,
  `generic_name`) instead of the real `tradename`/`generic` — affected
  three actively-available operations.
- `PrescriptionResult.candidate_medications`/`.transitions` and
  `SafetySignal.evidence_refs` were typed as always-empty objects that
  would reject any real populated response; given their real structure.
  `PrescriptionResult` was also missing the required `document_context`
  field.
- Removed inert internal gateway routing metadata previously emitted in
  generated SDK clients.
- SDK clients now honor `Retry-After` and retry `429`, and support real
  `multipart/form-data` signing for `enterprise_ocr_prescription_create`
  (previously uncallable from any SDK — bodies were always JSON-encoded).

### Added
- `examples/` — synthetic request/response fixtures for every available
  operation, validated against the real bundled OpenAPI schemas in CI.
- Every operation now has a summary and description; every public schema
  property now has a description.
- Hosted MCP promoted to `preview` — the three tools
  (`resolve_medications`, `check_medication_safety`,
  `get_safety_capabilities`) are documented at
  `/api/enterprise-mcp/v1/mcp`.
- New guides: Medication Identity, Patient Context, Safety Results,
  Registry Operations, eRx Safety Integration, OCR Prescription Lifecycle,
  Allergy Reference (documented as not yet available -- still 501 upstream).

### Changed
- Repository reorganized: SDKs moved under `packages/`;
  the OpenAPI spec is now a single source of truth (`openapi/enterprise-v1.yaml`)
  mirrored into Fern via symlinks instead of hand-duplicated copies; release
  manifest renamed from a version-stamped filename to `release/current.yaml`.
- Public documentation pages corrected to reflect that the SDKs are actually
  published (they previously, incorrectly, described themselves as unpublished).
- Quickstart, developer access, welcome, and terms pages corrected: the
  existing `enterprise_free` plan has real self-service signup (previous
  wording flatly claimed no self-service issuance existed at all).
- Security & Compliance pages expanded to cover credential storage,
  server-side-only SDK use, prohibited logging, synthetic-data testing,
  and incident reporting.
