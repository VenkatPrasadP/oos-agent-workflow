# OOS Agent Workflow

Production-oriented AI agentic workflow for analyzing FMCSA out-of-service orders.

## Stack

- Python 3.12
- FastAPI
- Azure OpenAI for grounded RAG responses
- Socrata SODA3 REST API for source-of-record DOT data
- Azure AI Search for production retrieval
- Microsoft Agent Framework (`agent-framework`) workflow orchestration
- MCP-style tools
- Responsible AI guardrails
- Evaluation scorecards
- OpenTelemetry spans and structured JSON logs
- Azure App Service container deployment

## Microsoft Agent Framework Implementation

The application uses the standalone `agent-framework` package directly:

- `WorkflowBuilder` builds the multi-agent workflow.
- Typed async `Executor` classes implement guardrail, retrieval, risk, RAG, evaluation, and final response steps.
- The RAG step uses an actual MAF `Agent`.
- Azure OpenAI is wired through MAF's `OpenAIChatClient` when credentials are configured.
- FastAPI invokes `OOSAgentFrameworkWorkflow`; it does not contain orchestration logic.

Main implementation:

`src/oos_agents/maf/workflow.py`
`src/oos_agents/maf/executors.py`
`src/oos_agents/maf/agents.py`

## Local Run

```powershell
cd C:\Users\venka\Documents\Codex\2026-07-07\new-chat\outputs\oos-agent-workflow
uv run --python 3.12 --with-editable . --extra dev pytest -q
uv run --python 3.12 --with-editable . uvicorn oos_agents.api:app --reload
```

Local mode can run without Azure credentials. Production mode should set:

```text
DATA_SOURCE=socrata
SOCRATA_APP_TOKEN=<token from Socrata profile>
SOCRATA_REQUIRE_APP_TOKEN=true
USE_AZURE_OPENAI=true
REQUIRE_AZURE_OPENAI=true
AZURE_OPENAI_ENDPOINT=https://<project>.services.ai.azure.com/api/projects/<project>/openai/v1
AZURE_OPENAI_API_KEY=<foundry-or-azure-openai-key>
AZURE_OPENAI_CHAT_DEPLOYMENT=<deployment-name>
USE_AZURE_SEARCH=true
AGENT_RUNTIME=microsoft_agent_framework
```

Keep secrets in `.env` or Azure App Service settings. Do not hard-code API keys in `config.py`.

## Key Endpoints

- `GET /health`
- `GET /agents`
- `GET /governance`
- `GET /evaluation/criteria`
- `POST /ingest`
- `GET /carriers/{dot_number}`
- `POST /query`
- `GET /mcp/tools`
- `POST /mcp/tools/call`

## Observability

Structured logs are written to console and `logs/app.log`. They include source file, line, function, agent, event, correlation ID, and redacted details. `/query` also emits a numbered runtime trace with `flow=oos_query`, `step_number`, `step_name`, and `phase` so engineers can follow the request from FastAPI through the Microsoft Agent Framework workflow.

For a single request, filter logs by `correlation_id`. The expected `/query` flow is:

1. `api_query_received`
2. `maf_workflow_started`
3. `workflow_step_started/completed` for input guardrail
4. `workflow_step_started/completed` for retrieval
5. `workflow_step_started/completed` for risk scoring
6. `workflow_step_started/completed` for RAG generation
7. `workflow_step_started/completed` for output guardrail
8. `workflow_step_started/completed` for evaluation
9. `workflow_step_started/completed` for final response
10. `maf_workflow_completed`
11. `api_query_completed`

OpenTelemetry spans are emitted around the main MAF workflow steps.

## Architecture

```mermaid
flowchart LR
  Client["Client"] --> API["FastAPI"]
  API --> Workflow["MAF WorkflowBuilder"]
  Workflow --> GuardIn["MAF Input Guardrail Executor"]
  GuardIn --> Retrieval["MAF Retrieval Executor"]
  Retrieval --> Risk["MAF Risk Executor"]
  Risk --> RAG["MAF RAG Executor + Agent"]
  Retrieval --> Search["Azure AI Search"]
  Retrieval --> Socrata["Socrata REST API"]
  Retrieval -. local fallback .-> CSV["CSV Store"]
  RAG --> AOAI["Azure OpenAI"]
  RAG --> GuardOut["MAF Output Guardrail Executor"]
  GuardOut --> Eval["Evaluation"]
  Eval --> Audit["Audit Log"]
```

## Production Docs

- [Production Architecture](docs/PRODUCTION_ARCHITECTURE.md)
- [Responsible AI And Governance](docs/RESPONSIBLE_AI_GOVERNANCE.md)
- [Assessment Deliverables](docs/ASSESSMENT_DELIVERABLES.md)
- [Azure App Service Docker Deployment](docs/AZURE_APP_SERVICE_DEPLOYMENT.md)

## Verified Local Behavior

The test suite validates dataset loading, deterministic risk scoring, orchestrated RAG response, and prompt-injection guardrail blocking.
