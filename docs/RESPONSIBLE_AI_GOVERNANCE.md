# Responsible AI And Governance

## Controls Implemented

- Prompt-injection detection before retrieval or LLM calls.
- Sensitive-data redaction for common SSN/card-like patterns.
- Grounded-answer instruction for Azure OpenAI.
- Citations returned for retrieved OOS records.
- Agent trace returned for each request.
- Audit logging of blocked and completed requests.
- Deterministic risk scoring separated from LLM text generation.
- Evaluation scorecard for groundedness, citation coverage, and relevance.

## Data Governance

The included dataset is treated as a public regulatory dataset. The system avoids collecting additional personal data and redacts common sensitive identifiers if included in prompts.

## Model Governance

Azure OpenAI is used only for grounded summarization. Compliance risk levels come from deterministic rules in `RiskAgent`, not from hidden LLM reasoning.

## Operational Governance

Recommended production additions:

- Store secrets in Azure Key Vault.
- Use managed identity for Azure AI Search and Azure OpenAI where supported.
- Send traces and audit summaries to Application Insights / Log Analytics.
- Add approval workflow for high-risk outputs.
- Run evaluation suite in CI for every prompt, retrieval, or model deployment change.
