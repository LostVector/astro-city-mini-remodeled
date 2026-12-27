param([Parameter(Mandatory)][string]$Output)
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
           'run-kit-arm.py', 'archive-maintenance-dump.py')
$data = foreach ($name in $files) { '--add-data'; "$root/$name;." }
$env:PYTHONHASHSEED = '0'
$env:SOURCE_DATE_EPOCH = '1798358400'
$options = @('--noconfirm', '--onedir', '--name', 'AstroCityMiniSetup',
    '--distpath', "$outputPath/release", '--workpath', "$outputPath/work", '--specpath', $outputPath,
    '--paths', $root, '--paths', "$root/..", '--hidden-import', 'prepare_kit_inputs')
python -m PyInstaller @options @data "$root/wizard.py"
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
