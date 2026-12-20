[CmdletBinding()]
param(
    [ValidateSet('Build', 'Preflight', 'AppSmoke')]
    [string] $Mode = 'Preflight',
    [string] $Gradle = 'gradle'
)
$ErrorActionPreference = 'Stop'

if ($Mode -eq 'Build') {
    $project = Join-Path $PSScriptRoot '..\..\android-app'
    & $Gradle -p $project --no-daemon :app:assembleDebug :app:assembleDebugAndroidTest
    exit $LASTEXITCODE
}

$lab = 'C:\PixelLab'
$python = Join-Path $lab 'Python\python.exe'
$script = Join-Path $lab 'pixel_test.py'
$configName = 'config.json'
$testMode = 'preflight'
if ($Mode -eq 'AppSmoke') {
    $configName = 'config.app.json'
    $testMode = 'app-smoke'
}
$config = Join-Path $lab $configName
foreach ($path in @($python, $script, $config)) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) {
        Write-Error "Missing Pixel Lab prerequisite: $path"
    }
}
& $python -I -B $script --config $config --mode $testMode
exit $LASTEXITCODE
