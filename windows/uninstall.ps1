# Remove o que windows\install.ps1 instalou. Os perfis e o histórico são mantidos.
#
# Uso:  powershell -ExecutionPolicy Bypass -File windows\uninstall.ps1
param([switch]$FaseAdmin)

$ErrorActionPreference = 'Stop'
$AppName = 'OpenFortVPN-gui'
$repo = Split-Path $PSScriptRoot -Parent
$installDir = Join-Path $env:ProgramFiles $AppName
$dataDir = Join-Path $env:ProgramData $AppName

if ($FaseAdmin) {
    try {
        $running = Get-Process openconnect -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -and $_.Path.StartsWith($installDir, [StringComparison]::OrdinalIgnoreCase) }
        if ($running) { throw 'Desconecte a VPN antes de desinstalar.' }
        if (Get-ScheduledTask -TaskName $AppName -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $AppName -Confirm:$false
        }
        foreach ($path in $installDir, $dataDir) {
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force }
        }
    } catch {
        Write-Host "ERRO: $_" -ForegroundColor Red
        Read-Host 'Pressione Enter para fechar' | Out-Null
        exit 1
    }
    exit 0
}

$admin = Start-Process powershell.exe -Verb RunAs -Wait -PassThru -ArgumentList @(
    '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-FaseAdmin')
if ($admin.ExitCode -ne 0) { throw 'A remoção como administrador falhou.' }

# Fecha o ícone de bandeja deste projeto, se estiver aberto.
$entry = Join-Path $repo 'openfortivpn-gui'
Get-CimInstance Win32_Process -Filter "Name = 'pythonw.exe'" |
    Where-Object { $_.CommandLine -and $_.CommandLine.Contains($entry) } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

$python = Join-Path $repo '.venv\Scripts\python.exe'
if (Test-Path $python) { & $python (Join-Path $PSScriptRoot 'setup_profiles.py') --remover-senhas }

foreach ($folder in 'Programs', 'Startup') {
    $shortcut = Join-Path ([Environment]::GetFolderPath($folder)) "$AppName.lnk"
    if (Test-Path -LiteralPath $shortcut) { Remove-Item -LiteralPath $shortcut -Force }
}
Write-Host "Removido. Os perfis (~/.config/openfortivpn-gui) e a pasta do app ($repo) continuam no lugar; apague-os se quiser." -ForegroundColor Green
