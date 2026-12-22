param(
    [switch]$RealBackend,
    [string]$Password = $env:DOXA_E2E_PASSWORD
)

$ErrorActionPreference = "Stop"

$aiRoot = $PSScriptRoot
$repoRoot = Split-Path -Parent $aiRoot
$python = Join-Path $aiRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    throw "Python environment not found: $python"
}

if ($RealBackend -and [string]::IsNullOrWhiteSpace($Password)) {
    throw "Set DOXA_E2E_PASSWORD or pass -Password to run tests against the real backend."
}

$suites = @(
    @{ Path = $repoRoot; Tests = "tests" },
    @{ Path = $aiRoot; Tests = "tests" },
    @{ Path = (Join-Path $aiRoot "doxa-ai-b"); Tests = "tests" }
)

$previousMockBackend = $env:MOCK_BACKEND
$previousRealBackend = $env:RUN_REAL_BACKEND_TESTS
$previousE2ePassword = $env:DOXA_E2E_PASSWORD
$env:MOCK_BACKEND = "true"
$exitCode = 0

try {
    foreach ($suite in $suites) {
        Push-Location $suite.Path
        try {
            Write-Host "Running $($suite.Tests) from $($suite.Path)"
            & $python -m pytest -q $suite.Tests
            $result = $LASTEXITCODE
        }
        finally {
            Pop-Location
        }

        if ($result -ne 0) {
            $exitCode = $result
            break
        }
    }

    if ($RealBackend -and $exitCode -eq 0) {
        Write-Host "Running real backend E2E tests from $aiRoot"
        $env:MOCK_BACKEND = "false"
        $env:RUN_REAL_BACKEND_TESTS = "1"
        $env:DOXA_E2E_PASSWORD = $Password
        Push-Location $aiRoot
        try {
            & $python -m pytest -q tests_e2e
            $exitCode = $LASTEXITCODE
        }
        finally {
            Pop-Location
        }
    }
}
finally {
    if ($null -eq $previousMockBackend) {
        Remove-Item Env:MOCK_BACKEND -ErrorAction SilentlyContinue
    }
    else {
        $env:MOCK_BACKEND = $previousMockBackend
    }

    if ($null -eq $previousRealBackend) {
        Remove-Item Env:RUN_REAL_BACKEND_TESTS -ErrorAction SilentlyContinue
    }
    else {
        $env:RUN_REAL_BACKEND_TESTS = $previousRealBackend
    }

    if ($null -eq $previousE2ePassword) {
        Remove-Item Env:DOXA_E2E_PASSWORD -ErrorAction SilentlyContinue
    }
    else {
        $env:DOXA_E2E_PASSWORD = $previousE2ePassword
    }
}

exit $exitCode
