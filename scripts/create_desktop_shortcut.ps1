$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$pythonw = Join-Path $projectRoot '.venv\Scripts\pythonw.exe'
$launcher = Join-Path $projectRoot 'scripts\launch_studio_silent.pyw'
$icon = Join-Path $projectRoot 'assets\podx.ico'
$desktop = [Environment]::GetFolderPath('Desktop')

foreach ($file in @($pythonw, $launcher, $icon)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Required PodX file is missing: $file"
    }
}
if (-not (Test-Path -LiteralPath $desktop -PathType Container)) {
    throw "Desktop folder is missing: $desktop"
}

$shortcutPath = Join-Path $desktop 'PodX Studio.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = '"' + $launcher + '"'
$shortcut.WorkingDirectory = $projectRoot
$shortcut.IconLocation = "$icon,0"
$shortcut.Description = 'Open PodX Studio without a terminal window'
$shortcut.Save()

Write-Output "Created $shortcutPath"
