# Langfuse operations guide

The application uses the Langfuse v3 SDK and the LangChain callback. Set the project’s regional base URL and credentials privately using the [setup instructions](setup.md). Restart Streamlit after changing the environment.

A trace begins at the query boundary, includes retrieval and generation stages, and closes before the final SDK flush. The online model invocation adds prompt, model and JSON parsing observations. An early rejection can finish without a model call.

| Signal | Review action |
| --- | --- |
| Empty results or frequent fallback | Compare the requested field with retrieved qualified IDs, table context and the active namespace. |
| High latency | Compare retrieval and generation durations. Separate first-use model download from warm requests. |
| Model usage | Count only reported input and output tokens. Review coverage before reporting a total. |
| Delivery | Check recording, export HTTP status and server-side observations independently. |
| Cost | The user-provided hosted run showed individual costs but aggregate lookup returned HTTP 410. Report N/A at 0/17 coverage. Repeating the same read cannot guarantee recovery. |

## Diagnose a missing trace safely

Run `python smoke_trace.py` to isolate Langfuse from Pinecone and OpenRouter. Use `python smoke_trace.py --online` to include all providers. To check an earlier online trace without generating another one, run the following in PowerShell.

```powershell
$traceId = Read-Host "Existing 32-character trace ID"
.\.venv\Scripts\python.exe smoke_trace.py --online --trace-id $traceId
```

The smoke command prints setting sources, recognized region, SDK versions, recording state, OTLP status and separate read-back statuses. It omits credentials, headers, response bodies and custom URLs. Keep raw SDK debug logs and your .env private.

- **Settings** · The repository .env accepts UTF-8 with or without BOM and BOM-marked UTF-16. Process variables take precedence, including empty ones. LANGFUSE_BASE_URL takes priority over LANGFUSE_HOST. Use the project region origin, such as https://cloud.langfuse.com for EU or https://us.cloud.langfuse.com for US. The SDK appends the REST and OTLP paths. Custom OTLP export paths must be relative.
- **Authentication** · The SDK checks the projects endpoint. The ingestion and trace read endpoints can return different statuses.
- **Recording** · A trace ID can exist for an unsampled span. Check the recorded flag, SDK tracing switch, sample rate and OpenTelemetry sampler.
- **Export** · The smoke process observes the SDK's HTTP POST during the query and flush. A 2xx indicates HTTP acceptance. A returned flush alone cannot prove receipt. No observed POST warrants checking the recording flag, exporter transport and endpoint.
- **Read-back** · The check allows time for indexing and tries the v2 observations endpoint when necessary. A 404 may be transient. For 401 or 403 verify project access, region and gateway policy. For 429 wait for quota to recover and use the existing ID. Authentication, permission and rate-limit failures stop polling. The v2 check requires matching trace IDs and the expected observations.

## Hosted trace evidence

[See the sanitized smoke trace and verification commands](setup.md#langfuse-observability).
