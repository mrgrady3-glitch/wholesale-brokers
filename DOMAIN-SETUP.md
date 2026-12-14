# Pointing wholesalebrokersgroup.com at the site

The site is already built for this domain — `docs/CNAME`, canonical URLs and the
sitemap all say `wholesalebrokersgroup.com`. Only DNS is missing.

## 1. Register it

**Cloudflare** (dash.cloudflare.com → Domain Registration) is the cheapest honest
option: about $10.44/yr at cost, free WHOIS privacy, no renewal markup.
Namecheap is fine too. Avoid GoDaddy — the renewal price is roughly double.

## 2. Add these DNS records

If the domain is registered **at Cloudflare**, DNS is already there. Open the
domain → **DNS** → add:

| Type  | Name  | Content                      | Proxy |
|-------|-------|------------------------------|-------|
| A     | @     | 185.199.108.153              | OFF (grey cloud) |
| A     | @     | 185.199.109.153              | OFF |
| A     | @     | 185.199.110.153              | OFF |
| A     | @     | 185.199.111.153              | OFF |
| CNAME | www   | mrgrady3-glitch.github.io    | OFF |

**Turn the orange proxy cloud OFF** on all five. With it on, GitHub cannot issue
the HTTPS certificate and the site shows a privacy warning.

At another registrar the fields are the same; look for "DNS" or "Manage DNS".

## 3. Tell GitHub about the domain

Repo → **Settings** → **Pages** → Custom domain → `wholesalebrokersgroup.com` →
Save. Tick **Enforce HTTPS** once it becomes available (it is greyed out until
the certificate is issued, usually 10-30 minutes).

Or from the terminal:

```bash
gh api -X PUT repos/mrgrady3-glitch/wholesale-brokers/pages \
  -f cname=wholesalebrokersgroup.com -F https_enforced=true
```

## 4. Check it

DNS takes 5 minutes to a few hours to propagate.

```bash
dig +short wholesalebrokersgroup.com            # expect the four 185.199.x addresses
curl -sI https://wholesalebrokersgroup.com      # expect HTTP/2 200
```

## After it works

- Submit `https://wholesalebrokersgroup.com/sitemap.xml` to Google Search
  Console so the vehicle pages get indexed.
- The old `mrgrady3-glitch.github.io/wholesale-brokers` address keeps working and
  redirects, so nothing breaks.
- Changing domain later: edit `data/site_url.txt`, rebuild, push. The CNAME file
  and every canonical URL regenerate from it.
