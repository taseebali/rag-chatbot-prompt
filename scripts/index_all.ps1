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

Use-Venv | Out-Null
$env:PYTHONPATH = "backend"

Write-Host "Indexing PDFs and videos under data/ …"
python -m app.ingestion.pipeline

Write-Host ""
Write-Host "Done. Start the chat with: .\\scripts\\start.ps1"

