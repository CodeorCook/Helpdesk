param([switch]$Reload)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Missing .venv. Install the project dependencies first.'
}

# Anchor both module resolution and .env lookup to this Helpdesk checkout.
Push-Location -LiteralPath $projectRoot
try {
    & $pythonPath -X utf8 -c "import main; paths = main.app.openapi()['paths']; assert '/api/v1/auth/login' in paths and '/api/v1/auth/me' in paths, 'Missing Helpdesk auth routes'; print('Helpdesk app:', main.__file__)"
    if ($LASTEXITCODE -ne 0) { throw 'Helpdesk app preflight failed.' }
    $uvicornArgs = @('-X', 'utf8', '-m', 'uvicorn', 'main:app', '--app-dir', $projectRoot, '--host', '127.0.0.1', '--port', '8000')
    if ($Reload) { $uvicornArgs += '--reload' }
    & $pythonPath @uvicornArgs
    if ($LASTEXITCODE -ne 0) { throw 'Backend failed to start. Check the error above and whether port 8000 is already occupied.' }
}
finally {
    Pop-Location
}
