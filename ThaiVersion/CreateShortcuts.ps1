$ErrorActionPreference = "Stop"

try {
    $ProgramDirectory = [System.IO.Path]::GetFullPath($PSScriptRoot)
    $IconPath = Join-Path $ProgramDirectory "icon.ico"
    $RunPath = Join-Path $ProgramDirectory "run.bat"
    $EntryPointPath = Join-Path $ProgramDirectory "Main.py"

    if (-not (Test-Path -LiteralPath $IconPath -PathType Leaf)) {
        $ParentIconPath = Join-Path (Split-Path -Parent $ProgramDirectory) "icon.ico"
        if (Test-Path -LiteralPath $ParentIconPath -PathType Leaf) {
            $IconPath = $ParentIconPath
        }
    }

    foreach ($Path in @($IconPath, $RunPath, $EntryPointPath)) {
        if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
            throw "Required program file was not found: $Path"
        }
    }

    $DesktopPath = [Environment]::GetFolderPath("Desktop")
    if ([string]::IsNullOrWhiteSpace($DesktopPath) -or
        -not (Test-Path -LiteralPath $DesktopPath -PathType Container)) {
        throw "The current user's Desktop folder could not be found."
    }

    $ShortcutPath = Join-Path $DesktopPath "Cer3erusCompressVideo.lnk"
    $ShortcutShell = New-Object -ComObject WScript.Shell
    $Shortcut = $ShortcutShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $RunPath
    $Shortcut.Arguments = '"%1"'
    $Shortcut.WorkingDirectory = $ProgramDirectory
    $Shortcut.IconLocation = "{0},0" -f $IconPath
    $Shortcut.Description = "Drag video files here to compress them."
    $Shortcut.Save()
    Write-Host "Created shortcut: $ShortcutPath"
} catch {
    Write-Host "Shortcut creation failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

exit 0
