<#
.SYNOPSIS
  Production AWS SAM build and deployment script for Santastic Sync (Asia AWS region).

.DESCRIPTION
  1. Verifies the target AWS region is in Asia (ap-*, Locked Decision D-033).
  2. Stages a clean Lambda package directory (excluding .venv, tests, scripts, and local data).
  3. Builds and deploys infra/template.yaml (11 DynamoDB tables, Cognito User Pool/Client,
     API Gateway HTTP API with Cognito JWT Authorizer, and FastAPI Lambda).
  4. Prints the deployed stack outputs to configure in AWS Amplify Hosting.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\deploy-aws.ps1 `
    -Region ap-south-1 `
    -EnvironmentName prod `
    -AllowedOrigins "https://main.d1234567890.amplifyapp.com"
#>
param(
    [Parameter(Mandatory = $false)]
    [string]$Region = "ap-south-1",

    [Parameter(Mandatory = $false)]
    [ValidateSet("dev", "staging", "prod")]
    [string]$EnvironmentName = "prod",

    [Parameter(Mandatory = $true)]
    [string]$AllowedOrigins,

    [Parameter(Mandatory = $false)]
    [string]$StackName = "santastic-sync-prod",

    [Parameter(Mandatory = $false)]
    [int]$MaxEventParticipants = 200,

    [Parameter(Mandatory = $false)]
    [string]$AlertEmail = "",

    [Parameter(Mandatory = $false)]
    [switch]$UseContainer
)

$ErrorActionPreference = "Stop"

if (-not $Region.StartsWith("ap-")) {
    throw "Locked Decision D-033 violation: Region '$Region' is not an Asia AWS region (ap-*)."
}

foreach ($cli in @("aws", "sam")) {
    if (-not (Get-Command $cli -ErrorAction SilentlyContinue)) {
        throw "Required CLI '$cli' was not found on PATH. Install AWS CLI v2 and AWS SAM CLI first."
    }
}

$root = Split-Path -Parent $PSScriptRoot
# Stage and build in a fresh local temp directory outside OneDrive to avoid Windows
# read-only attribute / file-lock errors (`[WinError 5] Access is denied`) during `sam build`.
$workRoot = Join-Path $env:TEMP ("santastic-sync-sam-" + [DateTime]::UtcNow.ToString("yyyyMMdd-HHmmss"))
$stageRoot = Join-Path $workRoot "clean-stage"
$stageBackend = Join-Path $stageRoot "backend"
$stageInfra = Join-Path $stageRoot "infra"

New-Item -ItemType Directory -Path $stageBackend -Force | Out-Null
New-Item -ItemType Directory -Path $stageInfra -Force | Out-Null

# Copy strictly runtime backend modules (exclude .venv, tests, scripts, local SQLite data)
Copy-Item -Path (Join-Path $root "backend\app") -Destination (Join-Path $stageBackend "app") -Recurse
Copy-Item -Path (Join-Path $root "backend\assignment_and_repair_engine.py") -Destination $stageBackend
Copy-Item -Path (Join-Path $root "backend\lambda_handler.py") -Destination $stageBackend
Copy-Item -Path (Join-Path $root "backend\requirements.txt") -Destination $stageBackend
Get-ChildItem -Path $stageBackend -Include "__pycache__" -Recurse -Directory | Remove-Item -Recurse -Force

Copy-Item -Path (Join-Path $root "infra\template.yaml") -Destination (Join-Path $stageInfra "template.yaml")

$templateFile = Join-Path $stageInfra "template.yaml"
$buildDir = Join-Path $workRoot "build"
$cacheDir = Join-Path $workRoot "cache"

# Strip any ReadOnly attributes inherited from OneDrive copies
Get-ChildItem -Path $stageRoot -Recurse -Force | ForEach-Object {
    $_.Attributes = $_.Attributes -band (-bnot [System.IO.FileAttributes]::ReadOnly)
}

Write-Host "Using isolated temp build workspace: $workRoot"

Push-Location $workRoot
try {
    Write-Host "Validating SAM template..."
    & sam validate --template-file $templateFile --region $Region
    if ($LASTEXITCODE -ne 0) { throw "SAM template validation failed." }

    Write-Host "Building Lambda deployment artifact..."
    $buildArgs = @(
        "build",
        "--template-file", $templateFile,
        "--build-dir", $buildDir,
        "--cache-dir", $cacheDir
    )
    if ($UseContainer) {
        $buildArgs += "--use-container"
    }
    & sam @buildArgs
    if ($LASTEXITCODE -ne 0) { throw "SAM build failed." }

    $builtTemplate = Join-Path $buildDir "template.yaml"
    $paramOverrides = @(
        "EnvironmentName=$EnvironmentName",
        "AllowedOrigins=$AllowedOrigins",
        "MaxEventParticipants=$MaxEventParticipants"
    )
    if ($AlertEmail -ne "") {
        $paramOverrides += "AlertEmail=$AlertEmail"
    }

    Write-Host "Deploying stack '$StackName' to AWS region '$Region'..."
    & sam deploy `
        --template-file $builtTemplate `
        --stack-name $StackName `
        --region $Region `
        --capabilities CAPABILITY_IAM `
        --resolve-s3 `
        --no-fail-on-empty-changeset `
        --parameter-overrides $paramOverrides
    if ($LASTEXITCODE -ne 0) { throw "SAM deployment failed." }
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "Deployment succeeded. Configure these environment variables in AWS Amplify Hosting:"
& aws cloudformation describe-stacks `
    --stack-name $StackName `
    --region $Region `
    --query "Stacks[0].Outputs[].[OutputKey,OutputValue]" `
    --output table
