# Optional source build. No installer, no game folder and no launcher modifications.
param([string]$Generator = 'Visual Studio 18 2026')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$source = 'build/vise-src'
$out = 'build/vise-out'
$tag = 'v0.6.0'
$commit = 'e3be05ee3bf494edc08623b4a35f9392225013b2'
if (!(Test-Path -LiteralPath $source)) {
    git clone --depth 1 --branch $tag https://github.com/letilav0/VISE.git $source
    if ($LASTEXITCODE) { throw 'VISE checkout failed' }
}
if ((git -C $source rev-parse HEAD) -ne $commit -or (git -C $source status --porcelain)) {
    throw 'Expected a clean, pinned VISE source tree'
}
cmake -S $source -B $out -G $Generator -A x64 -DVISE_BUILD_PLUGINS=ON -DVISE_BUILD_ADAPTERS=ON -DVISE_BUILD_CORE=ON -DVISE_BUILD_MENU_PLUGIN=OFF -DVISE_BUILD_MNK_PLUGIN=OFF -DVISE_ENABLE_IMGUI_OVERLAY=ON -DVISE_BUILD_VFS_PLUGIN=ON -DBUILD_TESTING=ON
if ($LASTEXITCODE) { throw 'CMake configure failed' }
cmake --build $out --config Release --parallel 6 --target vise_core_dll vise_adapter_xinput1_4 vise_compat_vicehook vise_vfs_asi vise_vfs_tests
if ($LASTEXITCODE) { throw 'VISE build failed' }
& "$out/plugins/vise-vfs/Release/vise_vfs_tests.exe"
if ($LASTEXITCODE) { throw 'VISE VFS tests failed' }
Write-Output "VISE $tag built from $commit. Use stage_runtime.py to prepare a new private runner folder."
