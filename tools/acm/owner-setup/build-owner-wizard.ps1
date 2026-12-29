param(
    [Parameter(Mandatory)][string]$Output,
    [Parameter(Mandatory)][string]$ArmAssets,
    [Parameter(Mandatory)][string]$DriverAssets,
    [Parameter(Mandatory)][string]$GameplayCards
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$expected = '6.12.0'
$version = python -m PyInstaller --version
if ($LASTEXITCODE -ne 0 -or $version -ne $expected) {
    throw "Build with Python 3.12 and PyInstaller $expected."
}
$outputPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
if (Test-Path -LiteralPath $outputPath) { throw 'Select a new output path.' }
$files = @('rom-manifest.json', 'windows-stick.ps1', 'prepare-kit-ram-test.py',
           'run-kit-arm.py', 'menu-art-placeholders.json', 'menu-art-screenshot-pins.json', 'archive-maintenance-dump.py', 'build-kit-nandargs-memboot.py',
           'build-maintenance-ramdisk.py', 'maintenance-init.sh', 'maintenance-job.sh',
           'maintenance-progress.sh', 'device-adapter.sh', 'installer-init.sh')
$data = foreach ($name in $files) { '--add-data'; "$root/$name;." }
$data += @('--add-data', "$root/../usb-boot/stock/make-art.py;menu-art")
foreach ($name in @('NotoSansSC-Bold.ttf', 'OFL-NotoSansCJK.txt')) {
    $data += @('--add-data', "$root/../../../assets/fonts/$name;menu-art")
}
$cards = (Resolve-Path -LiteralPath $GameplayCards).Path
$cardPins = Get-Content -LiteralPath "$root/menu-art-screenshot-pins.json" -Raw | ConvertFrom-Json
foreach ($entry in $cardPins.PSObject.Properties) {
    $file = Join-Path $cards $entry.Name
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.Value) {
        throw "Approved screenshot failed verification: $($entry.Name)"
    }
    $data += @('--add-data', "$file;gameplay-cards")
}
$assets = (Resolve-Path -LiteralPath $ArmAssets).Path
foreach ($name in @('busybox', 'bootstatus-production', 'bootstatus-maintenance', 'usb-poll-delay')) {
    $data += @('--add-data', "$assets/$name;owner-assets")
}
$data += @('--add-data', "$root/../release/r1b/init-release;owner-assets")
if (Test-Path -LiteralPath "$assets/bootstatus-owner") {
    $data += @('--add-data', "$assets/bootstatus-owner;owner-assets")
}
$sources = @{
    'busybox_1.35.0.orig.tar.bz2' = 'faeeb244c35a348a334f4a59e44626ee870fb07b6884d68c10ae8bc19f83a694'
    'busybox_1.35.0-4+deb12u1.debian.tar.xz' = '1cacbe095ef4880ea7879933c8e3c5075d1527cd6fbcb626a9b41e5daefd1a46'
    'busybox_1.35.0-4+deb12u1.dsc' = '9c01fe128b0eeded371c70e37d474fdb5055f71b5d0a778db44c6b0c62d3a7fa'
    'NOTICE' = '336d995e819d3a7a3fdbf3f5041c07094f75ee849acb3bb742b7503d45786329'
}
foreach ($name in ($sources.Keys | Sort-Object)) {
    $file = "$assets/busybox-source/$name"
    if ((Get-FileHash -LiteralPath $file).Hash -ne $sources[$name]) {
        throw "BusyBox corresponding source failed verification: $name"
    }
    $data += @('--add-data', "$file;licenses/busybox-source")
}
$data += @('--add-data', "$root/Inter-OFL.txt;licenses", '--add-data', "$root/../generate-tgp.py;.")
$driver = (Resolve-Path -LiteralPath $DriverAssets).Path
$driverPins = @{
    'wdi-simple.exe' = '7d129f9efefc97e3d703ade9c34885a7aa878c3c5833da7094f77042cfea62d5'
    'libwdi-v1.5.1.tar.gz' = 'f6aa3b2af7fe35c81be713072058c9c0b5601e275b9d415a05962faacd35c21f'
}
foreach ($name in $driverPins.Keys) {
    if ((Get-FileHash -LiteralPath "$driver/$name").Hash -ne $driverPins[$name]) {
        throw "Driver source or binary failed verification: $name"
    }
}
$data += @('--add-data', "$driver/wdi-simple.exe;driver")
foreach ($name in @('libwdi-v1.5.1.tar.gz', 'COPYING', 'COPYING-LGPL')) {
    $data += @('--add-data', "$driver/$name;licenses/libwdi")
}
foreach ($name in @('libwdi-inbox-winusb.patch', 'build-libwdi.sh')) {
    $data += @('--add-data', "$root/$name;licenses/libwdi")
}
$env:PYTHONHASHSEED = '0'
$env:SOURCE_DATE_EPOCH = '1798358400'
$options = @('--noconfirm', '--onedir', '--name', 'AstroCityMiniSetup',
    '--distpath', "$outputPath/release", '--workpath', "$outputPath/work", '--specpath', $outputPath,
    '--paths', $root, '--paths', "$root/..", '--hidden-import', 'prepare_kit_inputs')
python -m PyInstaller @options @data "$root/wizard.py"
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
