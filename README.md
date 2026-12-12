# RWA Agent Service — LangGraph + Azure AI Foundry + MCP

This is the orchestration layer for the six independent Java 17 / PostgreSQL services in
`rwa-postgres-microservices.zip`. It does **not** replace or merge those domain services.

## Runtime architecture

Dashboard -> FastAPI (`8090`) -> LangGraph agent -> Azure AI Foundry chat deployment
-> MCP client -> MCP server (`8091`) -> six Spring Boot REST APIs (`8081`-`8086`).

The MCP server exposes narrowly scoped tools. The LLM chooses tools based on the user's
question; LangGraph executes the tool calls, returns results to the model, and repeats
until the model produces a final answer. The agent does not connect to service databases.

## 1. Prerequisites

- Python 3.11+ or Docker Desktop
- The six Java services started and healthy on ports 8081-8086
- Azure AI Foundry model deployment with an OpenAI-compatible Azure endpoint, key,
  API version and deployment name

Start the six Java services in their existing project:
```bash
docker compose up -d
```
Check (examples):
```bash
curl http://localhost:8081/actuator/health
curl http://localhost:8083/actuator/health
curl http://localhost:8086/actuator/health
```

## 2. Configure Azure AI Foundry

Copy `.env.example` to `.env` and populate:
- `AZURE_OPENAI_ENDPOINT`: endpoint shown for your Azure AI Foundry model deployment
- `AZURE_OPENAI_API_KEY`: key for that resource
- `AZURE_OPENAI_API_VERSION`: API version supported by your endpoint
- `AZURE_OPENAI_DEPLOYMENT`: exact deployment name (not necessarily the model family name)

This implementation uses `AzureChatOpenAI` with a deployment name. If your Foundry project
provides a different OpenAI-compatible endpoint/authentication mode, adapt `app/graph.py`
to the endpoint type and use managed identity in Azure rather than a long-lived key.

## 3. Run locally (recommended first)

Terminal 1 — MCP façade:
```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Windows cmd.exe: .venv\Scripts\activate.bat
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.mcp_server:app --host 0.0.0.0 --port 8091
```

Terminal 2 — Agent API:
```bash
# activate the same venv; copy .env.example to .env and edit it
uvicorn app.main:app --host 0.0.0.0 --port 8090 --reload
```
For local execution set `MCP_SERVER_URL=http://localhost:8091/mcp`. Service defaults target
`localhost:8081` through `localhost:8086`.

Open:
- Agent health: http://localhost:8090/health
- Swagger: http://localhost:8090/docs
- MCP endpoint: http://localhost:8091/mcp (requires an MCP client; not a browser health page)

## 4. Run agent + MCP in Docker

Docker Desktop can route `host.docker.internal` to your host machine. Keep the six Java
services running on the host (or edit the service URLs to their Compose DNS names and put
all containers on a shared Docker network).

```bash
cp .env.example .env
# Edit .env and set MCP_SERVER_URL=http://mcp-server:8091/mcp
docker compose -f docker-compose.agent.yml up --build
```
If using Linux Docker Engine, `extra_hosts` maps host.docker.internal to host-gateway.
If your six services are in another Compose project, host ports must be published (as in
the supplied project). Do not expose these ports publicly.

## 5. Dashboard contract

The dashboard makes one request to the agent; it does not call six APIs itself.

```http
POST http://localhost:8090/api/v1/chat
Content-Type: application/json
```
```json
{
  "message": "Summarize RWA for portfolio CORP-001 and explain the main contributors.",
  "portfolio_id": "CORP-001"
}
```
Response:
```json
{
  "conversation_id": "generated-or-provided-id",
  "answer": "Business-language answer grounded in tool results...",
  "tools_available": ["..."],
  "status": "completed"
}
```
See `dashboard_example.py` for a minimal Streamlit client. A frontend can retain
`conversation_id` and send it on subsequent requests; add persisted chat history before
using that field as true multi-turn memory.

## 6. MCP tool catalogue and routing examples

| User intent | Tools the model should select |
|---|---|
| Portfolio RWA total / change | `get_portfolio_rwa_summary` |
| RWA drivers / position drilldown | `get_rwa_positions`, optionally `get_loans` |
| Borrower exposure | `get_loans_by_borrower`, `get_rwa_position` |
| Borrower collateral | `get_collateral_by_borrower` |
| Borrower risk | `get_credit_risk_profiles` or `get_credit_risk_profile` |
| Portfolio customer list | `get_customers_by_portfolio` |
| Capital policy question | `search_capital_policy` |

The model may call more than one tool when the question requires cross-domain analysis.
Tool descriptions and the system prompt constrain selection; they are not a substitute
for authorization. Add deterministic authorization checks before production use.

## 7. Test requests

```bash
curl http://localhost:8090/health
curl http://localhost:8090/tools
curl -X POST http://localhost:8090/api/v1/chat \\
  -H "Content-Type: application/json" \\
  -d '{"message":"What is the current RWA summary for portfolio CORP-001?","portfolio_id":"CORP-001"}'
```
Try:
- "Show the RWA summary for CORP-001."
- "Which borrowers have collateral records? Explain the collateral for B-004."
- "Find the capital policy guidance for collateral eligibility."
- "Compare the credit risk and RWA position for borrower B-001."

## 8. Important behavior / production controls

- API calls are read-only GETs. No transaction booking or write operations are exposed.
- Tool failures are returned to the agent as tool errors; the final answer must disclose missing data.
- Add OAuth2/JWT validation, portfolio entitlements, user identity propagation and audit logging.
- Restrict CORS to the dashboard origin; add rate limits, request correlation, timeouts,
  retries with backoff, circuit breakers, telemetry and redaction of sensitive data.
- Persist conversation state (e.g. Redis/PostgreSQL checkpointer) if continuity across HTTP
  requests is required. Current sample is stateless per request.
- Add API-level tests using mocks and contract tests against the actual service versions.
- All existing domain sample records are synthetic. The RWA endpoint's sample calculations
  are illustrative, not regulatory-grade. Capital Policy's current endpoint performs
  PostgreSQL keyword retrieval, not vector/embedding RAG. Do not represent this as a
  validated regulatory capital engine or policy RAG.
- `user_id` is accepted as request metadata only; it is not an authentication mechanism.

## Troubleshooting

- `503 Agent not ready`: inspect `/health`; check Azure environment values, MCP URL and
  whether the MCP server is reachable. The exact startup error is returned there.
- `No MCP tools discovered`: verify MCP server is listening on port 8091 and URL ends in `/mcp`.
- `502 Orchestration failed`: inspect agent/MCP logs and confirm selected service is healthy.
- Tool 404: verify the requested ID exists in the service's synthetic seed data.
- Model deployment error: use the exact deployment name and endpoint/API version for your
  Foundry deployment; endpoint variants may require a different model client configuration.
