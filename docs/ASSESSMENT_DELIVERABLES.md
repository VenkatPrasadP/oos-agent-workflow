# Assessment Deliverables

## Dataset Understanding

Source file: `data/OUT_OF_SERVICE_ORDERS_20260707.csv`

Observed schema:

- `DOT_NUMBER`
- `LEGAL_NAME`
- `DBA_NAME`
- `OOS_DATE`
- `OOS_REASON`
- `STATUS`
- `RESCIND_DATE`

Initial profile:

- Rows: 392,998
- Active orders: 91,578
- Inactive orders: 301,420

## Implemented Deliverables

| Requirement area | Implementation |
| --- | --- |
| Python 3.12 | `pyproject.toml` requires `>=3.12` |
| FastAPI | `src/oos_agents/api.py` |
| Source REST API | `SocrataOOSClient` calls DOT SODA3 endpoint |
| Multi-agent orchestration | `SupervisorAgent` coordinates retrieval, risk, and RAG agents |
| RAG | `RAGAgent` answers from retrieved OOS records with citations |
| Azure OpenAI | `maf/agents.py` uses MAF `OpenAIChatClient` with Azure OpenAI settings |
| Azure AI Search | `AzureSearchOrderRetriever`, `AzureSearchIndexer`, and `infra/azure_search_index.json` |
| Azure AI Foundry alignment | `.env.example` models Foundry-managed Azure OpenAI deployments |
| Microsoft Agent Framework | `maf/workflow.py`, `maf/executors.py`, and `maf/agents.py` use the real `agent-framework` SDK |
| Responsible AI | `governance/guardrails.py`, `governance/audit.py`, governance API |
| Evaluation | `evaluation/evaluator.py`, `/evaluation/criteria`, response scorecards |
| Observability | OpenTelemetry spans plus structured logs in `observability/logging.py` |
| MCP | `/mcp/tools` and `/mcp/tools/call` execute lookup/search/risk tools through configured retriever |
| Azure App Service | `Dockerfile` and `infra/appservice/main.bicep` |
| Tests | `tests/test_workflow.py` covers dataset load, risk scoring, orchestration, and guardrails |

## Agent Workflow

1. Client submits a question to `/query`.
2. `supervisor_agent` receives the task.
3. `retrieval_agent` searches matching OOS orders.
4. `risk_agent` computes auditable compliance risk.
5. `rag_agent` generates a grounded answer from retrieved rows.
6. API returns answer, citations, risk summary, and an agent trace.

## Production Hardening Backlog

- Add Azure AI Search vector fields once the embedding deployment is finalized.
- Add managed identity support for Azure resources.
- Move ingestion to an async job with idempotent batch uploads.
- Add evaluation datasets for answer faithfulness and retrieval quality.
- Add Application Insights tracing for each agent step.
