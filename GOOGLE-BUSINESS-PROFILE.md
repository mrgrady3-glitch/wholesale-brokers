# Google Business Profile — step by step

For a Fort Pierce used car lot this matters more than the website. When someone
searches "used cars Fort Pierce", the map results sit ABOVE the paid ads.

## What already exists (found Dec 2026)

| Listing | State | Detail |
|---|---|---|
| **WHOLESALE BROKERS** | unclaimed | 4.4 stars, 7 reviews, category "Car broker" |
| **Fort Pierce Motors** | unknown | same address, same phone — the previous business name |
| Yelp / Yahoo / MapQuest / Birdeye | unclaimed | "Wholesale Brokers Group", inconsistent hours |

Two Google listings at one address splits your reviews and confuses ranking.
Google's policy is one listing per location, so these need merging — not a third
new listing.

## The order matters

### 1. Claim, don't create

Go to **business.google.com** → search `Wholesale Brokers Fort Pierce`.
It will find the existing listing. Choose **Claim this business**.

Do NOT click "Add your business" — that creates a duplicate and abandons the
4.4-star rating and 7 reviews you already have.

### 2. Verify ownership

Google picks the method; you cannot choose:
- **Postcard** to 3953 S US Hwy 1 — 5-14 days, a 5-digit code arrives in the mail
- **Phone/text** to 772-460-9150 — instant, offered to some listings
- **Video** — a continuous walkthrough showing the signage, the lot, and proof
  you run it (keys, paperwork, dealer licence)

Keep the dealer licence handy. If video is required, film signage → the lot →
inside the office → something showing your name, all in ONE take without
stopping.

### 3. Claim Fort Pierce Motors too, then merge

Same process for the old name. Once both are yours:
- Google Business Profile → the old listing → **Close or remove** → *"This is a
  duplicate"*, pointing at the Wholesale Brokers listing
- If the interface refuses, use Business Profile **Support → Contact us** and ask
  them to merge the duplicate. Say explicitly: *"Same physical location, business
  renamed from Fort Pierce Motors to Wholesale Brokers Group. Please merge and
  preserve reviews."* Support can merge when the UI cannot.

Merging keeps the reviews and the listing age. Deleting throws both away.

### 4. Fix the details (this is where the ranking comes from)

| Field | Set it to |
|---|---|
| Name | `Wholesale Brokers Group` (match the sign and the licence, no keyword stuffing) |
| **Category (primary)** | **Used car dealer** — currently "Car broker", a different search bucket |
| Secondary categories | Car dealer, Used truck dealer |
| Address | 3953 S US Highway 1, **Ste D**, Fort Pierce, FL 34982 — the suite is on your own site but missing from the listings |
| Phone | 772-460-9150 |
| Hours | Mon–Fri 9am–6pm, Sat 9am–4pm, Sun closed — **make these identical everywhere**; Yahoo currently shows different Saturday and Sunday hours |
| Website | the live site (see below) |
| Attributes | "Financing available", wheelchair accessible if true |
| Opening date | the year Fort Pierce Motors started — this is what supports the 25-year claim |

### 5. Photos — the part most dealers skip

Listings with 10+ photos get materially more calls and direction requests.
Upload: the signage from the road, the lot, the office interior, and each
vehicle. Reuse the optimised copies already on disk:

```
/home/john/wholesale-brokers/docs/photos/<vehicle>/
```

They are 1600px, web-sized, and already the ones on the website.

### 6. Reviews

You have 7 at 4.4. Reply to every one, including the negative ones — publicly and
briefly. Then ask recent buyers directly; Google gives you a short review link
under **Ask for reviews**. Never pay for reviews or offer anything in exchange:
that is grounds for suspension.

## Website to use

Until the domain is registered:
`https://mrgrady3-glitch.github.io/wholesale-brokers/`

After registering (see DOMAIN-SETUP.md):
`https://wholesalebrokersgroup.com`

Note you also already own **wholesale-brokers.com**, which is live. Pick ONE as
the canonical site and point the listing at it — two competing sites for one
business splits your search authority the same way duplicate listings do.

## Why this cannot be automated

Verification deliberately requires physical control of the address or phone.
There is no API for claiming a listing, and acting as the owner through an
automated flow violates Google's terms and risks suspension of the listing you
are trying to protect.
