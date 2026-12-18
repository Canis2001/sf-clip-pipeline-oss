# Render a frame range of an anime scene in N parallel Blender processes (no console windows).
# usage: powershell -File render_parallel.ps1 -Blend x.blend -Out dir -First 1 -Last 336 -N 3 [-Extra "--layer ships --planet real"]
param([string]$Blend, [string]$Out, [int]$First = 1, [int]$Last = 336, [int]$N = 3, [string]$Extra = "")
$B = if ($env:SFCP_BLENDER) { $env:SFCP_BLENDER } else { "blender" }; $Root = Split-Path -Parent $PSScriptRoot   # repo root
New-Item -ItemType Directory -Force $Out | Out-Null
$len = [math]::Ceiling(($Last - $First + 1) / $N); $ps = @()
for ($k = 0; $k -lt $N; $k++) {
  $fa = $First + $k * $len; $fb = [math]::Min($Last, $fa + $len - 1); if ($fa -gt $fb) { break }   # not $a/$b: PowerShell names ignore case, $b would overwrite $B
  $args_ = "-b `"$Blend`" -P `"$Root\step4_fx\anime_look.py`" -- `"$Out\part$k`" --frames $fa $fb --res 1280 720 $Extra"
  $ps += Start-Process $B -WindowStyle Hidden -ArgumentList $args_ -RedirectStandardOutput "$Out\log_part$k.txt" -RedirectStandardError "$Out\log_part$k.err" -PassThru }
$ps | Wait-Process
New-Item -ItemType Directory -Force "$Out\frames" | Out-Null
Get-ChildItem "$Out\part*" -Recurse -Filter *.png | Where-Object { $_.Name -match '^\d{4}\.png$' } | Copy-Item -Destination "$Out\frames\" -Force
"RENDER_PARALLEL_DONE $((Get-ChildItem "$Out\frames" -Filter *.png).Count)"
