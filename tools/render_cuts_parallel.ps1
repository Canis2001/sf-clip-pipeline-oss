# カットごとに分けて並列レンダし、最後に1本へつなぐ。
# Colab の GPU は同時1台まで（2026-12-17 実測: 2台目以降は "Allocation refused"）。そこで作業者を
#   pc    : この PC の GPU（EEVEE アニメ調は 1コマ約2.3秒、Colab T4 の約35倍速い）
#   colab : Colab GPU 1台（Cycles 写実調や AI 拡大向き）
# に分け、カットを重い順に空いている作業者へ配る。
# usage: powershell -File render_cuts_parallel.ps1 -Fx <fx.blend> -Shotlist <shotlist.json> -Out <dir> [-PcJobs 2] [-UseColab]
param([Parameter(Mandatory)][string]$Fx, [Parameter(Mandatory)][string]$Shotlist, [Parameter(Mandatory)][string]$Out,
      [int]$PcJobs = 2, [switch]$UseColab, [string]$Res = "1280 720")
$ErrorActionPreference = "Stop"
$R = Split-Path $PSScriptRoot
# Blender comes from SFCP_BLENDER (set by pipeline.ps1 from sfcp.config.json), else blender on PATH
$B = if ($env:SFCP_BLENDER) { $env:SFCP_BLENDER } else { "blender" }
New-Item -ItemType Directory -Force $Out | Out-Null
$sl = Get-Content $Shotlist -Raw -Encoding utf8 | ConvertFrom-Json
$fps = if ($sl.fps) { [double]$sl.fps } else { 24 }
# cut ranges in frames (shot start/end are seconds in the shotlist)
$cuts = @(); $i = 0
foreach ($s in $sl.shots) {
  $fa = [int][math]::Floor([double]$s.start * $fps) + 1; $fb = [int][math]::Floor([double]$s.end * $fps)   # not $b: PowerShell names ignore case, $b is $B (blender)
  $cuts += [pscustomobject]@{ n = $i; name = "C$($i+1)"; a = $fa; b = $fb; len = $fb - $fa + 1 }; $i++
}
$cuts = $cuts | Sort-Object len -Descending          # heavy cuts first
"CUTS " + (($cuts | % { "$($_.name):$($_.a)-$($_.b)" }) -join " ")
$colabCut = $null
if ($UseColab -and $cuts.Count -gt 1) { $colabCut = $cuts[0]; $cuts = $cuts[1..($cuts.Count - 1)] }
if ($colabCut) {   # the remote job renders that cut range with the same scripts (anime look by default)
  $f = "$($colabCut.a) $($colabCut.b)"
  Start-Process -WindowStyle Hidden wsl.exe -ArgumentList @('bash', "$(wsl wslpath -a "$R\tools\colab_cgi.sh")", 'start', $Res, '16', $f, '1') `
    -RedirectStandardOutput "$Out\colab_$($colabCut.name).out" -RedirectStandardError "$Out\colab_$($colabCut.name).err" | Out-Null
  "COLAB " + $colabCut.name
}
$running = @()
foreach ($c in $cuts) {
  while (@($running | Where-Object { -not $_.HasExited }).Count -ge $PcJobs) { Start-Sleep 2 }
  $d = Join-Path $Out $c.name
  $al = @('-b', $Fx, '-P', "$R\step4_fx\anime_look.py", '--', $d, '--frames', "$($c.a)", "$($c.b)", '--res') + $Res.Split(' ')
  $p = Start-Process -WindowStyle Hidden -PassThru $B -ArgumentList $al `
         -RedirectStandardOutput "$d.log" -RedirectStandardError "$d.err"
  $p.PriorityClass = 'BelowNormal'; $running += $p; "PC " + $c.name
}
$running | ForEach-Object { $_.WaitForExit() }
# join: renumber every cut's frames into one sequence (cut order by start frame)
$all = Join-Path $Out "joined"; New-Item -ItemType Directory -Force $all | Out-Null
foreach ($c in ($cuts | Sort-Object a)) {
  Get-ChildItem (Join-Path $Out "$($c.name)\frames") -Filter *.png | ForEach-Object { Copy-Item $_.FullName (Join-Path $all $_.Name) -Force }
}
"JOINED " + (Get-ChildItem $all -Filter *.png).Count + " frames (Colab cut, if any, is added with: colab_cgi.sh get)"
& $B -b --factory-startup -P "$R\tools\frames_to_mp4_blender.py" -- $all (Join-Path $Out "joined.mp4") ([int]$fps) HIGH *> (Join-Path $Out "enc.log")
"PARALLEL_DONE " + (Join-Path $Out "joined.mp4")
