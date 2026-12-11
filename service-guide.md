# M3 local service and agent runbook

This is a synthetic planning demo, not a production service. HTTP and MCP use the same request validation, model cache, fallback policy, and staffing/RevOps logic. They can run independently. Neither writes shifts, sends alerts, or calls a CRM.

## Run the HTTP service

```sh
uv sync --locked
uv run --locked uvicorn service.api:app --host 127.0.0.1 --port 8000
```

Open [interactive API docs](http://127.0.0.1:8000/docs), or from another terminal:

```sh
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/model-info
curl -s 'http://127.0.0.1:8000/demo/support?horizon=7' | jq .staffing_plan.summary
curl -s 'http://127.0.0.1:8000/demo/revops?horizon=14' | jq .brief.summary
```

The starting checkpoint is 28M on CPU. Set `TIMESTRAL_MODEL=5M` for a faster Support trial or select `123M`/`209M` to compare; set `TIMESTRAL_DEVICE=cuda` only with a CUDA-enabled PyTorch installation (the locked Linux container is CPU-only). Weights download to the Hugging Face cache on first model use and are not included. After download, set `HF_HUB_OFFLINE=1` for a cache-only run. `/health` reports `cold`, `ready`, or `unavailable` without forcing a download. `/model-info` includes the pin, device, and limits. Health is service liveness, not a guarantee that an individual forecast is usable.

## Configure a local MCP client

Add a stdio server; replace the worktree path and use an absolute `uv` path if the client does not inherit it:

```json
{
  "mcpServers": {
    "timestral-forecast": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/timestral-ops-forecast-kit", "run", "--locked", "python", "-m", "integrations.mcp_server"]
    }
  }
}
```

- Call `forecast_support_volume` with `{"horizon":7}` for the Tuesday release and staffing plan. Ask for the p80 recommendation and p90 risk separately.
- Call `forecast_revops` with `{"horizon":14}` to compare shipping with delaying a week. The brief reports separate usage, MRR proxy, and ticket bands. The ticket capacity comparison is neither a conditional estimate nor causal.
- Call `forecast` with `{"payload":{...}}` for the same body as `POST /forecast`. Pass a prior returned object as `{"result":{...}}` to `explain_forecast`. Forecast errors have the same `error.code`, `message`, and `action`; MCP sets `isError`, and HTTP returns a non-2xx status.

## Custom requests and review rules

Use one UTC date per time step, contiguous and ending on `as_of`. Context accepts `T`, `B × T` (one target per batch), or `B × V × T`. Use JSON `null` for missing observations. Past covariates align to the context; known covariates include both the context and all forecast days. Only pass plans published by the origin. Zero means a known zero, not “missing.” Horizon is 1–2,048 days; the newest 32,768 context steps are kept, and Timestral decodes beyond 1,024 steps in blocks. The public staffing examples use 7 and 14 days, not multi-year planning.

Use the closing daily snapshot by default. For an earlier snapshot on the same UTC day, provide `issued_at`; use null for that day's daily outcomes and past-only covariates. Telemetry must have been observed that day and published by `issued_at`, while the final closed-day volume rule runs only at close. The request's `signals.major_rollout_dates` must include only announced events visible at issuance. Major rollouts require review on the flagged forecast dates; unusual observed volume or fresh abnormal telemetry requires review of the whole plan. Review never automatically adds shifts, and routine staffing uses raw model quantiles, not the experimental recalibration.

| Case | Behavior |
|---|---|
| Invalid shape, gap in dates, or field error | `invalid_request`; fix the input. No prediction returned. |
| Origin row absent, or any target's last observation more than 2 days old | `stale_data`; refresh the affected queue/series. No staffing plan. |
| Fewer than 32 observed days per target, absent/incomplete covariates, or model failure | `seasonal_naive` if every target has a same-weekday reference. Labeled history-only; it cannot answer the scenario or recommend shift changes. |
| Same-weekday reference unavailable | `no_usable_forecast`; no prediction. |
| Fewer than 30 resolved errors at any target/lead for fallback bands | Return p50 only and `intervals_unavailable`. Do not infer a higher staffing percentile. |
| High-risk rollout or observed anomaly | Review warning, flags, and modeled demand retained; actionable shift counts suppressed on affected days. |

Reproduce the captured fallback and stale cases from the repo root while the local API is running (`jq` required):

```sh
jq '.mcp.history_only_tool.arguments.payload' reports/m4-workflow-demo.json |
  curl -sS -H 'Content-Type: application/json' --data-binary @- http://127.0.0.1:8000/forecast |
  jq '{method, quantile_levels, scenario_supported}'
jq '.mcp.stale_tool.arguments.payload' reports/m4-workflow-demo.json |
  curl -sS -H 'Content-Type: application/json' --data-binary @- http://127.0.0.1:8000/forecast |
  jq '.error'
```

Expect `seasonal_naive` with `[0.5]` and `scenario_supported: false` for the first, and `stale_data` with no forecast for the second. For stdio, pass the `arguments` object under the corresponding key in the [capture](reports/m4-workflow-demo.json) to the named tool.

## Container (Linux x86-64 CPU)

```sh
docker build --platform linux/amd64 -t timestral-ops .
docker run --rm --platform linux/amd64 -p 127.0.0.1:8000:8000 \
  -v timestral-cache:/models timestral-ops
```

Bind only to localhost; there is no authentication, tenant separation, or SLA. An operator owns the review: check data freshness and incident status, compare demand with scheduled capacity, and use the existing staffing plan until there is a forecast worth acting on. Never use the synthetic p80 or 90% coverage scores as evidence that the service can replace a real staffing review.
