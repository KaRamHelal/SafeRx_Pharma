<p align="center">
  <a href="https://docs.saferx.online">
    <img src="fern/docs/assets/github-social-preview.png" alt="SafeRx Enterprise API — Bilingual Medication Safety & Pharmaceutical Reference API" width="100%" />
  </a>
</p>

<p align="center">
  <a href="https://github.com/KaRamHelal/SafeRx_Pharma/actions/workflows/public-release-preflight.yml"><img src="https://img.shields.io/github/actions/workflow/status/KaRamHelal/SafeRx_Pharma/public-release-preflight.yml?branch=main&style=flat-square&label=Preflight" alt="Public Release Preflight" /></a>
  <a href="https://github.com/KaRamHelal/SafeRx_Pharma/releases/tag/v4.5.0"><img src="https://img.shields.io/badge/release-v4.5.0-065f46?style=flat-square" alt="Release v4.5.0" /></a>
  <a href="https://pypi.org/project/saferx-pharma/"><img src="https://img.shields.io/pypi/v/saferx-pharma?style=flat-square&label=PyPI&color=0f766e" alt="PyPI saferx-pharma" /></a>
  <a href="https://www.npmjs.com/package/saferx-pharma-sdk"><img src="https://img.shields.io/npm/v/saferx-pharma-sdk?style=flat-square&label=npm&color=0f766e" alt="npm saferx-pharma-sdk" /></a>
  <a href="https://www.nuget.org/packages/SafeRx"><img src="https://img.shields.io/nuget/v/SafeRx?style=flat-square&label=NuGet&color=0f766e" alt="NuGet SafeRx" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/SDKs-MIT-334155?style=flat-square" alt="MIT License for SDKs & Contract" /></a>
</p>

<p align="center">
  <strong>Bilingual (English / Arabic) Medication Safety, Drug-Interaction &amp; Pharmaceutical Reference API for Pharmacies, EHRs, Prescribers, and Healthcare AI Agents in Egypt &amp; MENA.</strong>
</p>

<p align="center">
  <a href="https://docs.saferx.online">Documentation</a> &middot;
  <a href="https://docs.saferx.online/api-reference/authentication/developer-portal">Get Free API Key</a> &middot;
  <a href="https://docs.saferx.online/api-reference/getting-started/quickstart">Quickstart</a> &middot;
  <a href="https://docs.saferx.online/guides/ai-integration/mcp-server">Hosted MCP Server</a> &middot;
  <a href="openapi/enterprise-v1.yaml">OpenAPI 3.1.1</a> &middot;
  <a href="#العربية--ملخص-سريع">العربية</a>
</p>

---

This repository publishes the public **SafeRx Enterprise API** surface: the closed-schema **OpenAPI 3.1.1** specification (`24` live operations; every object schema closed except two typed per-domain maps), deterministic zero-dependency signed SDKs for **Python**, **TypeScript**, and **.NET 8 / C#**, validated request/response fixtures, a signed Postman collection, and the documentation source powering [docs.saferx.online](https://docs.saferx.online).

Self-service keys for the `enterprise_free` tier are issued directly through the [Developer Portal](https://docs.saferx.online/api-reference/authentication/developer-portal).

## Core Capabilities

| Capability | What SafeRx Delivers |
|---|---|
| **6-Domain Clinical Safety (`schema_version: 2`)** | Drug–drug interactions (`ddi`), pregnancy &amp; lactation (`pllr`), `clinical_dose`, `food_interactions`, `meal_timing`, and `allergy` checks with bilingual `{en, ar}` findings, source evidence ratings, and fail-closed `blocked` / `review.required` gating, plus an optional `duplicate_therapy` section (same medicine or same class twice in one check). Non-pharmaceutical items (cosmetics, devices, food products) are identified by `product_tier`, named, and left out of the check (`non_pharma_product`); herbals, vitamins and supplements are named and stay in it. |
| **Bilingual Egyptian Drug Registry** | Autocomplete, search, medication resolution, product detail, generic equivalents and same-class therapeutic peers, and ingredient lookup across three registry tiers (`SRX-` pharma, `SRX-S-` semi-pharma, `SRX-N-` non-pharma) with Arabic/English normalization and `0` wrong selections across `1,562` golden-set registry rule tests (they measure the matching rules, not real handwriting or OCR). |
| **Prescription Photo OCR &amp; Review** | Dual-read prescription photo upload (`multipart/form-data`, up to `20 MiB`), unblended `reading` vs. `match` certainty, automated safety linkage, and per-line pharmacist review decisions. |
| **eRx &amp; Batch Safety Workflows** | Structured e-prescription safety checks (`POST /erx/safety-checks`), 90-day stored check retrieval (`GET /safety/checks/{check_id}`), and asynchronous batch checks (up to `100` items). |
| **Hosted MCP Server (Preview)** | Stateless Streamable HTTP Model Context Protocol endpoint (`2025-06-18`) exposing `11` bounded clinical tools for AI agents with zero local process setup. |
| **Closed-Schema &amp; Signed Boundary** | `additionalProperties: false` on every JSON object schema except two typed per-domain maps, `saferx-hmac-sha256-v1` per-request signing with nonce replay protection, `Idempotency-Key` replay, and RFC 9457 Problem Details errors. |

## Architecture

```mermaid
flowchart TB
    A["Your Backend / EHR / Pharmacy POS / AI Agent"] -->|"Signed HTTPS (saferx-hmac-sha256-v1)"| B["SafeRx Enterprise Gateway<br/>https://saferx.online/api/enterprise/v1"]
    A -.->|"Streamable HTTP MCP (2025-06-18)"| M["Hosted MCP Server (Preview)<br/>https://saferx.online/api/enterprise-mcp/v1/mcp"]
    M --> B
    B --> C["Bilingual Drug Registry<br/>Autocomplete · Search · Resolve · Detail"]
    B --> D["6-Domain Safety Engine<br/>DDI · PLLR · Dose · Food · Meal · Allergy"]
    B --> E["Dual-Read Prescription OCR<br/>Upload · Events · Resolve · Pharmacist Review"]
    C --> F["Closed-Schema Bilingual Response {en, ar}<br/>schema_version: 2 · evidence · review.required · disclaimer"]
    D --> F
    E --> F
```

## Official SDKs (Zero Runtime Dependencies)

All three official clients are deterministically generated from [`openapi/enterprise-v1.yaml`](openapi/enterprise-v1.yaml), sign every request and retry attempt with fresh timestamps and nonces, support `multipart/form-data` OCR uploads, honor `Retry-After` on `429`/`5xx` (never retrying `quota.exceeded`), and send one `Idempotency-Key` on every retry of a POST so a retry is never charged twice.

| Language | Package | Install | Registry |
|---|---|---|---|
| **Python** (`>=3.11`) | `saferx-pharma` | `pip install saferx-pharma` | [PyPI](https://pypi.org/project/saferx-pharma/) |
| **TypeScript / Node** (`>=20`) | `saferx-pharma-sdk` | `npm install saferx-pharma-sdk` | [npm](https://www.npmjs.com/package/saferx-pharma-sdk) |
| **C# / .NET** (`.NET 8`) | `SafeRx` | `dotnet add package SafeRx` | [NuGet](https://www.nuget.org/packages/SafeRx) |

> [!WARNING]
> **Server-side use only.** Your Enterprise API key is also your HMAC signing secret. Never import, bundle, or embed any SafeRx SDK or signing key in browser, Blazor WebAssembly, mobile, or other client-controlled code. Call SafeRx from your backend service and return only the bounded results to client apps.

## Quickstart

Use a fresh idempotency key for each new request; a retry of the *same* request must reuse its key. Reusing a key with a different body is refused with `409 quota.idempotency.conflict`.

### Python

```python
import os
import uuid

from saferx_pharma import SafeRxClient

client = SafeRxClient(
    base_url="https://saferx.online/api/enterprise/v1",
    api_key=os.environ["SAFERX_API_KEY"],
)

result = client.enterprise_safety_check(
    body={
        "locale": "en",
        "medications": [
            {
                "client_medication_id": "rx-line-1",
                "input_text": "Warfarin 5 mg tablet",
                "role": "target_medication",
            },
            {
                "client_medication_id": "current-1",
                "input_text": "Aspirin 81 mg tablet",
                "role": "current_medication",
            },
        ],
        "requested_domains": ["ddi"],
    },
    idempotency_key=str(uuid.uuid4()),  # new request = new key; a retry of the SAME request reuses its key
)
print(result["outcome"], result["review"]["required"])
```

<details>
<summary><strong>TypeScript / Node.js example</strong></summary>

```typescript
import { SafeRxClient } from "saferx-pharma-sdk";

const client = new SafeRxClient(
  "https://saferx.online/api/enterprise/v1",
  process.env.SAFERX_API_KEY!,
);

const result = await client.request("enterprise_safety_check", {
  body: {
    locale: "en",
    medications: [
      { client_medication_id: "rx-line-1", input_text: "Warfarin 5 mg tablet", role: "target_medication" },
      { client_medication_id: "current-1", input_text: "Aspirin 81 mg tablet", role: "current_medication" },
    ],
    requested_domains: ["ddi"],
  },
  idempotencyKey: crypto.randomUUID(), // new request = new key; a retry of the SAME request reuses its key
});
```

</details>

<details>
<summary><strong>C# / .NET 8 example</strong></summary>

```csharp
using SafeRx;

using var http = SafeRxClient.CreateHttpClient();
var client = new SafeRxClient(
    http,
    new Uri("https://saferx.online/api/enterprise/v1"),
    Environment.GetEnvironmentVariable("SAFERX_API_KEY")!
);

var result = await client.RequestAsync(
    "enterprise_safety_check",
    body: new {
        locale = "en",
        medications = new object[] {
            new { client_medication_id = "rx-line-1", input_text = "Warfarin 5 mg tablet", role = "target_medication" },
            new { client_medication_id = "current-1", input_text = "Aspirin 81 mg tablet", role = "current_medication" }
        },
        requested_domains = new[] { "ddi" }
    },
    idempotencyKey: Guid.NewGuid().ToString() // new request = new key; a retry of the SAME request reuses its key
);
```

</details>

<details>
<summary><strong>Sample closed-schema bilingual response (<code>schema_version: 2</code>)</strong></summary>

Excerpt from the schema-verified fixture [`examples/enterprise/enterprise_safety_check.json`](examples/enterprise/enterprise_safety_check.json):

```json
{
  "schema_version": 2,
  "check_id": "chk_0f1e2d3c4b5a69788796a5b4c3d2e1f0",
  "outcome": {
    "action": "urgent_review",
    "alert_count": 1,
    "blocked": false,
    "finding_count": 1,
    "highest_severity": "high"
  },
  "medications": [
    {
      "ref": "rx-line-1",
      "status": "resolved",
      "selection": "exact",
      "product": {
        "sfrx_id": "SRX-010-000334",
        "name": { "en": "MAREVAN 5 MG 102 TABS.", "ar": "ماريفان 5 مجم 102 قرص" },
        "generic": { "en": "WARFARIN", "ar": "وارفارين" }
      }
    }
  ],
  "findings": [
    {
      "domain": "ddi",
      "severity": "high",
      "action": "urgent_review",
      "review_required": true,
      "title": {
        "en": "Taking aspirin with warfarin increases the risk of bleeding.",
        "ar": "تناول الأسبرين مع الوارفارين يزيد خطر النزيف."
      },
      "recommendation": {
        "en": "Monitor INR/PT. Watch for signs of bleeding (bruising, blood in urine/stool).",
        "ar": "راقب INR/PT. انتبه لعلامات النزيف (كدمات، دم في البول/البراز)."
      },
      "evidence": {
        "grade": "curated_reference",
        "source_rating": { "value": 3, "label": { "en": "Major", "ar": "شديد" } }
      }
    }
  ],
  "review": {
    "required": true,
    "minimum_reviewer_role": "qualified_professional"
  }
}
```

</details>

## Hosted MCP Server (Preview)

SafeRx provides a hosted, stateless **Streamable HTTP** MCP server (protocol `2025-06-18`) at `https://saferx.online/api/enterprise-mcp/v1/mcp` authenticated by **OAuth 2.1 sign-in** with a SafeRx account (MCP clients that support dynamic client registration; no key to create), with an **MCP key** (create one in the Partner Portal: "MCP key (for AI tools)") sent as `Authorization: Bearer <key>`, or with a signed standard key (`saferx-hmac-sha256-v1`). OAuth needs an organization with an active plan that includes the MCP, applies to this endpoint only (never the REST API), and a person ends a connection under "Connected AI apps" on their SafeRx account page. It is included in the self-service `enterprise_free` plan. An MCP key works on this endpoint only, never on the REST API. A bearer key has no per-request replay protection: keep it secret, use one per tool and revoke it if exposed. See the [MCP Server guide](https://docs.saferx.online/guides/ai-integration/mcp-server) and [Connect an AI tool](https://docs.saferx.online/guides/ai-integration/connect-an-ai-tool) (OAuth sign-in, Codex, Claude Code, Claude API, OpenAI Responses API).

| MCP Tool | Purpose |
|---|---|
| `resolve_medications` | Bounded bilingual resolution of medication names or `sfrx_id`s |
| `check_medication_safety` | Multi-domain clinical safety check with request-scoped patient context |
| `get_safety_capabilities` | Inspect active safety domains and snapshot release IDs |
| `get_safety_check` | Retrieve a stored safety check within its 90-day retention window |
| `resolve_allergies` | Normalize reported allergies into `patient_context.allergies` |
| `search_allergy_substances` | Search allergy substances across English and Arabic terms |
| `find_generic_equivalents` | Generic equivalents of one product (T0 same strength, but a different dosage form or release may not be directly interchangeable; T1 another strength, not interchangeable without a prescriber's dose review) |
| `find_therapeutic_peers` | Same-class therapeutic peers of one product (T2, T3); never equivalents |
| `find_pregnancy_lactation_peers` | Curated, trimester- and lactation-aware lower-risk therapeutic peer options for one product |
| `submit_prescription_ocr` | Submit a prescription image for dual-read OCR extraction |
| `get_prescription_ocr_result` | Poll OCR extraction, resolution, and pharmacist review status |

## Authentication (`saferx-hmac-sha256-v1`)

Every Enterprise REST request, and every signed Hosted MCP request, carries four signing headers (the Hosted MCP also accepts an MCP key as a bearer token, or an OAuth 2.1 sign-in):

- `X-SafeRx-API-Key`
- `X-SafeRx-Timestamp` (ISO-8601 UTC)
- `X-SafeRx-Nonce` (unique per attempt; replays are rejected)
- `X-SafeRx-Signature` (URL-safe base64 HMAC-SHA256 over uppercase method, escaped path, RFC 3986-sorted query, lowercase SHA-256 body hash, timestamp, and nonce)

See [Authentication overview](https://docs.saferx.online/api-reference/authentication/overview) for the exact canonical string and worked verification vector, and [Limits and retries](https://docs.saferx.online/api-reference/authentication/rate-limits) for plans and rate limits.

## Repository Layout &amp; Local Verification

```text
openapi/enterprise-v1.yaml  # Public OpenAPI 3.1.1 contract (24 ops)
openapi/components.yaml     # Closed schemas (additionalProperties: false)
packages/python/            # Generated Python SDK (saferx-pharma)
packages/typescript/        # Generated TypeScript SDK (saferx-pharma-sdk)
packages/csharp/            # Generated .NET 8 SDK (SafeRx)
examples/enterprise/        # Schema-validated request/response fixtures
postman/                    # Signed Postman collection: core flows only; the OpenAPI is the complete reference
fern/                       # Source for docs.saferx.online
release/current.yaml        # Current public release manifest (v4.5.0)
scripts/                    # Preflight, SDK generator & validators
tests/                      # Contract, signing & schema test suite
```

Run the full local validation suite:

```bash
python3 scripts/release_preflight.py
python3 scripts/generate_enterprise_sdks.py --check
python3 scripts/render_fern_changelog.py --check
python3 scripts/build_example_fixtures.py --check
python3 scripts/validate_examples.py
python3 -m pytest tests/ -v
```

## Clinical &amp; Regulatory Disclaimer

> [!IMPORTANT]
> **Not a medical device.** SafeRx Enterprise API provides pharmaceutical reference and educational medication-safety information for qualified healthcare workflows. It does **not** provide medical advice, diagnosis, treatment, or dispensing authorization, and does **not** replace licensed pharmacist or physician judgment. Integrating applications are responsible for enforcing `review.required`, `review.minimum_reviewer_role`, and `outcome.blocked` states before relying on any response. Never submit real patient records when testing; use synthetic data only (see [SECURITY.md](SECURITY.md)).

## Licensing

- **This repository** (OpenAPI specifications, generated SDKs, examples, Postman collection, scripts, and documentation source): **MIT License** — see [LICENSE](LICENSE).
- **Hosted SafeRx Enterprise API &amp; clinical/registry datasets**: **Proprietary** commercial service governed by [saferx.online/terms](https://saferx.online/terms).

---

<div dir="rtl" lang="ar">

## العربية — ملخص سريع

**واجهة SafeRx Enterprise API** هي واجهة برمجة تطبيقات ثنائية اللغة (العربية والإنجليزية) **لفحص التفاعلات الدوائية** و**المراجع الدوائية وسلامة الدواء**، مبنية لخدمة الصيدليات والمستشفيات وأنظمة السجلات الطبية الإلكترونية (EHR) وتطبيقات الذكاء الاصطناعي الطبي في مصر والشرق الأوسط.

- **فحص التعارض الدوائي عبر 6 نطاقات سريرية:** التداخلات الدوائية (`ddi`)، الحمل والرضاعة (`pllr`)، الجرعات السريرية (`clinical_dose`)، تفاعلات الطعام (`food_interactions`)، توقيت الوجبات (`meal_timing`)، والحساسية الدوائية (`allergy`) مع نتائج موثّقة بالعربية والإنجليزية.
- **قاعدة بيانات الأدوية المصرية:** بحث وإكمال تلقائي وتحديد دقيق للمنتجات الدوائية (<code dir="ltr">SRX-</code> و<code dir="ltr">SRX-S-</code> و<code dir="ltr">SRX-N-</code>) مع دعم الأسماء التجارية والتركيبات والجرعات باللغة العربية.
- **قراءة الروشتات الطبية (Prescription OCR):** رفع صور الروشتات بقراءة مزدوجة ومراجعة صيدلانية لكل سطر قبل الاعتماد.
- **مكتبات برمجية رسمية وموقّعة (<code dir="ltr">HMAC-SHA256</code>):** متاحة مباشرة للـ **Python** (<code dir="ltr">saferx-pharma</code>) و**TypeScript** (<code dir="ltr">saferx-pharma-sdk</code>) و**C# / .NET 8** (<code dir="ltr">SafeRx</code>)، بالإضافة إلى خادم **Hosted MCP** بـ 11 أداة جاهزة لوكلاء الذكاء الاصطناعي.
- **تنبيه سريري:** توفر واجهة SafeRx معلومات دوائية مرجعية وتعليمية حول سلامة الدواء للمختصين المؤهلين فقط؛ وهي **ليست جهازًا طبيًا** ولا تُعد نصيحة طبية أو تفويضًا بصرف الدواء ولا تغني عن مراجعة الصيدلي أو الطبيب المختص.

للحصول على مفتاح API مجاني عبر بوابة المطورين: [docs.saferx.online](https://docs.saferx.online/api-reference/authentication/developer-portal)

</div>

## Upgrading from 3.x

See the [4.0.0 migration guide](https://docs.saferx.online/api-reference/core-concepts/alternatives#migrate-from-3x-to-400) for registry operations, MCP tools, scoped duplicate checks and OCR changes.
