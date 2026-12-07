# Starts the three component servers the NeuroVox app talks to, each in its
# own window, so the full pipeline runs:
#   recording -> Component 1 quality gate (8001)
#             -> Component 2 phonation (8000) + Component 3 DDK (8002)
#             -> fusion in the app's Reports screen
#
# Run from anywhere:  powershell -ExecutionPolicy Bypass -File start_servers.ps1
# Then on a phone:    flutter run --dart-define=API_HOST=<this-laptop-wifi-ip>

$root = $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Error "No virtual environment at $python. Set it up first (see SETUP.md)."
    exit 1
}

$servers = @(
    @{ Name = "Component 1 - quality gate"; App = "component1_robustness.api:app"; Port = 8001 },
    @{ Name = "Component 2 - phonation";    App = "component2_phonation.api:app";  Port = 8000 },
    @{ Name = "Component 3 - DDK";          App = "component3_ddk.api:app";        Port = 8002 }
)

foreach ($s in $servers) {
    $cmd = "`$Host.UI.RawUI.WindowTitle = '$($s.Name) :$($s.Port)'; " +
           "& '$python' -m uvicorn $($s.App) --host 0.0.0.0 --port $($s.Port)"
    Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit", "-Command", $cmd
    Write-Host "Started $($s.Name) on port $($s.Port)"
}

Write-Host ""
Write-Host "Check they are up:"
foreach ($s in $servers) { Write-Host "  http://127.0.0.1:$($s.Port)/health" }
