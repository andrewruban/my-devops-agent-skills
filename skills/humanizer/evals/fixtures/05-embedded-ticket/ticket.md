## Summary

Since 06:30 UTC, roughly 12% of EU checkout requests fail — a critical issue that underscores the fragility of our payment path. It's not just a timeout problem; it's a cascading failure that spans two services.

## Root Cause

The certificate of legacy-processor expired on 2026-03-10. When card-gateway times out after 30 s, payment-service falls back to legacy-processor, which now rejects every TLS handshake, highlighting the importance of robust certificate monitoring.

## Details

- card-gateway timeouts started at 06:30 UTC and affect about 12% of EU requests.
- The fallback has failed since 2026-03-10, so nobody noticed until the primary path slowed down.
- It is worth noting that retries make it worse: each failed request is tried three times.

```text
payment-service -> card-gateway (timeout 30 s) -> legacy-processor (TLS handshake failed)
```

## Recommended Solution

Renew the certificate of legacy-processor and add an expiry alert at 14 days. In addition, it would potentially be beneficial to consider lowering the gateway timeout from 30 s to 10 s in order to ensure a seamless and reliable experience.
