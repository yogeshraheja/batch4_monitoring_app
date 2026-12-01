# HTTP API (session required)

All `/api/*` routes require an authenticated session cookie (same as HTML pages). Unsigned requests receive `401` with `{"error": "unauthorized"}`.

## Metrics

`GET /api/servers/<server_id>/metrics`

- `server_id` — `local` for this machine, or a UUID for a remote host.
- Response fields: `reachable`, `error`, `cpu_percent`, `memory_percent`, `memory_used_bytes`, `memory_total_bytes`, `network_in_bytes_per_sec`, `network_out_bytes_per_sec`.
- CPU and network rates may be `null` on the first poll until a second sample (~5s later) is available.

## Listening ports

`GET /api/servers/<server_id>/ports`

- Response: `{"ports": [{"port", "protocol", "bind_address", "process"}], "error": null}` or an error string when SSH fails.