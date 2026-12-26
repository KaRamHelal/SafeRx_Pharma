# SafeRx

Signed .NET client for the [SafeRx Enterprise API](https://docs.saferx.online).

**Server-side use only.** This client signs every request with your API key
as the HMAC secret -- never embed it in browser, Blazor WebAssembly, or
client-controlled code.

```xml
<PackageReference Include="SafeRx" Version="4.5.0" />
```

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
    new {
        locale = "en",
        medications = new[] { new { input_text = "Augmentin 1g" } },
        requested_domains = new[] { "ddi" }
    },
    idempotencyKey: Guid.NewGuid().ToString() // new request = new key
);
```

## Clinical & Licensing Notice

- **Clinical disclaimer:** SafeRx provides pharmaceutical reference and educational medication-safety data for licensed healthcare workflows. It is **not a medical device**, does not provide medical advice or dispensing authorization, and does not replace qualified pharmacist or physician judgment. Callers must enforce `review.required` and `outcome.blocked` states returned by the API.
- **Licensing:** This SDK package is MIT-licensed. Hosted SafeRx Enterprise API access and clinical/registry data remain proprietary under [saferx.online/terms](https://saferx.online/terms).

Full docs: https://docs.saferx.online
