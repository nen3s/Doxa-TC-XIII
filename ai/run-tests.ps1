$ErrorActionPreference = "Stop"

$aiRoot = $PSScriptRoot
$repoRoot = Split-Path -Parent $aiRoot
$python = Join-Path $aiRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    throw "Python environment not found: $python"
}

$suites = @(
    @{ Path = $repoRoot; Tests = "tests" },
    @{ Path = $aiRoot; Tests = "tests" },
    @{ Path = (Join-Path $aiRoot "doxa-ai-b"); Tests = "tests" }
)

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
        exit $result
    }
}
