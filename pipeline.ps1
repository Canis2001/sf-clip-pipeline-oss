# One entry point for every stage. OpenClaw (director) and people both use this.
#   powershell -ExecutionPolicy Bypass -File <repo>\pipeline.ps1 <command> [options]
# paths/tools come from sfcp.config.json (copy sfcp.config.example.json) or env vars; nothing here is machine-specific.
# commands:
#   blocking  -Shotlist <json> -Out <dir>        stage 1: build the chase in Blender from a shot list, grey preview + framing report
#   designs   -Chat "<AI Studio chat title>" -Out <dir>   stage 2: pull Nano Banana images from an AI Studio chat synced by Google Drive for desktop
#   track     -Src <clip> -Tags <json> -Out <dir>        reference clip -> 3D motion -> Blender proxy match (prototype)
#   selftest                                         synthetic clip with known truth; must print all_match=True
#   validate  -Shotlist <json>                       check a shot list against schemas/shotlist.schema.json (no Blender needed)
#   harness   plan|decompose|run|merge|status <run_dir> ...   prompt -> clip.json -> jobs -> PC GPU / Colab / OpenClaw -> edit (docs/HARNESS.md)
#   models|merge|fx|hero|colab|open                  see the comments next to each command below
param([Parameter(Position = 0)][string]$Command, [string]$Shotlist, [string]$Out, [string]$Chat, [string]$Src, [string]$Tags,
      [double]$Scale = 0.5, [switch]$NoRender, [string]$Blocking, [int]$Still, [string]$Res = "1920 1080", [int]$Samples = 128, [string]$Models, [string]$Gpu = "", [string]$Frames = "",
      [Parameter(ValueFromRemainingArguments)][string[]]$Rest)
$ErrorActionPreference = "Continue"
$env:PYTHONUTF8 = "1"; $env:PYTHONIOENCODING = "utf-8"; $env:PYTHONDONTWRITEBYTECODE = "1"
$Root = $PSScriptRoot
# ---- configuration: env var > sfcp.config.json > auto-detect
$Cfg = @{}; $CfgFile = Join-Path $Root "sfcp.config.json"
if (Test-Path $CfgFile) { (Get-Content $CfgFile -Raw -Encoding UTF8 | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $Cfg[$_.Name] = $_.Value } }
function Conf($envName, $key, $default) {
  $v = [Environment]::GetEnvironmentVariable($envName); if ($v) { return $v }
  if ($Cfg[$key]) { return $Cfg[$key] }; return $default }
function Find-Blender {
  $c = Get-Command blender -ErrorAction SilentlyContinue; if ($c) { return $c.Source }
  $d = Get-ChildItem "$env:ProgramFiles\Blender Foundation\Blender *\blender.exe" -ErrorAction SilentlyContinue | Sort-Object FullName | Select-Object -Last 1
  if ($d) { return $d.FullName }; return "blender" }
$Blender = Conf "SFCP_BLENDER" "blender" (Find-Blender)
$bundled = Get-ChildItem (Join-Path (Split-Path $Blender) "*\python\bin\python.exe") -ErrorAction SilentlyContinue | Select-Object -First 1
$Py = Conf "SFCP_PYTHON" "python" $(if ($bundled) { $bundled.FullName } else { "python" })   # Blender's Python is readable by every OS user
$PyLib = Conf "SFCP_PYLIB" "pylib" "pylib"; if (-not [IO.Path]::IsPathRooted($PyLib)) { $PyLib = Join-Path $Root $PyLib }
$env:PYTHONPATH = $PyLib; $env:SFCP_BLENDER = $Blender; $env:SFCP_PYTHON = $Py; $env:SFCP_ROOT = $Root
$env:COLAB_CLI = Conf "COLAB_CLI" "colab_cli" "colab"; $env:COLAB_SESSION = Conf "COLAB_SESSION" "colab_session" "cgi"
$env:AISTUDIO_DRIVE_DIR = Conf "AISTUDIO_DRIVE_DIR" "aistudio_drive_dir" ""
if ($Gpu -eq "") { $Gpu = Conf "COLAB_GPU" "colab_gpu" "L4" }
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
  "colab" {    # steps 1-5 on a Colab GPU: -Shotlist <json> [-Gpu T4|L4|A100] ; then: pipeline.ps1 colab-status | wsl bash tools/colab_cgi.sh get|stop
    $sh = wsl wslpath -a ((Join-Path $Root "tools\colab_cgi.sh") -replace '\\', '/'); $w = wsl wslpath -a ((Resolve-Path $Shotlist).Path -replace '\\', '/')
    $we = "COLAB_CLI=$($env:COLAB_CLI) COLAB_SESSION=$($env:COLAB_SESSION)"
    wsl bash -c "$we bash '$sh' new $Gpu"; wsl bash -c "$we bash '$sh' send '$w'"
    wsl bash -c "$we bash '$sh' start '$Res' $Samples '$Frames' 2"
  }
  "colab-status" { $sh = wsl wslpath -a ((Join-Path $Root "tools\colab_cgi.sh") -replace '\\', '/'); wsl bash -c "COLAB_CLI=$($env:COLAB_CLI) COLAB_SESSION=$($env:COLAB_SESSION) bash '$sh' status" }
  "harness" { Push-Location $Root; try { & $Py -m harness @Rest } finally { Pop-Location } }
  "validate" { & $Py "$Root\tools\validate_shotlist.py" (Resolve-Path $Shotlist).Path }
  "open" { Start-Process $Blender -ArgumentList "`"$Blocking`"" }   # open a .blend in the Blender window for people to look at
  "track" { & powershell -ExecutionPolicy Bypass -File "$Root\experimental\track\run_all.ps1" -Src (Resolve-Path $Src).Path -Tags (Resolve-Path $Tags).Path -Out (Abs $Out) }
  "selftest" { & powershell -ExecutionPolicy Bypass -File "$Root\experimental\track\run_all.ps1" -Synth -Out "$Root\runs\selftest" }
  default { Get-Content $PSCommandPath -TotalCount 12 }
}

