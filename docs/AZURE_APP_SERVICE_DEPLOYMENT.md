# Azure App Service Docker Deployment

This path publishes the FastAPI + Microsoft Agent Framework application as a clickable HTTPS web app.

## What The Client Can Click

After deployment, the client can open:

- `https://<app-name>.azurewebsites.net/health`
- `https://<app-name>.azurewebsites.net/docs`
- `https://<app-name>.azurewebsites.net/query` through Swagger UI
- `https://<app-name>.azurewebsites.net/agents`
- `https://<app-name>.azurewebsites.net/governance`

This is different from seeing agents under the Azure AI Foundry portal Agents tab. App Service runs the code as a web application. Foundry Hosted Agents are a separate deployment model.

## Local Docker Validation

```powershell
cd C:\Users\venka\Documents\Codex\2026-07-07\new-chat\outputs\oos-agent-workflow
docker build -t oos-agent-workflow:local .
docker run --rm -p 8080:80 --env-file .env oos-agent-workflow:local
```

Then test:

```powershell
curl http://localhost:8080/health
```

## Azure Resources

Recommended resources:

- Azure Container Registry
- Azure App Service for Linux Containers
- App Service Plan
- Azure OpenAI / Foundry model deployment
- Azure AI Search, when production retrieval is enabled
- Application Insights, optional but recommended

## CLI Deployment Outline

Replace names and region with values for your Azure subscription.

```powershell
$rg = "rg-oos-agent-poc"
$location = "eastus"
$acr = "acroosagentpoc"
$app = "app-oos-agent-poc"
$plan = "plan-oos-agent-poc"
$image = "$acr.azurecr.io/oos-agent-workflow:latest"

az group create --name $rg --location $location
az acr create --resource-group $rg --name $acr --sku Basic
az acr login --name $acr

docker build -t oos-agent-workflow:latest .
docker tag oos-agent-workflow:latest $image
docker push $image

az appservice plan create --name $plan --resource-group $rg --is-linux --sku B1
az webapp create --resource-group $rg --plan $plan --name $app --deployment-container-image-name $image
```

Set runtime configuration as App Service settings. Do not put secrets in source code.

```powershell
az webapp config appsettings set --resource-group $rg --name $app --settings `
  PORT=80 `
  WEBSITES_PORT=80 `
  WEBSITE_WARMUP_PATH=/health `
  WEBSITES_CONTAINER_START_TIME_LIMIT=1800 `
  APP_ENV=prod `
  DATA_SOURCE=socrata `
  SOCRATA_APP_TOKEN="<socrata-token>" `
  SOCRATA_REQUIRE_APP_TOKEN=true `
  USE_AZURE_OPENAI=true `
  REQUIRE_AZURE_OPENAI=true `
  AZURE_OPENAI_ENDPOINT="<foundry-or-azure-openai-endpoint>" `
  AZURE_OPENAI_API_KEY="<azure-openai-key>" `
  AZURE_OPENAI_CHAT_DEPLOYMENT="<deployment-name>" `
  USE_AZURE_SEARCH=false `
  AGENT_RUNTIME=microsoft_agent_framework
```

For the first client demo, `USE_AZURE_SEARCH=false` is acceptable because Socrata is the source-of-record REST API and Azure AI Search is already present as a production RAG placeholder.

## Client Testing

Share the App Service URL:

```text
https://<app-name>.azurewebsites.net/docs
```

The Swagger UI is the easiest clickable test surface. The client can run `/health`, `/agents`, `/governance`, and `/query` without installing Python or VS Code.

## Startup Troubleshooting

If App Service reports `Container did not start within expected time limit`, check these first:

- `WEBSITES_PORT=80` so App Service probes the Uvicorn port exposed by the image.
- `WEBSITE_WARMUP_PATH=/health` so the warmup probe hits a 200 endpoint.
- `WEBSITES_CONTAINER_START_TIME_LIMIT=1800` to allow slow image pulls or cold starts.
- `USE_AZURE_SEARCH=false` for the first boot unless Azure Search settings are complete.
- App Service Log Stream for Python import errors or missing environment variables.

## Foundry Visibility

Deploying this Docker image to App Service does not automatically create visible agents in the Azure AI Foundry Agents tab.

Use this App Service path when the client needs a clickable API/web endpoint for testing. Use Foundry Hosted Agents when the client specifically requires the agent resource to appear and be managed from Azure AI Foundry.
