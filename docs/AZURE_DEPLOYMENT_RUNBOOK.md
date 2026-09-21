# CORA Azure App Service Runbook

## Architecture

- One Linux App Service container serves the FastAPI API and compiled React/Vite dashboard.
- Azure Container Registry builds and stores the image.
- Azure Database for PostgreSQL Flexible Server stores application state.
- Key Vault stores database and application secrets; App Service reads only four application secrets with managed identity.
- `/home/data/objects` uses App Service persistent storage for encrypted restored context objects.

The application uses `X-API-Key` header authentication and does not use cookies. Django-style
CSRF trusted origins are therefore not applicable. `CORA_ALLOWED_HOSTS` and same-origin
`CORA_CORS_ORIGINS` are set to the Azure Web App hostname.

## Deploy

Prerequisites are Azure CLI, Docker, and the backend virtual environment. Authenticate and select
the subscription without placing credentials in source:

```powershell
az version
az login --use-device-code
$subscription = "<SUBSCRIPTION_ID>"
$app = "<GLOBALLY_UNIQUE_APP_NAME>"
$postgres = "<GLOBALLY_UNIQUE_POSTGRES_NAME>"
$registry = "<GLOBALLY_UNIQUE_ACR_NAME>"
$vault = "<GLOBALLY_UNIQUE_KEY_VAULT_NAME>"
$deploy = @{
	SubscriptionId = $subscription
	AppName = $app
	PostgresServer = $postgres
	ContainerRegistry = $registry
	KeyVault = $vault
}
./deploy/deploy-appservice.ps1 @deploy
./deploy/deploy-appservice.ps1 @deploy -ApproveCosts
```

The first script invocation is a non-mutating cost gate. The approved invocation creates or reuses
the named resources, builds `Dockerfile.azure` in ACR, creates the restricted `cora_app` database
role, applies exact outbound-IP firewall rules, configures Key Vault references, and restarts the app.
Alembic runs `upgrade head` in the container startup command. The bootstrap administrator is created
idempotently and its secret is stored only in Key Vault. Demo data is not seeded. The deployment
command waits up to ten minutes and fails unless `/live`, `/ready`, and the dashboard all respond.
VAEG is explicitly pinned to legacy mode. In this single-container topology the API lifespan owns
the webhook delivery worker; Compose deployments use the dedicated worker service instead.

## Verify

```powershell
$rg = "cora-rg"
$app = "<GLOBALLY_UNIQUE_APP_NAME>"
$vault = "<GLOBALLY_UNIQUE_KEY_VAULT_NAME>"
$registry = "<GLOBALLY_UNIQUE_ACR_NAME>"
$postgres = "<GLOBALLY_UNIQUE_POSTGRES_NAME>"
$url = "https://$app.azurewebsites.net"
az webapp show -g $rg -n $app --query "{state:state,host:defaultHostName,httpsOnly:httpsOnly}" -o table
Invoke-RestMethod "$url/api/v1/live"
Invoke-RestMethod "$url/api/v1/ready"
Invoke-WebRequest $url -UseBasicParsing | Select-Object StatusCode
az webapp log tail -g $rg -n $app
```

Retrieve the administrator key privately, then enter it into the dashboard login dialog. Do not
paste it into chat or command history:

```powershell
az keyvault secret show --vault-name $vault --name bootstrap-api-key --query value -o tsv
```

Verify persistence by creating a run in the dashboard, recording its run ID, restarting, signing in
again, and confirming that the run remains in Recent decisions:

```powershell
az webapp restart -g $rg -n $app
```

## Operate

Redeploy a new immutable image:

```powershell
$tag = Get-Date -Format yyyyMMddHHmmss
az acr build --registry $registry --image "$app`:$tag" --file Dockerfile.azure .
az webapp config container set -g $rg -n $app --container-image-name "$registry.azurecr.io/$app`:$tag" --container-registry-url "https://$registry.azurecr.io"
az webapp restart -g $rg -n $app
```

Restart and stream logs:

```powershell
az webapp restart -g $rg -n $app
az webapp log tail -g $rg -n $app
```

Create an on-demand PostgreSQL backup when supported by the selected server version; automated
backups retain seven days regardless:

```powershell
az postgres flexible-server backup create -g $rg -n $postgres --backup-name "manual-$(Get-Date -Format yyyyMMddHHmmss)"
az postgres flexible-server backup list -g $rg -n $postgres -o table
```

## GitHub Actions

The deployment workflow uses Azure workload identity federation. Configure GitHub environment
`production` with secrets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, and `AZURE_SUBSCRIPTION_ID`.
Configure non-secret variables `AZURE_RESOURCE_GROUP`, `AZURE_ACR_NAME`, and `AZURE_WEBAPP_NAME`.
Grant the federated identity only the resource-group deployment permissions it needs. No credential
belongs in workflow YAML.

## Teardown

Teardown is destructive and requires explicit approval. Export required PostgreSQL and object data
first, then inspect and delete the resource group:

```powershell
az resource list -g "cora-rg" -o table
az group delete -n "cora-rg" --yes --no-wait
```