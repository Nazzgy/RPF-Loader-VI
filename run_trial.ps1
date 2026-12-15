# Run from a separate prepared Gimzzy folder. All settings apply to this process tree only.
param(
    [Parameter(Mandatory)][string]$Runner,
    [Parameter(Mandatory)][string]$Game,
    [Parameter(Mandatory)][string]$Overlay,
    [switch]$Spawn,
    [switch]$CheckOnly
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $Runner).Path
$bin=Join-Path $root 'bin'
$gameRoot=(Resolve-Path -LiteralPath $Game).Path
$patch=(Resolve-Path -LiteralPath $Overlay).Path
if ($root -eq $gameRoot -or $root.StartsWith("$gameRoot\",[StringComparison]::OrdinalIgnoreCase) -or
    $patch -eq $gameRoot -or $patch.StartsWith("$gameRoot\",[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Keep runner and working data outside the game'
}
if (!$CheckOnly -and (Get-Process -Name larp -ErrorAction SilentlyContinue)) { throw 'Another session is already running' }
$exe=Get-Item -LiteralPath "$bin\larp.exe"
$title=Get-Item -LiteralPath "$gameRoot\game_scarlett_master.exe"
foreach ($path in 'vise_core.dll','ViceHook.dll','plugins\vise-vfs.asi','plugins\Kerosene.asi',
                  'plugins\RpfLoaderVI.asi','plugins\RpfLoaderVI\btvipic.rpf','btvi-runtime.json') {
    if (!(Test-Path -LiteralPath (Join-Path $bin $path) -PathType Leaf)) { throw "Missing $path" }
}
$manifest=Get-Content -LiteralPath "$bin\btvi-runtime.json" -Raw | ConvertFrom-Json
foreach ($leaf in 'btvipic.zft','btvipic_hi.zft','btvipic_mid.zft','btvipic_handlinginfo.zmt','btvipic_hullinfo.zmt','btvipic_vehicleinfostr.zmt') {
    $file="mods/stream/btvipic/addon/$leaf"
    if (!$manifest.sha256.$file -or (Get-FileHash -LiteralPath (Join-Path $bin $file)).Hash -ne $manifest.sha256.$file) { throw "Verify $file" }
}
if (@(Get-ChildItem -LiteralPath $patch -File -Filter '*.bin').Count -ne 22) { throw 'Expected the complete metadata overlay' }
if ($Spawn -and !(Test-Path -LiteralPath "$bin\plugins\BTviCloneCheck.asi")) { throw 'Missing Kerosene test addon' }
if ($CheckOnly) { Write-Output 'Runner layout, six stream hashes and overlay count verified';return }
$env:LARP_FILE_PATCH_DIR=$patch
$env:LARP_FILE_PATCH_LOG='1'
$env:LARP_CACHE_DIR="$root\cache"
$env:LARP_DATA_DIR="$root\profile"
$env:LARP_MNK_BINDINGS="$bin\bindings.ini"
$env:LARP_DLSS_PATH="$bin\dlss"
$env:LARP_FSR_PATH="$bin\fsr"
$env:APPDATA="$root\appdata"
$env:LOCALAPPDATA="$root\local"
$env:BTVI_TRIAL=if($Spawn){'1'}else{'probe'}
$env:BTVI_DONOR_CONTROL='0'
$env:BTVI_PHOTO='0'
$env:BTVI_STREAM_TEST='1'
$env:LARP_INPUT_SCRIPT=$null
$env:LARP_CAPTURE=$null
$log=Join-Path $root ("btvi-"+(Get-Date -Format 'yyyyMMdd-HHmmss'))
Start-Process -FilePath $exe.FullName -WorkingDirectory $root -WindowStyle Hidden -PassThru -ArgumentList @(
    'run',('"'+$title.FullName+'"'),'--execute','--console','series-s','--','-skipToIIS'
) -RedirectStandardOutput "$log.log" -RedirectStandardError "$log.err.log"
