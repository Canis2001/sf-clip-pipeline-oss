# One entry point for every stage. OpenClaw (director) and people both use this.
#   powershell -ExecutionPolicy Bypass -File C:\Users\Public\cgi_recon\pipeline.ps1 <command> [options]
# commands:
#   blocking  -Shotlist <json> -Out <dir>        stage 1: build the chase in Blender from a shot list, grey preview + framing report
#   designs   -Chat "<AI Studio chat title>" -Out <dir>   stage 2: pull Nano Banana images from the AI Studio chat synced to G:
#   track     -Src <clip> -Tags <json> -Out <dir>        reference clip -> 3D motion -> Blender proxy match (prototype)
#   selftest                                         synthetic clip with known truth; must print all_match=True
param([Parameter(Position = 0)][string]$Command, [string]$Shotlist, [string]$Out, [string]$Chat, [string]$Src, [string]$Tags,
      [double]$Scale = 0.5, [switch]$NoRender, [string]$Blocking, [int]$Still, [string]$Res = "1920 1080", [int]$Samples = 128, [string]$Models, [string]$Gpu = "T4", [string]$Frames = "")
$ErrorActionPreference = "Continue"
$env:PYTHONUTF8 = "1"; $env:PYTHONIOENCODING = "utf-8"; $env:PYTHONDONTWRITEBYTECODE = "1"
$Root = $PSScriptRoot
$Blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
$Py = "C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe"   # readable by every Windows user
$env:PYTHONPATH = Join-Path $Root "pylib"
function Abs($p) { New-Item -ItemType Directory -Force $p | Out-Null; (Resolve-Path $p).Path }

switch ($Command) {
  "blocking" {
    $o = Abs $Out; $extra = @("--scale", "$Scale"); if ($NoRender) { $extra += "--no-render" }
    & $Blender -b -P "$Root\stage1_motion\scene_from_shotlist.py" -- (Resolve-Path $Shotlist).Path $o @extra *> "$o\log_blocking.txt"
    Select-String -Path "$o\log_blocking.txt" -Pattern "STAGE1_DONE|FRAMING|Error|Traceback" | ForEach-Object { $_.Line }
    if (-not $NoRender) { & $Py "$Root\tools\frames_to_review.py" "$o\preview" "$o\review" 24 *> "$o\log_review.txt"; Get-Content "$o\log_review.txt" -Tail 3 }
  }
  "designs" {
    $o = Abs $Out
    & $Py "$Root\tools\aistudio_extract.py" $Chat $o *> "$o\log_extract.txt"; Get-Content "$o\log_extract.txt" -Tail 20
  }
  "hero" {
    # stage 4: detailed ships, damage, cinematic light (Cycles). -Blocking <stage1_blocking.blend> -Out <dir> [-Still <frame>] [-Res "1920 1080"] [-Samples 128]
    $o = Abs $Out; $a = @("--res") + ($Res -split " ") + @("--samples", "$Samples")
    if ($Still) { $a += @("--still", "$Still") }
    & $Blender -b $Blocking -P "$Root\stage4_hero\hero_build.py" -- $o @a *> "$o\log_hero.txt"
    Select-String -Path "$o\log_hero.txt" -Pattern "DEVICES|HERO_|Traceback|Error:" | ForEach-Object { $_.Line }
  }
  # ---- 5-step pipeline (v2). -Out <dir>; shared: -Res "W H" -Samples N -Still F
  "models" {   # step 1: procedural ship models + standing pictures -> <Out>\models.blend
    $o = Abs $Out; & $Blender -b --factory-startup -P "$Root\step1_models\build_models.py" -- $o --samples $Samples *> "$o\log_models.txt"
    Select-String -Path "$o\log_models.txt" -Pattern "MODELS_SAVED|MODEL_SHEETS|Traceback|Error:" | ForEach-Object { $_.Line }
  }
  "merge" {    # step 3: -Blocking <stage1_blocking.blend> -Models <models.blend>
    $o = Abs $Out; $a = @("--res") + ($Res -split " ") + @("--samples", "$Samples"); if ($Still) { $a += @("--still", "$Still") } else { $a += "--save-only" }
    & $Blender -b $Blocking -P "$Root\step3_merge\merge.py" -- (Resolve-Path $Models).Path $o @a *> "$o\log_merge.txt"
    Select-String -Path "$o\log_merge.txt" -Pattern "MERGE_|Traceback|Error:" | ForEach-Object { $_.Line }
  }
  "fx" {       # step 4: -Blocking <merged.blend>
    $o = Abs $Out; $a = @("--res") + ($Res -split " ") + @("--samples", "$Samples"); if ($Still) { $a += @("--still", "$Still") }
    & $Blender -b $Blocking -P "$Root\step4_fx\effects.py" -- $o @a *> "$o\log_fx.txt"
    Select-String -Path "$o\log_fx.txt" -Pattern "FX_|Traceback|Error:" | ForEach-Object { $_.Line }
  }
  "colab" {    # steps 1-5 on a Colab GPU: -Shotlist <json> [-Gpu T4|L4|A100] ; then: wsl bash tools/colab_cgi.sh status|get|stop
    $w = wsl wslpath -a ((Resolve-Path $Shotlist).Path -replace '\\', '/')
    wsl bash "/mnt/c/Users/Public/cgi_recon/tools/colab_cgi.sh" new $Gpu; wsl bash "/mnt/c/Users/Public/cgi_recon/tools/colab_cgi.sh" send $w
    wsl bash "/mnt/c/Users/Public/cgi_recon/tools/colab_cgi.sh" start "$Res" $Samples "$Frames" 2
  }
  "open" { Start-Process $Blender -ArgumentList "`"$Blocking`"" }   # open a .blend in the Blender window for people to look at
  "track" { & powershell -ExecutionPolicy Bypass -File "$Root\run_all.ps1" -Src $Src -Tags $Tags -Out $Out }
  "selftest" { & powershell -ExecutionPolicy Bypass -File "$Root\run_all.ps1" -Synth -Out "$Root\runs\selftest" }
  default { Get-Content $PSCommandPath -TotalCount 9 }
}

