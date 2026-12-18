# Full prototype run. usage:
#   powershell -ExecutionPolicy Bypass -File run_all.ps1 -Synth            (synthetic test clip with ground truth)
#   powershell -ExecutionPolicy Bypass -File run_all.ps1 -Src clip.mp4 -Tags tags.json -Out runs\myclip
param([switch]$Synth, [string]$Src, [string]$Tags, [string]$Out = "..\..\runs\synth")
$ErrorActionPreference = "Continue"; $env:PYTHONUTF8 = "1"; $env:PYTHONIOENCODING = "utf-8"; $env:PYTHONDONTWRITEBYTECODE = "1"
$here = $PSScriptRoot; Set-Location $here
# tool paths come from pipeline.ps1 (sfcp.config.json / env). Standalone: set SFCP_BLENDER and SFCP_PYTHON first.
$blender = if ($env:SFCP_BLENDER) { $env:SFCP_BLENDER } else { "blender" }
$py = if ($env:SFCP_PYTHON) { $env:SFCP_PYTHON } else { "python" }
if (-not $env:PYTHONPATH) { $env:PYTHONPATH = Join-Path $here "..\..\pylib" }
New-Item -ItemType Directory -Force $Out | Out-Null; $Out = (Resolve-Path $Out).Path
$gt = @()
if ($Synth) {
  & $blender -b -P make_synth.py -- $Out *> "$Out\log_synth.txt"
  $Src = "$Out\frames"; $Tags = "$Out\tags.json"; $gt = @("$Out\gt.json")
}
& $py track.py $Src $Tags "$Out\tracks.json" *> "$Out\log_track.txt"; Get-Content "$Out\log_track.txt" -Tail 40
& $py lift3d.py "$Out\tracks.json" "$Out\scene3d.json" *> "$Out\log_lift.txt"; Get-Content "$Out\log_lift.txt" -Tail 40
& $blender -b -P build_blender.py -- "$Out\scene3d.json" $Out *> "$Out\log_build.txt"
Select-String -Path "$Out\log_build.txt" -Pattern "BUILD_DONE|Error" | Select-Object -Last 3
& $py compare.py "$Out\tracks.json" "$Out\proj2d.json" "$Out\scene3d.json" $Src "$Out\preview" "$Out\check" @gt *> "$Out\log_compare.txt"; Get-Content "$Out\log_compare.txt" -Tail 40

