# VIN Decoder API Research for GearLog

All sources accessed **2026-12-08** unless noted otherwise.

**Question:** Which external VIN decoder API should GearLog use to fill in year, make, and model (and optionally engine) from a 17-character VIN, with a manual-entry fallback when the lookup fails ([project-idea.md](../../project-idea.md), Business Requirement 2)?

**Candidates:** NHTSA vPIC (primary), Auto.dev, CarMD (the CarMD API is now branded CarScan).

**Verification key:**
- **[verified]**: observed in a live API response on 2026-12-08.
- **[doc]**: taken from official documentation and not checked against a live call.
- **[archived]**: taken from an Internet Archive snapshot of the vendor's own page because the live page could not be reached.

---

## 1. NHTSA vPIC (Vehicle Product Information Catalog)

### Documentation
- API home and endpoint list: <https://vpic.nhtsa.dot.gov/api/>
- FAQ: <https://vpic.nhtsa.dot.gov/api/Home/Index/FAQ>

### Pricing and terms
- The service is free. The FAQ says "the services provided on the API are free for use by the public" and calls it part of NHTSA's Open Data initiatives ([FAQ](https://vpic.nhtsa.dot.gov/api/Home/Index/FAQ)).
- There are no paid tiers.
- **Commercial use and attribution are not addressed** on the API page or the FAQ. I found no vPIC-specific terms of use. Unverified: I did not confirm whether a general NHTSA or DOT website policy applies.

### Rate limits
- **No exact number is published.** The API page says: "Users/Applications attempting to use vPIC APIs will be controlled by an automated traffic rate control mechanism" ([API home](https://vpic.nhtsa.dot.gov/api/)).
- **Conflict:** the FAQ says "No there is no limit to the amount of actions that can be run on the API per day." It also asks that large batch jobs run "at night (based on EST, or on the weekend)" ([FAQ](https://vpic.nhtsa.dot.gov/api/Home/Index/FAQ)). The best reading is that there is no daily quota but there is unpublished throttling.
- The batch endpoint is limited to "max 50 VINs per batch" ([API home](https://vpic.nhtsa.dot.gov/api/)).
- **[verified]** The live response headers on 2026-12-08 had no `X-RateLimit-*` headers.

### Authentication
- None. The FAQ says "There is no need to register your application to use the services" ([FAQ](https://vpic.nhtsa.dot.gov/api/Home/Index/FAQ)).
- **[verified]** Calls without a key or any headers succeed.

### Base URL and the `format` parameter
- Base URL: `https://vpic.nhtsa.dot.gov/api/vehicles/`. The docs show relative paths such as `/vehicles/DecodeVin/...` under `/api/` ([API home](https://vpic.nhtsa.dot.gov/api/)).
- `format` can be `xml` (the default), `csv`, or `json` ([API home](https://vpic.nhtsa.dot.gov/api/)). **[verified]** Without `format=json`, the response is XML (`<Response ...><Count>1</Count>...`). **GearLog must always send `format=json`.**
- `modelyear` is optional, but the docs say: "It is recommended to always send in the model year." Partial VINs with `*` wildcards are accepted ([API home](https://vpic.nhtsa.dot.gov/api/)).

### Example requests
```
GET https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/1HGCM82693A004176?format=json
GET https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVin/1HGCM82693A004176?format=json
GET https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/1HGCM82693A004176?format=json&modelyear=2003
```

### Response shape: `DecodeVinValues` (flat object), recommended **[verified]**
The top-level keys are `Count`, `Message`, `SearchCriteria`, and `Results`. `Results` is a list holding **one** flat object, which had 154 keys in the live response. All values are **strings**, and an empty string means there is no data.

| Need | JSON path | Observed value (VIN `1HGCM82633A004176`) |
|---|---|---|
| Model year | `Results[0].ModelYear` | `"2003"` |
| Make | `Results[0].Make` (and `MakeID`) | `"HONDA"` (`"474"`) |
| Model | `Results[0].Model` (and `ModelID`) | `"Accord"` (`"1861"`) |
| Displacement | `Results[0].DisplacementL` / `DisplacementCC` / `DisplacementCI` | `"2.998832712"` / `"2998.832712"` / `"183"` |
| Cylinders | `Results[0].EngineCylinders` | `"6"` |
| Engine model | `Results[0].EngineModel` | `"J30A4"` |
| Other engine fields | `EngineConfiguration`, `EngineHP`, `FuelTypePrimary` | `"V-Shaped"`, `"240"`, `"Gasoline"` |
| Errors | `Results[0].ErrorCode`, `Results[0].ErrorText` | see the caveat below |

### Response shape: `DecodeVin` (Variable/Value list) **[verified]**
`Results` is a list of about 141 objects, each with the keys `Value`, `ValueId`, `Variable`, and `VariableId`. To use it, GearLog would search the list by `Variable` name, or more reliably by `VariableId`.

| Need | `Variable` | `VariableId` | Observed `Value` |
|---|---|---|---|
| Model year | `"Model Year"` | 29 | `"2003"` |
| Make | `"Make"` | 26 | `"HONDA"` (`ValueId` `"474"`) |
| Model | `"Model"` | 28 | `"Accord"` (`ValueId` `"1861"`) |
| Displacement | `"Displacement (L)"` | 13 | `"2.998832712"` |
| Cylinders | `"Engine Number of Cylinders"` | 9 | `"6"` |
| Engine model | `"Engine Model"` | 18 | `"J30A4"` |
| Errors | `"Error Code"` / `"Error Text"` | 143 / 191 | `"1"` / `"1 - Check Digit ..."` |

### Error behavior and caveats **[verified]**
- **vPIC returns HTTP 200 even for bad VINs.** Success has to be read from `ErrorCode`:
  - The widely copied sample VIN `1HGCM82633A004176` decodes fully, but with `ErrorCode` `"1"` and `"1 - Check Digit (9th position) does not calculate properly"`.
  - The same VIN with a correct check digit, `1HGCM82693A004176`, returned `ErrorCode` `"0"` and `"0 - VIN decoded clean. Check Digit (9th position) is correct"`.
  - A junk VIN (`ABC`) returned `ErrorCode` `"6,7,11"`, an empty `Make`, and an empty `ModelYear`.
  - GearLog should therefore treat `ErrorCode` as a comma-separated list, accept `"0"`, and fall back to manual entry when `Make`, `Model`, or `ModelYear` is empty.
- The `Message` field itself warns: "Any missing decoded values should be interpreted as NHTSA does not have data on the specific variable."
- Coverage is U.S.-market vehicles. Error 7 in the junk-VIN test said the "Manufacturer is not registered with NHTSA for sale or importation in the U.S."

---

## 2. Auto.dev

### Documentation
- Docs: <https://docs.auto.dev/v2>
- VIN Decode: <https://docs.auto.dev/v2/products/vin-decode>
- Getting started and authentication: <https://docs.auto.dev/v2/getting-started>
- Pricing: <https://auto.dev/pricing>
- Terms: <https://auto.dev/terms>

### Pricing and terms
From the [pricing page](https://auto.dev/pricing):
- **Free:** $0 for up to 1,000 API calls a month, with no card required. The cap is shared across Global VIN Decode, Vehicle Listings, and Vehicle Photos. Requests stop at the cap until the monthly reset, with no overage charge.
- **Growth:** $299 a month ($2,988 a year), plus $0.0025 per VIN decode.
- **Scale:** $599 a month ($5,988 a year), plus $0.0015 per VIN decode. Bulk decode is Scale-only.
- **Enterprise:** custom pricing.
- A Growth or Scale trial needs a payment method and charges $1.

From the [terms](https://auto.dev/terms) (Effective January 2026, Last Updated September 16, 2026):
- Free use is "limited to 1,000 API calls per month" and intended "for evaluation, development, and small-scale applications" (§2.1, §4.4).
- Data is licensed "solely for your internal business purposes" (§4.3).
- You may not "Resell, redistribute, or sublicense our Automotive Data" (§4.2), and you may not "create derivative databases or competing data products" (§4.3).
- **No attribution requirement** was found.

### Rate limits
- Free: 5 requests per second. Growth: 10 per second. Scale: 50 per second. Enterprise: custom.
- Going over the limit returns HTTP 429. Calling an API your plan does not include returns HTTP 402 ([pricing](https://auto.dev/pricing)).

### Authentication
- Signup is required. On the Free plan you verify an email address, then create a key in the dashboard ([getting started](https://docs.auto.dev/v2/getting-started)).
- The docs list three methods:
  - `Authorization: Bearer YOUR_API_KEY` header (recommended).
  - `?apiKey=YOUR_API_KEY` query parameter (described as "only for testing").
  - "View in Browser" using a logged-in session.
- **[verified]** An unauthenticated `curl https://api.auto.dev/vin/3GCUDHEL3NG668790` returned HTTP 401 with `{"status":401,"error":{"code":"API_KEY_REQUIRED",...}}`. "View in Browser" therefore depends on a logged-in browser session, not on the URL alone.

### Base URL and example request
```
curl "https://api.auto.dev/vin/3GCUDHEL3NG668790" -H "Authorization: Bearer YOUR_API_KEY"
```
The base URL is `https://api.auto.dev` and the endpoint is `GET /vin/{vin}` ([VIN Decode docs](https://docs.auto.dev/v2/products/vin-decode)).

### Response fields **[doc]**, not verified (no key)
From the example response in the [VIN Decode docs](https://docs.auto.dev/v2/products/vin-decode):

| Need | JSON path | Doc example |
|---|---|---|
| Model year | `vehicle.year` (a **number**; there is no top-level `year`) | `2022` |
| Make | `make` or `vehicle.make` | `"Chevrolet"` |
| Model | `model` or `vehicle.model` | `"Silverado 1500"` |
| Engine | `engine` (one **string**) | `"5.3L V8 OHV 16V FFV"` |
| Validity | `vinValid`, `checksum`, `ambiguous`, `yearAmbiguous` | `true`, `true`, `false`, `false` |

There are **no separate displacement or cylinder fields** in the VIN decode response. GearLog would have to parse them out of the `engine` string. Unverified: Auto.dev's separate [Specifications product](https://docs.auto.dev/v2/products/specifications) may have structured engine data, but I did not check its fields or which plan includes it.

---

## 3. CarMD (now CarScan API)

**Status: could not be verified live.** On 2026-12-08:
- `https://api.carmd.com` (including `/member/docs` and `/v3.0/decode`) refused connections or timed out.
- `https://www.carmd.com/api` returned 404.
- `api.carscan.com` and `www.carscan.com` timed out.
- The live carmd.com homepage no longer mentions an API.

Everything below comes from **[archived]** snapshots of CarMD's own pages and may be out of date.

### Documentation
- **[archived]** <https://api.carmd.com/member/docs>, snapshot of 2025-12-10: <http://web.archive.org/web/20251210043702/https://api.carmd.com/member/docs>. The page is titled "CarScan API V3 developer documentation".
- **[archived]** CarMD API landing page, snapshot of 2023-04-26: <http://web.archive.org/web/20230426232654/http://www.carmd.com/api/>.

### Pricing and terms
- **[archived]** The 2025 docs describe a prepaid **credit model** that "charges per request". Each endpoint costs a different number of credits, and you "may purchase as many or as few credits as they wish". No per-credit prices were shown.
- **[archived]** The 2023 landing page said "Create free account" and "Start testing our APIs for free", with no numbers.
- **Not confirmed:**
  - Free-tier size. Secondary sources conflict: a CarMD-hosted staging page in search results said "free up to 25 uses per month", while the third-party `python-carmd` README (PyPI, secondary) says "10 requests per day". Neither could be opened or checked against a primary page.
  - Commercial-use or attribution terms. None were found.

### Rate limits
- **Not published.** **[archived]** The docs list HTTP `429 Too Many Requests` as a status code but give no numbers.

### Authentication **[archived]**
- Registration is required. Every call needs two headers: `authorization` (auth key) and `partner-token`. The docs add: "It will not work if submitted as parameters."
- Unverified: secondary sources (a PyPI wrapper and search snippets) show the `authorization` value sent as `Basic <key>`. The archived docs only show `"authorization":"your_auth_key_here"`.

### Base URL and example request **[archived]**
```
GET https://api.carscan.com/v3.0/decode?vin=1GNALDEK9FZ108495
authorization: <auth key>
partner-token: <partner token>
```
Older material, including a 2015-era CarMD page in search results, uses `http://api.carmd.com/v3.0/decode?vin=...`. The archived 2025 docs use the `api.carscan.com` host.

### Response fields **[archived]**, not verified
Every response is wrapped as `{"message": {...}, "data": {...}}`.

| Need | `/decode` path | `/decode_more` path |
|---|---|---|
| Model year | `data.year` (number `2015` in the 2025 docs; string `"2011"` on the 2023 landing page) | n/a |
| Make | `data.make` | n/a |
| Model | `data.model` | n/a |
| Engine | `data.engine`, one string such as `" L4, 2.4L; DOHC; 16V; DI; FFV"` (2025 docs). The 2023 page instead shows `engine: "U"` plus `engineType: "V6, 4.0L; DOHC; 24V; EFI"`, which conflicts with the 2025 docs. | `engine_displacement_cubic_liters`, `engine_displacement_cubic_cm`, `engine_displacement_cubic_inches`, `engine_cylinder_cnt`, `engine_model`, `engine_manufacturer` |

---

## 4. Comparison table

| | **NHTSA vPIC** | **Auto.dev** | **CarMD / CarScan** |
|---|---|---|---|
| Docs | [vpic.nhtsa.dot.gov/api](https://vpic.nhtsa.dot.gov/api/) | [docs.auto.dev/v2](https://docs.auto.dev/v2/products/vin-decode) | Live docs unreachable; [archived](http://web.archive.org/web/20251210043702/https://api.carmd.com/member/docs) |
| Cost | Free; no paid tiers | Free 1,000 calls a month; $299 or $599 a month plus per-call fees | Prepaid credits; free allowance unconfirmed |
| Commercial use / attribution | Not addressed | Internal business use only; no redistribution; no attribution clause | Not found |
| Rate limit | Not published (automated throttling; FAQ says no daily limit); batch max 50 | 5 per second (Free) / 10 / 50; HTTP 429 | Not published; 429 documented |
| Auth | None; no signup | Signup; `Authorization: Bearer <key>` or `?apiKey=` | Signup; `authorization` + `partner-token` headers |
| Base URL | `https://vpic.nhtsa.dot.gov/api/vehicles/` | `https://api.auto.dev` | `https://api.carscan.com/v3.0` (archived) |
| Year | `Results[0].ModelYear` (string) | `vehicle.year` (number) | `data.year` |
| Make / Model | `Results[0].Make` / `Results[0].Model` | `make` / `model` | `data.make` / `data.model` |
| Engine | `DisplacementL`, `EngineCylinders`, `EngineModel` (structured) | `engine` (one string) | `data.engine` (string); structured fields only in `/decode_more` |
| Error signal | HTTP 200 + `ErrorCode` (`"0"` = clean) | `vinValid`, `checksum`; HTTP 401, 402, 429 | `message.code` (0 = ok); HTTP status codes |
| Verified live? | **Yes** | Auth error only; fields doc-sourced | **No** (service unreachable) |

---

## 5. Recommendation for GearLog

**Use NHTSA vPIC `DecodeVinValues` as the only VIN provider.**

Why:
- It is free and needs no key or signup, so there is no secret to manage in settings or CI.
- It returns every field GearLog needs (`ModelYear`, `Make`, `Model`) plus structured engine data (`DisplacementL`, `EngineCylinders`, `EngineModel`).
- All of this was verified live.

How to call it:
- Always pass `format=json`.
- Set a short request timeout, for example 5 seconds.
- Treat a lookup as successful only when `ErrorCode` contains `0` (or at least when `Make`, `Model`, and `ModelYear` are all non-empty).
- Otherwise, and on any network error, timeout, or non-200 response, fall back to the manual year/make/model form, as the requirements already call for.
- In tests, mock the HTTP call. Use a VIN with a valid check digit, such as `1HGCM82693A004176`, as the happy-path fixture.

Caveats:
- vPIC has unpublished throttling.
- Its data covers U.S.-market vehicles only.
- Commercial-use terms are not addressed. That is fine for a student project, but say so if GearLog ever ships.

Alternatives:
- **Auto.dev** is the only realistic alternative. It requires signup and a key, and its Free tier of 1,000 calls a month is restricted to internal-business use. It adds no benefit for year/make/model, and its engine data is a single string.
- **CarMD/CarScan** should not be used. Its API endpoints were unreachable on 2026-12-08, and its current pricing could not be confirmed.
