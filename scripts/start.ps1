$ErrorActionPreference = "Stop"

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root

Write-Host "=== Prompt Engineering RAG ==="

function Use-Venv {
  $candidates = @(".venv", "venv")
  foreach ($name in $candidates) {
    $activate = Join-Path $root "$name\Scripts\Activate.ps1"
    if (Test-Path $activate) {
      . $activate
      return $name
    }
  }
  throw "No venv found. Create one: python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt"
}

function Test-HttpOk($url) {
  try {
    Invoke-RestMethod -Uri $url -Method Get -TimeoutSec 2 | Out-Null
    return $true
  } catch {
    return $false
  }
}

# 1) Ollama
if (-not (Test-HttpOk "http://localhost:11434/api/tags")) {
  Write-Host "✗ Ollama is not reachable at http://localhost:11434."
  Write-Host "  Start Ollama, then re-run this script."
  exit 1
}
Write-Host "✓ Ollama is running"

# 2) Qdrant (Docker)
if (-not (Test-HttpOk "http://localhost:6333/healthz")) {
  Write-Host "→ Starting Qdrant (Docker)…"
  docker start qdrant 2>$null | Out-Null
  if ($LASTEXITCODE -ne 0) {
    docker run -d --name qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant | Out-Null
  }
  Start-Sleep -Seconds 2
}
if (-not (Test-HttpOk "http://localhost:6333/healthz")) {
  Write-Host "✗ Qdrant is not reachable. Start Docker Desktop, then re-run this script."
  exit 1
}
Write-Host "✓ Qdrant is running"

# 3) Python API
$venvName = Use-Venv
$env:PYTHONPATH = "backend"

Write-Host "→ API: http://127.0.0.1:8000"
Write-Host "  Press Ctrl+C to stop the server (Ollama & Qdrant keep running)."

python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload

