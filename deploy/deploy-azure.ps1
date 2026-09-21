<#
.SYNOPSIS
    Deploy the CORA mock demo topology to Azure Container Apps.

.DESCRIPTION
    Builds both Docker images in Azure and deploys two Container Apps in one
    environment. This is explicitly a non-production mock demo: it does not
    provision durable PostgreSQL, private networking, managed identity, or Key
    Vault. Azure provider mode fails closed because this script has no secure
    secret-reference topology.

.EXAMPLE
    ./deploy/deploy-azure.ps1 -ResourceGroup cora-rg -Location centralindia

#>
[CmdletBinding()]
param(
    [string]$ResourceGroup = 'cora-rg',
    [string]$Location = 'centralindia',
    [string]$Environment = 'cora-env',
    [string]$BackendApp = 'cora-backend',
    [string]$FrontendApp = 'cora-frontend',
    [ValidateSet('mock', 'azure')][string]$Mode = 'mock',
    [string]$AzureEndpoint,
    [string]$SmallDeployment,
    [string]$MediumDeployment,
    [string]$LargeDeployment,
    [int]$MinReplicas = 1,
    [int]$MaxReplicas = 3
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot

if ($Mode -eq 'azure') {
    throw 'Azure provider mode is disabled: this demo script does not provision Key Vault references, managed identity, durable PostgreSQL, and required TLS topology.'
}

Write-Warning 'Deploying a non-production mock demo with ephemeral backend storage.'
Write-Host 'Checking Azure CLI...' -ForegroundColor Cyan
az version --output none
az extension add --name containerapp --upgrade --only-show-errors | Out-Null
az provider register --namespace Microsoft.App --wait | Out-Null
az provider register --namespace Microsoft.OperationalInsights --wait | Out-Null

Write-Host "Creating resource group '$ResourceGroup' in '$Location'..." -ForegroundColor Cyan
az group create --name $ResourceGroup --location $Location --output none

$backendEnv = @(
    'CORA_MODE=mock',
    'CORA_PRODUCTION_POSTURE=false',
    'CORA_DEPLOYMENT_CLASS=demo'
)

Write-Host 'Deploying backend...' -ForegroundColor Cyan
az containerapp up `
    --name $BackendApp `
    --resource-group $ResourceGroup `
    --environment $Environment `
    --location $Location `
    --source (Join-Path $repoRoot 'backend') `
    --target-port 8000 `
    --ingress internal `
    --min-replicas $MinReplicas `
    --max-replicas $MaxReplicas `
    --env-vars $backendEnv `
    --output none

$backendFqdn = az containerapp show --name $BackendApp --resource-group $ResourceGroup `
    --query 'properties.configuration.ingress.fqdn' --output tsv
$backendUrl = "https://$backendFqdn"
Write-Host "Backend: $backendUrl" -ForegroundColor Green

Write-Host 'Deploying dashboard...' -ForegroundColor Cyan
az containerapp up `
    --name $FrontendApp `
    --resource-group $ResourceGroup `
    --environment $Environment `
    --location $Location `
    --source (Join-Path $repoRoot 'frontend') `
    --target-port 8080 `
    --ingress external `
    --min-replicas $MinReplicas `
    --max-replicas $MaxReplicas `
    --env-vars "BACKEND_URL=$backendUrl" `
    --output none

$frontendFqdn = az containerapp show --name $FrontendApp --resource-group $ResourceGroup `
    --query 'properties.configuration.ingress.fqdn' --output tsv

Write-Host ''
Write-Host 'CORA mock demo is live:' -ForegroundColor Green
Write-Host "  Dashboard: https://$frontendFqdn"
Write-Host "  Internal backend: $backendUrl"
Write-Host '  Mode:      mock (simulated demo data; ephemeral storage)'
