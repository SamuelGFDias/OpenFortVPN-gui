# Instala o botão da VPN no Windows.
#
# Uso:  powershell -ExecutionPolicy Bypass -File windows\install.ps1 [-OpenConnectDir <pasta>] [-IniciarComWindows]
#
# Normalmente é chamado pelo instalador de uma linha (install-windows.ps1 da release). Para
# instalar à mão, extraia o openconnect-*-win64.zip da release na pasta "openconnect" do projeto.
#
# Como usuário comum: cria o ambiente Python, cadastra perfil/senha e cria os atalhos.
# Com uma única confirmação de administrador (UAC): copia o OpenConnect e o componente
# elevado para "Program Files" e registra a tarefa agendada que cria o túnel.
# Para desfazer: windows\uninstall.ps1
param(
    [string]$OpenConnectDir = (Join-Path (Split-Path $PSScriptRoot -Parent) 'openconnect'),
    [switch]$IniciarComWindows,
    [switch]$FaseAdmin,
    [string]$DadosAdmin
)

$ErrorActionPreference = 'Stop'
$AppName = 'OpenFortVPN-gui'
$TaskName = 'OpenFortVPN-gui'
$repo = Split-Path $PSScriptRoot -Parent
$manifest = Join-Path $PSScriptRoot 'openconnect-v9.21.sha256'
$installDir = Join-Path $env:ProgramFiles $AppName
$dataDir = Join-Path $env:ProgramData $AppName

function Read-Manifest {
    foreach ($line in Get-Content $manifest) {
        if ($line -match '^([0-9a-f]{64})\s+(\S+)$') {
            [pscustomobject]@{ Hash = $Matches[1]; Name = $Matches[2] }
        }
    }
}

function Test-OpenConnectFiles([string]$Directory) {
    foreach ($file in Read-Manifest) {
        $path = Join-Path $Directory $file.Name
        if (-not (Test-Path -LiteralPath $path)) { throw "Arquivo do OpenConnect ausente: $path" }
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $file.Hash) {
            throw "Arquivo do OpenConnect diferente do esperado (v9.21 oficial): $path"
        }
    }
}

# O vpnc-script roda comandos com "cmd /C", que executa o AutoRun do registro do usuário
# mesmo quando elevado. "/D" desliga isso.
function Disable-CmdAutoRun([string]$Script) {
    $content = [IO.File]::ReadAllText($Script)
    $patched = $content.Replace('comspec + " /C \""', 'comspec + " /D /C \""')
    if (([regex]::Matches($patched, [regex]::Escape('comspec + " /D /C \""'))).Count -ne 2) {
        throw 'vpnc-script-win.js diferente do esperado; instalação interrompida.'
    }
    [IO.File]::WriteAllText($Script, $patched, (New-Object Text.UTF8Encoding($false)))
}

function Assert-PlainItem([string]$Path) {
    if ((Test-Path -LiteralPath $Path) -and
        ((Get-Item -LiteralPath $Path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "$Path é um atalho/junção; remova-o antes de instalar."
    }
}

function Install-AdminPart {
    $data = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($DadosAdmin)) | ConvertFrom-Json
    $current = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    if ($current -ne $data.user) {
        throw "A confirmação de administrador usou outra conta ($current). Entre como administrador na conta $($data.user)."
    }

    $running = Get-Process openconnect -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -and $_.Path.StartsWith($installDir, [StringComparison]::OrdinalIgnoreCase) }
    if ($running) { throw 'Desconecte a VPN antes de reinstalar.' }

    # Program Files: só administradores gravam.
    $target = Join-Path $installDir 'openconnect'
    New-Item -ItemType Directory -Force $target | Out-Null
    foreach ($file in Read-Manifest) {
        Copy-Item -LiteralPath (Join-Path $data.openconnectDir $file.Name) -Destination $target -Force
    }
    # Confere as cópias já protegidas, não os originais (que o usuário pode alterar).
    Test-OpenConnectFiles $target
    Disable-CmdAutoRun (Join-Path $target 'vpnc-script-win.js')
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'vpn-helper.ps1') -Destination $installDir -Force
    $json = ConvertTo-Json $data.servers -Compress
    [IO.File]::WriteAllText((Join-Path $installDir 'servers.json'), $json, (New-Object Text.UTF8Encoding($false)))

    # ProgramData permite que usuários criem arquivos: restringir a leitura para eles.
    Assert-PlainItem $dataDir
    New-Item -ItemType Directory -Force $dataDir | Out-Null
    $acl = New-Object Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true, $false)
    $acl.SetOwner((New-Object Security.Principal.SecurityIdentifier 'S-1-5-32-544'))
    $rights = @{ 'S-1-5-18' = 'FullControl'; 'S-1-5-32-544' = 'FullControl'; 'S-1-5-32-545' = 'ReadAndExecute' }
    foreach ($sid in $rights.Keys) {
        $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule(
            (New-Object Security.Principal.SecurityIdentifier $sid),
            $rights[$sid], 'ContainerInherit,ObjectInherit', 'None', 'Allow')))
    }
    Set-Acl -LiteralPath $dataDir -AclObject $acl
    foreach ($name in 'status.json', 'status.json.tmp', 'openconnect.log', 'helper.log') {
        $path = Join-Path $dataDir $name
        Assert-PlainItem $path
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
    }

    $powershell = Join-Path ([Environment]::SystemDirectory) 'WindowsPowerShell\v1.0\powershell.exe'
    $helper = Join-Path $installDir 'vpn-helper.ps1'
    $action = New-ScheduledTaskAction -Execute $powershell `
        -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$helper`""
    $principal = New-ScheduledTaskPrincipal -UserId $data.user -LogonType Interactive -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $TaskName -Action $action -Principal $principal -Settings $settings `
        -Description 'Cria o tunel da VPN a pedido do openfortivpn-gui (sem gatilhos).' -Force | Out-Null
}

function Find-Python {
    # Ordem numérica: como texto, "Python39" viria antes de "Python313".
    $candidates = @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object { [int]($_.Directory.Name -replace '\D', '') } -Descending | ForEach-Object FullName)
    $candidates += @(Get-ChildItem "$env:ProgramFiles\Python3*\python.exe" -ErrorAction SilentlyContinue |
        ForEach-Object FullName)
    if ($candidates.Count -eq 0) {
        throw 'Python 3 não encontrado. Instale com: winget install Python.Python.3.13 --scope user'
    }
    return $candidates[0]
}

function New-Shortcut([string]$Path, [string]$Pythonw) {
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($Path)
    $shortcut.TargetPath = $Pythonw
    $shortcut.Arguments = "`"$(Join-Path $repo 'openfortivpn-gui')`""
    $shortcut.WorkingDirectory = $repo
    $shortcut.Description = 'Conectar na VPN'
    $shortcut.Save()
}

if ($FaseAdmin) {
    try {
        Install-AdminPart
    } catch {
        Write-Host "ERRO: $_" -ForegroundColor Red
        Read-Host 'Pressione Enter para fechar' | Out-Null
        exit 1
    }
    exit 0
}

Write-Host '1/4 Conferindo o OpenConnect...'
if (-not (Test-Path -LiteralPath $OpenConnectDir)) {
    throw "OpenConnect não encontrado em $OpenConnectDir. Baixe o openconnect-*-win64.zip da release e extraia nessa pasta (ou use -OpenConnectDir)."
}
$OpenConnectDir = (Resolve-Path -LiteralPath $OpenConnectDir).Path
Test-OpenConnectFiles $OpenConnectDir

Write-Host '2/4 Preparando o ambiente Python...'
$venv = Join-Path $repo '.venv'
$python = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $python)) {
    & (Find-Python) -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao criar o ambiente Python.' }
}
& $python -m pip install --quiet --disable-pip-version-check -r (Join-Path $repo 'requirements\windows.txt')
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências.' }

Write-Host '3/4 Cadastrando perfil, certificado e senha...'
$serversFile = [IO.Path]::GetTempFileName()
try {
    & $python (Join-Path $PSScriptRoot 'setup_profiles.py') --output $serversFile
    if ($LASTEXITCODE -ne 0) { throw 'Cadastro não concluído; nada foi instalado como administrador.' }
    $servers = Get-Content -Raw $serversFile | ConvertFrom-Json
} finally {
    Remove-Item -LiteralPath $serversFile -Force -ErrorAction SilentlyContinue
}

Write-Host '4/4 Instalando o componente elevado (confirme o aviso de administrador)...'
$data = @{
    user           = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    openconnectDir = $OpenConnectDir
    servers        = $servers
}
$encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes((ConvertTo-Json $data -Compress)))
$admin = Start-Process powershell.exe -Verb RunAs -Wait -PassThru -ArgumentList @(
    '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-FaseAdmin', '-DadosAdmin', $encoded)
if ($admin.ExitCode -ne 0) { throw 'A instalação como administrador falhou.' }

$pythonw = Join-Path $venv 'Scripts\pythonw.exe'
New-Shortcut (Join-Path ([Environment]::GetFolderPath('Programs')) "$AppName.lnk") $pythonw
if ($IniciarComWindows) {
    New-Shortcut (Join-Path ([Environment]::GetFolderPath('Startup')) "$AppName.lnk") $pythonw
}
Start-Process $pythonw -ArgumentList "`"$(Join-Path $repo 'openfortivpn-gui')`"" -WorkingDirectory $repo

Write-Host ''
Write-Host 'Pronto. O ícone da VPN está perto do relógio (talvez dentro da setinha ^).' -ForegroundColor Green
Write-Host 'Um clique conecta; outro clique desconecta.'
