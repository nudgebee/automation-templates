# Uptime Monitor

Monitors configured HTTP and HTTPS URLs every 5 minutes — like UptimeRobot or Uptime Kuma — and keeps a live uptime and response-time dashboard, sends state-change alerts when endpoints fail or recover, and optionally triggers Nudgebee AI investigation on outages.

## What it checks

1. **HTTP/HTTPS availability (`network.http_check`)**: GET probe with configurable timeout, expected status codes/ranges (default `200-299`), and optional response-body keyword matching.
2. **Confirmation retry**: Supports 1 to 3 configurable probe attempts per sweep (`retries`, default `2`), waiting 3 seconds between retries before declaring `DOWN` to avoid transient network blips.
3. **Failure layer diagnostics (`network.dns`, `network.tcp`)**: On confirmed failures, checks DNS resolution and TCP port connectivity so findings tell you whether DNS, TCP, TLS, HTTP status, or keyword matching failed.
4. **TLS/SSL expiry (`network.ssl`)**: Checks certificate validity and days remaining for every `https://` endpoint (warning at `ssl_expiry_warning_days`, critical at `<= 3` days or expired).
5. **Latency threshold**: Flags reachable endpoints exceeding `latency_warning_ms` as `degraded`.

## URL configuration format

Comma-separated list in the `urls` setting:
- Plain URL: `https://acme.com`
- Named URL with custom expected status and/or keyword: `name=url|expected_status|keyword`
  - Example: `api=https://api.acme.com/health|200|ok,auth=https://auth.acme.com/ready|200-204,web=https://acme.com`

## Notifications & Investigation

- **Notifications (`report_channel`)**: Uses Nudgebee's built-in change digest so alerts are sent automatically whenever an outage/degradation opens (`NEW`), escalates (`WORSE`), or recovers (`CLEARED`) — without spamming on repeated checks.
- **AI Investigation (`trigger_investigation`)**: When `true`, opens a `FIRING` Nudgebee Event (`trigger_ai_analysis: true`) on `UP -> DOWN` transitions with full diagnostic evidence and automatically sends `RESOLVED` on `DOWN -> UP`.

## Dashboard

Installs the **Uptime monitor** dashboard showing:
- Overall 30-day uptime %, endpoints currently down, average response time (ms), and outage count
- Daily **Endpoint status** snapshots (status, HTTP code, latency, today/7d/30d uptime %, SSL days remaining, and `/investigate?id=<event_id>` link)
- **Active outages and alerts** table
- Daily uptime %, response time (ms), failed checks/day, outages/day, and SSL certificate days remaining charts

## Limits

- Checks run on a 5-minute schedule (`*/5 * * * *`), up to 20 URLs per install.
- Outbound HTTP/TCP/SSL probes obey `runbook-server`'s SSRF policy (`safehttp`): private/loopback IPs are blocked unless explicitly permitted via `runbook_server_task_allowed_cidrs`.
