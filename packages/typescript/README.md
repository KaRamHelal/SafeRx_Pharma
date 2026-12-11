# saferx-pharma-sdk

Signed TypeScript client for the [SafeRx Enterprise API](https://docs.saferx.online).

**Server-side use only.** This client signs every request with your API key
as the HMAC secret -- never import or bundle it into browser or
client-controlled code.

```bash
npm install saferx-pharma-sdk
```

```typescript
import { SafeRxClient } from "saferx-pharma-sdk";

const client = new SafeRxClient(
  "https://saferx.online/api/enterprise/v1",
  process.env.SAFERX_API_KEY!,
);

const result = await client.request("enterprise_safety_check", {
  body: {
    locale: "en",
    medications: [{ input_text: "Augmentin 1g" }],
    requested_domains: ["ddi"],
  },
  idempotencyKey: crypto.randomUUID(), // new request = new key
});
```

## Clinical & Licensing Notice

- **Clinical disclaimer:** SafeRx provides pharmaceutical reference and educational medication-safety data for licensed healthcare workflows. It is **not a medical device**, does not provide medical advice or dispensing authorization, and does not replace qualified pharmacist or physician judgment. Callers must enforce `review.required` and `outcome.blocked` states returned by the API.
- **Licensing:** This SDK package is MIT-licensed. Hosted SafeRx Enterprise API access and clinical/registry data remain proprietary under [saferx.online/terms](https://saferx.online/terms).

Full docs: https://docs.saferx.online
