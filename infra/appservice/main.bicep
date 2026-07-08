param location string = resourceGroup().location
param appName string
param containerImage string
param azureOpenAiEndpoint string
@secure()
param azureOpenAiApiKey string
param azureOpenAiChatDeployment string
param azureSearchEndpoint string
@secure()
param azureSearchApiKey string
param azureSearchIndex string = 'oos-orders'
@secure()
param socrataAppToken string
param dataSource string = 'socrata'

resource plan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: '${appName}-plan'
  location: location
  sku: {
    name: 'B1'
    tier: 'Basic'
  }
  kind: 'linux'
  properties: {
    reserved: true
  }
}

resource app 'Microsoft.Web/sites@2023-12-01' = {
  name: appName
  location: location
  kind: 'app,linux,container'
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: plan.id
    siteConfig: {
      linuxFxVersion: 'DOCKER|${containerImage}'
      appSettings: [
        { name: 'APP_ENV', value: 'prod' }
        { name: 'PORT', value: '80' }
        { name: 'WEBSITES_PORT', value: '80' }
        { name: 'DATA_SOURCE', value: dataSource }
        { name: 'SOCRATA_APP_TOKEN', value: socrataAppToken }
        { name: 'SOCRATA_REQUIRE_APP_TOKEN', value: 'true' }
        { name: 'USE_AZURE_OPENAI', value: 'true' }
        { name: 'REQUIRE_AZURE_OPENAI', value: 'true' }
        { name: 'USE_AZURE_SEARCH', value: 'true' }
        { name: 'AGENT_RUNTIME', value: 'microsoft_agent_framework' }
        { name: 'AZURE_OPENAI_ENDPOINT', value: azureOpenAiEndpoint }
        { name: 'AZURE_OPENAI_API_KEY', value: azureOpenAiApiKey }
        { name: 'AZURE_OPENAI_CHAT_DEPLOYMENT', value: azureOpenAiChatDeployment }
        { name: 'AZURE_SEARCH_ENDPOINT', value: azureSearchEndpoint }
        { name: 'AZURE_SEARCH_API_KEY', value: azureSearchApiKey }
        { name: 'AZURE_SEARCH_INDEX', value: azureSearchIndex }
      ]
    }
    httpsOnly: true
  }
}

output appServiceName string = app.name
output url string = 'https://${app.properties.defaultHostName}'
