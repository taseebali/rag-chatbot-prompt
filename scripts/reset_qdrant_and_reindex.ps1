$ErrorActionPreference = "Stop"

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root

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

if (-not (Test-HttpOk "http://localhost:6333/healthz")) {
  Write-Host "✗ Qdrant is not reachable at http://localhost:6333. Start Docker Desktop and Qdrant first."
  exit 1
}

Use-Venv | Out-Null
$env:PYTHONPATH = "backend"

Write-Host "→ Deleting Qdrant collection (from RAG_QDRANT_COLLECTION)…"
python -c "from qdrant_client import QdrantClient; from app.core.config import get_settings; s=get_settings(); c=QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key); c.delete_collection(collection_name=s.qdrant_collection); print(f'Deleted collection: {s.qdrant_collection}')"

$manifest = Join-Path $root "data\.index_manifest.json"
if (Test-Path $manifest) {
  Remove-Item -Force $manifest
  Write-Host "→ Removed manifest: $manifest"
}

Write-Host "→ Re-indexing all files…"
python -m app.ingestion.pipeline

Write-Host ""
Write-Host "Done. Start the chat with: .\\scripts\\start.ps1"

