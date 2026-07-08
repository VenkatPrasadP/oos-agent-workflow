# Production Architecture

## Target Stack

- Python 3.12
- FastAPI on Azure App Service
- Azure OpenAI for grounded answer generation
- Azure AI Search for retrieval over OOS order records
- Socrata SODA3 REST API as the public source-of-record data feed
- Microsoft Agent Framework (`agent-framework`) for workflow orchestration
- MCP-compatible HTTP tools for external agent/tool integration
- OpenTelemetry-ready spans
- Structured JSON application logs with file, line, function, agent, event, and correlation fields
- Responsible AI guardrails, audit logging, and evaluation scorecards

## Microsoft Agent Framework Layer

The PoC uses the actual standalone `agent-framework` Python package.

- `OOSAgentFrameworkWorkflow` builds the MAF workflow.
- `WorkflowBuilder` defines the orchestration graph.
- Each workflow step is a typed async MAF `Executor`.
- The RAG step uses a MAF `Agent`.
- Azure OpenAI is provided by `agent_framework_openai.OpenAIChatClient`.
- Local review mode uses a MAF `BaseChatClient` implementation to avoid requiring cloud credentials for tests.

## Request Flow

1. FastAPI receives `/query`.
2. Request context creates a correlation ID.
3. Input guardrail blocks prompt injection and redacts sensitive values.
4. FastAPI invokes `OOSAgentFrameworkWorkflow`.
5. MAF `WorkflowBuilder` executes the typed executor chain.
6. Retrieval executor queries exact DOT, Socrata REST, Azure AI Search, or local CSV.
7. Risk executor computes deterministic, auditable risk.
8. RAG executor invokes the MAF RAG `Agent`, backed by Azure OpenAI when configured.
9. Output guardrail redacts accidental sensitive data.
10. Evaluator scores groundedness, citation coverage, and answer relevance.
11. Final response executor returns the typed API response and writes the audit event.

## Observability

The app includes two observability layers:

- Tracing: `agent_span(...)` creates OpenTelemetry spans for retrieval, risk, and RAG workflow steps. Microsoft Agent Framework also emits workflow and agent telemetry hooks.
- Logging: `observability/logging.py` configures structured JSON logs to console and `logs/app.log`. Each major FastAPI, MCP, and MAF executor event includes code file, line number, function name, agent, event, correlation ID, and redacted details.

Current local sinks are console and file. Production should attach an OpenTelemetry exporter and route logs/traces to Application Insights or an enterprise observability backend.

## Human Review Policy

High-risk carrier results are marked `human_review_required=true`. The system is decision support only and should not be used as an automated enforcement or legal determination engine.

## Data Flow

The primary data source is the Department of Transportation Socrata SODA3 endpoint:

`https://data.transportation.gov/api/v3/views/p2mt-9ige/query.json`

The app uses this endpoint for source-of-record REST lookups. Azure AI Search remains the scalable RAG/indexed retrieval path and the CSV remains an offline fallback for development and testing.
