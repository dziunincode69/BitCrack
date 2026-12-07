param(
    [string]$BuildDirectory = 'build',
    [string]$Architecture = '89',
    [switch]$DisableCudaLto,
    [switch]$Benchmarks
)
$ErrorActionPreference = 'Stop'
$locator = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
$vsPath = & $locator -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) { throw 'Visual Studio C++ build tools were not found.' }
Import-Module (Join-Path $vsPath 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll')
Enter-VsDevShell -VsInstallPath $vsPath -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64' | Out-Null

$buildPath = Join-Path $PSScriptRoot $BuildDirectory
$lto = if ($DisableCudaLto) { 'OFF' } else { 'ON' }
cmake -S $PSScriptRoot -B $buildPath -G Ninja "-DCMAKE_BUILD_TYPE=Release" "-DCMAKE_CUDA_ARCHITECTURES=$Architecture" "-DBITCRACK_CUDA_LTO=$lto"
if ($LASTEXITCODE -ne 0) { throw 'CMake configuration failed.' }
$targets = @('cuBitCrack')
if ($Benchmarks) { $targets += 'cudaBenchmark' }
cmake --build $buildPath --target $targets --parallel 6
if ($LASTEXITCODE -ne 0) { throw 'BitCrack build failed.' }
