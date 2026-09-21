<#
.SYNOPSIS
    Provision and deploy CORA to Azure App Service.

.DESCRIPTION
    Creates or reuses a Linux B1 App Service plan, Basic ACR, PostgreSQL Flexible
    Server, and RBAC-enabled Key Vault. Secrets are generated locally, written to
    Key Vault without being printed, and consumed through the Web App's managed
    identity. The PostgreSQL firewall permits only exact Web App outbound IPs.

.EXAMPLE
    ./deploy/deploy-appservice.ps1 -SubscriptionId '<subscription-id>' `
        -AppName '<globally-unique-app-name>' `
        -PostgresServer '<globally-unique-postgres-name>' `
        -ContainerRegistry '<globallyuniqueacrname>' `
        -KeyVault '<globally-unique-key-vault-name>' -ApproveCosts
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$SubscriptionId,
    [string]$ResourceGroup = 'cora-rg',
    [string]$Location = 'centralindia',
    [Parameter(Mandatory)][string]$AppName,
    [string]$AppServicePlan = 'cora-plan',
    [Parameter(Mandatory)][string]$PostgresServer,
    [string]$PostgresDatabase = 'cora_prod',
    [Parameter(Mandatory)][string]$ContainerRegistry,
    [Parameter(Mandatory)][string]$KeyVault,
    [string]$DatabaseAdmin = 'coradeployer',
    [string]$DatabaseUser = 'cora_app',
    [string]$ImageTag = $(Get-Date -Format 'yyyyMMddHHmmss'),
    [switch]$ApproveCosts
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repoRoot 'backend/.venv/Scripts/python.exe'
$postgresCa = Join-Path $env:TEMP 'cora-azure-postgres-ca.pem'

function Invoke-Az {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    & az @Arguments --only-show-errors
    if ($LASTEXITCODE -ne 0) {
        throw "Azure CLI command failed: az $($Arguments[0..1] -join ' ')"
    }
}

function Test-Az {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    & az @Arguments --only-show-errors --output none 2>$null
    return $LASTEXITCODE -eq 0
}

function Ensure-AzRoleAssignment(
    [string]$PrincipalId,
    [string]$PrincipalType,
    [string]$Role,
    [string]$Scope
) {
    $count = & az role assignment list --assignee $PrincipalId --role $Role --scope $Scope `
        --query 'length(@)' --output tsv --only-show-errors
    if ($LASTEXITCODE -ne 0) { throw "Unable to inspect role '$Role'." }
    if ([int]$count -eq 0) {
        Invoke-Az role assignment create --assignee-object-id $PrincipalId `
            --assignee-principal-type $PrincipalType --role $Role --scope $Scope --output none
    }
}

function New-RandomBase64([int]$ByteCount = 32) {
    $bytes = New-Object byte[] $ByteCount
    [Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return [Convert]::ToBase64String($bytes)
}

function Get-OrCreateSecret([string]$Name, [scriptblock]$Factory) {
    $value = & az keyvault secret show --vault-name $KeyVault --name $Name `
        --query value --output tsv --only-show-errors 2>$null
    if ($LASTEXITCODE -eq 0 -and $value) {
        return $value
    }
    $value = & $Factory
    & az keyvault secret set --vault-name $KeyVault --name $Name --value $value `
        --output none --only-show-errors
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to create Key Vault secret '$Name'."
    }
    return $value
}

function Wait-ForCoraReady([string]$BaseUrl, [int]$TimeoutSeconds = 600) {
    $deadline = [DateTimeOffset]::UtcNow.AddSeconds($TimeoutSeconds)
    $lastError = 'no response received'
    while ([DateTimeOffset]::UtcNow -lt $deadline) {
        try {
            $ready = Invoke-RestMethod -Uri "$BaseUrl/api/v1/ready" -TimeoutSec 15
            if ($ready.status -eq 'ready') {
                $live = Invoke-RestMethod -Uri "$BaseUrl/api/v1/live" -TimeoutSec 15
                $ui = Invoke-WebRequest -Uri $BaseUrl -TimeoutSec 15 -UseBasicParsing
                if ($live.status -eq 'alive' -and $ui.StatusCode -eq 200) { return }
            }
            $lastError = "readiness status was '$($ready.status)'"
        } catch {
            $lastError = $_.Exception.Message
        }
        Start-Sleep -Seconds 10
    }
    throw "CORA did not become ready within $TimeoutSeconds seconds: $lastError"
}

if ($AppName -notmatch '^[a-z0-9-]{2,60}$') { throw 'APP_NAME is invalid.' }
if ($ContainerRegistry -notmatch '^[a-zA-Z0-9]{5,50}$') { throw 'CONTAINER_REGISTRY is invalid.' }
if ($PostgresDatabase -notmatch '^[a-zA-Z_][a-zA-Z0-9_]{0,62}$') { throw 'POSTGRES_DATABASE is invalid.' }
if ($DatabaseUser -notmatch '^[a-zA-Z_][a-zA-Z0-9_]{0,62}$') { throw 'Database application user is invalid.' }

Invoke-Az version --output none
Invoke-Az account set --subscription $SubscriptionId
$account = & az account show --query '{name:name,id:id,state:state}' --output json | ConvertFrom-Json
if ($account.state -ne 'Enabled') { throw 'The selected Azure subscription is not enabled.' }

if (-not $ApproveCosts) {
    Write-Host 'No Azure resources were changed.' -ForegroundColor Yellow
    Write-Host 'Planned billable SKUs: App Service B1 Linux, ACR Basic, PostgreSQL Standard_B1ms/32 GiB.'
    Write-Host 'Key Vault is consumption-priced. PostgreSQL backups retain 7 days.'
    Write-Host 'Review Azure pricing, then rerun with -ApproveCosts to authorize creation or updates.'
    exit 2
}

Invoke-Az provider register --namespace Microsoft.Web --wait --output none
Invoke-Az provider register --namespace Microsoft.ContainerRegistry --wait --output none
Invoke-Az provider register --namespace Microsoft.DBforPostgreSQL --wait --output none
Invoke-Az provider register --namespace Microsoft.KeyVault --wait --output none

if (-not (Test-Az group show --name $ResourceGroup)) {
    Invoke-Az group create --name $ResourceGroup --location $Location --output none
}

if (-not (Test-Az appservice plan show --name $AppServicePlan --resource-group $ResourceGroup)) {
    Invoke-Az appservice plan create --name $AppServicePlan --resource-group $ResourceGroup `
        --location $Location --is-linux --sku B1 --output none
}

if (-not (Test-Az acr show --name $ContainerRegistry --resource-group $ResourceGroup)) {
    Invoke-Az acr create --name $ContainerRegistry --resource-group $ResourceGroup `
        --location $Location --sku Basic --admin-enabled false --output none
}
$acrId = & az acr show --name $ContainerRegistry --resource-group $ResourceGroup `
    --query id --output tsv --only-show-errors
$loginServer = & az acr show --name $ContainerRegistry --resource-group $ResourceGroup `
    --query loginServer --output tsv --only-show-errors
$image = "$loginServer/$AppName`:$ImageTag"

Push-Location $repoRoot
try {
    Invoke-Az acr build --registry $ContainerRegistry --image "$AppName`:$ImageTag" `
        --file Dockerfile.azure . --output none
} finally {
    Pop-Location
}

if (-not (Test-Az webapp show --name $AppName --resource-group $ResourceGroup)) {
    Invoke-Az webapp create --name $AppName --resource-group $ResourceGroup `
        --plan $AppServicePlan --container-image-name $image --assign-identity '[system]' `
        --acr-use-identity --acr-identity '[system]' --output none
}
$principalId = & az webapp identity assign --name $AppName --resource-group $ResourceGroup `
    --identities '[system]' --query principalId --output tsv --only-show-errors
Ensure-AzRoleAssignment $principalId 'ServicePrincipal' 'AcrPull' $acrId
Invoke-Az webapp config set --name $AppName --resource-group $ResourceGroup `
    --acr-use-identity true --acr-identity '[system]' --output none
Invoke-Az webapp config container set --name $AppName --resource-group $ResourceGroup `
    --container-image-name $image --container-registry-url "https://$loginServer" `
    --enable-app-service-storage true --output none

if (-not (Test-Az keyvault show --name $KeyVault --resource-group $ResourceGroup)) {
    Invoke-Az keyvault create --name $KeyVault --resource-group $ResourceGroup `
        --location $Location --enable-rbac-authorization true --output none
}
$vaultId = & az keyvault show --name $KeyVault --resource-group $ResourceGroup `
    --query id --output tsv --only-show-errors
$operatorId = & az ad signed-in-user show --query id --output tsv --only-show-errors
Ensure-AzRoleAssignment $operatorId 'User' 'Key Vault Secrets Officer' $vaultId

$adminPassword = Get-OrCreateSecret 'postgres-admin-password' { (New-RandomBase64 36) + 'aA1!' }
$databasePassword = Get-OrCreateSecret 'postgres-app-password' { (New-RandomBase64 36) + 'aA1!' }
Get-OrCreateSecret 'bootstrap-api-key' { 'cora_' + (New-RandomBase64 36) } | Out-Null
Get-OrCreateSecret 'encryption-master-key' { New-RandomBase64 32 } | Out-Null
Get-OrCreateSecret 'webhook-signing-key' { New-RandomBase64 48 } | Out-Null

$clientIp = (Invoke-RestMethod -Uri 'https://api.ipify.org').Trim()
if ($clientIp -notmatch '^\d{1,3}(\.\d{1,3}){3}$') { throw 'Unable to determine the deployment client IPv4 address.' }
$temporaryFirewall = 'cora-deployment-client'

if (-not (Test-Az postgres flexible-server show --name $PostgresServer --resource-group $ResourceGroup)) {
    Invoke-Az postgres flexible-server create --name $PostgresServer `
        --resource-group $ResourceGroup --location $Location --admin-user $DatabaseAdmin `
        --admin-password $adminPassword --tier Burstable --sku-name Standard_B1ms `
        --storage-size 32 --version 17 --backup-retention 7 --geo-redundant-backup Disabled `
        --public-access $clientIp --yes --output none
} else {
    Invoke-Az postgres flexible-server firewall-rule create --name $PostgresServer `
        --resource-group $ResourceGroup --rule-name $temporaryFirewall `
        --start-ip-address $clientIp --end-ip-address $clientIp --output none
}
Invoke-Az postgres flexible-server parameter set --name require_secure_transport --value on `
    --server-name $PostgresServer --resource-group $ResourceGroup --output none

$postgresHost = "$PostgresServer.postgres.database.azure.com"
Invoke-WebRequest -Uri 'https://dl.cacerts.digicert.com/DigiCertGlobalRootG2.crt.pem' `
    -OutFile $postgresCa -UseBasicParsing
if (-not (Test-Path $python)) {
    throw "Backend virtual environment is missing at $python. Install backend dependencies first."
}
$env:PGHOST = $postgresHost
$env:PGPORT = '5432'
$env:PGADMINUSER = $DatabaseAdmin
$env:PGADMINPASSWORD = $adminPassword
$env:PGAPPUSER = $DatabaseUser
$env:PGAPPPASSWORD = $databasePassword
$env:PGAPPDATABASE = $PostgresDatabase
$env:PGSSLROOTCERT = $postgresCa
try {
    & $python -m scripts.provision_azure_postgres
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL application role bootstrap failed.' }
} finally {
    @(
        'PGHOST', 'PGPORT', 'PGADMINUSER', 'PGADMINPASSWORD',
        'PGAPPUSER', 'PGAPPPASSWORD', 'PGAPPDATABASE', 'PGSSLROOTCERT'
    ) | ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
    Remove-Item $postgresCa -Force -ErrorAction SilentlyContinue
}

$outboundIps = (& az webapp show --name $AppName --resource-group $ResourceGroup `
    --query outboundIpAddresses --output tsv --only-show-errors) -split ',' | Where-Object { $_ }
$ruleNumber = 0
foreach ($ip in $outboundIps) {
    $ruleNumber++
    Invoke-Az postgres flexible-server firewall-rule create --name $PostgresServer `
        --resource-group $ResourceGroup --rule-name ("cora-app-{0:d2}" -f $ruleNumber) `
        --start-ip-address $ip --end-ip-address $ip --output none
}
Invoke-Az postgres flexible-server firewall-rule delete --name $PostgresServer `
    --resource-group $ResourceGroup --rule-name $temporaryFirewall --yes --output none

$encodedPassword = [Uri]::EscapeDataString($databasePassword)
$databaseUrl = "postgresql+psycopg://$DatabaseUser`:$encodedPassword@$postgresHost`:5432/$PostgresDatabase" +
    '?sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt'
& az keyvault secret set --vault-name $KeyVault --name database-url --value $databaseUrl `
    --output none --only-show-errors
if ($LASTEXITCODE -ne 0) { throw 'Unable to store the application database URL.' }

$appSecretNames = @('database-url', 'bootstrap-api-key', 'encryption-master-key', 'webhook-signing-key')
$secretUris = @{}
foreach ($secretName in $appSecretNames) {
    $secretId = & az keyvault secret show --vault-name $KeyVault --name $secretName `
        --query id --output tsv --only-show-errors
    $secretUris[$secretName] = $secretId
    Ensure-AzRoleAssignment $principalId 'ServicePrincipal' 'Key Vault Secrets User' $secretId
}

$appUrl = "https://$AppName.azurewebsites.net"
$settings = @(
    'DEBUG=false',
    'CORA_MODE=mock',
    'CORA_DEBUG=false',
    'CORA_PRODUCTION_POSTURE=true',
    'CORA_REQUIRE_API_KEY=true',
    "CORA_ALLOWED_HOSTS=$AppName.azurewebsites.net",
    "CORA_CORS_ORIGINS=$appUrl",
    'CORA_DATABASE_TLS_CA_PATH=/etc/ssl/certs/ca-certificates.crt',
    'CORA_REFERENCE_STORAGE_BACKEND=encrypted_local',
    'CORA_ENCRYPTED_OBJECT_PATH=/home/data/objects',
    'CORA_WEBHOOK_DELIVERY_ENABLED=true',
    'CORA_VAEG_ENABLED=false',
    'CORA_VAEG_MODE=legacy',
    'WEBSITES_PORT=8000',
    'WEBSITES_ENABLE_APP_SERVICE_STORAGE=true',
    "CORA_DATABASE_URL=@Microsoft.KeyVault(SecretUri=$($secretUris['database-url']))",
    "CORA_BOOTSTRAP_API_KEY=@Microsoft.KeyVault(SecretUri=$($secretUris['bootstrap-api-key']))",
    "CORA_ENCRYPTION_MASTER_KEY=@Microsoft.KeyVault(SecretUri=$($secretUris['encryption-master-key']))",
    "CORA_WEBHOOK_SIGNING_KEY=@Microsoft.KeyVault(SecretUri=$($secretUris['webhook-signing-key']))"
)
Invoke-Az webapp config appsettings set --name $AppName --resource-group $ResourceGroup `
    --settings $settings --output none
Invoke-Az webapp config set --name $AppName --resource-group $ResourceGroup `
    --always-on true --ftps-state Disabled --http20-enabled true --min-tls-version 1.2 `
    --health-check-path /api/v1/ready --output none
Invoke-Az webapp update --name $AppName --resource-group $ResourceGroup --https-only true --output none
Invoke-Az webapp log config --name $AppName --resource-group $ResourceGroup `
    --docker-container-logging filesystem --level information --output none
Invoke-Az webapp restart --name $AppName --resource-group $ResourceGroup --output none
Wait-ForCoraReady $appUrl

$adminPassword = $null
$databasePassword = $null
$databaseUrl = $null

Write-Host "Deployment verified: $appUrl" -ForegroundColor Green
Write-Host "Resources: $ResourceGroup | $AppServicePlan | $ContainerRegistry | $PostgresServer | $KeyVault"
Write-Host 'No secret values were printed. Retrieve the bootstrap key privately from Key Vault when needed.'