# Componente elevado do openfortivpn-gui no Windows (tarefa agendada "OpenFortVPN-gui").
#
# Roda a partir de "Program Files", gravavel so por administrador. Trata o pedido do
# usuario como entrada nao confiavel: o servidor precisa estar em servers.json (gravado
# pelo instalador) e o pin do certificado vem de la, nunca do pedido.
#
# Mantenha este arquivo em ASCII (o Windows PowerShell 5.1 le arquivos sem BOM como ANSI).
# Os parametros existem para teste sem elevacao; a tarefa agendada nao passa nenhum.
param(
    [string]$InstallDir = $PSScriptRoot,
    [string]$DataDir = (Join-Path ([Environment]::GetFolderPath('CommonApplicationData')) 'OpenFortVPN-gui'),
    [string]$RequestDir = (Join-Path ([Environment]::GetFolderPath('UserProfile')) '.cache\openfortivpn-gui')
)

# Antes de qualquer cmdlet: nao carregar modulos de pastas gravaveis pelo usuario.
$env:PSModulePath = [Environment]::SystemDirectory + '\WindowsPowerShell\v1.0\Modules'
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2

$AdapterName = 'OpenFortVPN'
$StopTimeoutSeconds = 20
$statusPath = Join-Path $DataDir 'status.json'
$logPath = Join-Path $DataDir 'openconnect.log'
$requestPath = Join-Path $RequestDir 'request.json'
$stopPath = Join-Path $RequestDir 'stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)

function Write-Status([hashtable]$Status) {
    $temp = "$statusPath.tmp"
    [IO.File]::WriteAllText($temp, (ConvertTo-Json $Status -Compress), $utf8)
    for ($attempt = 1; ; $attempt++) {
        try {
            if ([IO.File]::Exists($statusPath)) { [IO.File]::Replace($temp, $statusPath, [NullString]::Value) }
            else { [IO.File]::Move($temp, $statusPath) }
            return
        } catch {
            if ($attempt -ge 20) { throw }
            Start-Sleep -Milliseconds 100
        }
    }
}

# P/Invoke gerado em memoria: Add-Type compilaria em %TEMP%, gravavel pelo usuario.
function New-ConsoleApi {
    $assembly = [AppDomain]::CurrentDomain.DefineDynamicAssembly(
        (New-Object Reflection.AssemblyName 'OfvConsole'), [Reflection.Emit.AssemblyBuilderAccess]::Run)
    $type = $assembly.DefineDynamicModule('OfvConsole').DefineType('OfvNative', 'Public,Class')
    $signatures = @{
        SetConsoleCtrlHandler    = [Type[]]@([IntPtr], [bool])
        GenerateConsoleCtrlEvent = [Type[]]@([uint32], [uint32])
    }
    foreach ($name in $signatures.Keys) {
        $method = $type.DefinePInvokeMethod($name, 'kernel32.dll', 'Public,Static,PinvokeImpl',
            [Reflection.CallingConventions]::Standard, [bool], $signatures[$name],
            [Runtime.InteropServices.CallingConvention]::Winapi, [Runtime.InteropServices.CharSet]::Auto)
        $method.SetImplementationFlags('PreserveSig')
    }
    return $type.CreateType()
}

function Read-Request {
    $info = New-Object IO.FileInfo $requestPath
    if (-not $info.Exists -or $info.Length -gt 20000) { return $null }
    $request = [IO.File]::ReadAllText($requestPath) | ConvertFrom-Json
    if ([string]$request.id -notmatch '^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$') { return $null }
    return $request
}

$id = ''
$process = $null
$log = $null
try {
    $request = Read-Request
    if ($null -eq $request) { exit 2 }
    $id = [string]$request.id
    $server = [string]$request.server
    $cookie = [string]$request.cookie
    Write-Status @{ id = $id; state = 'starting' }

    if ($server -cnotmatch '\A[A-Za-z0-9.-]{1,253}:[0-9]{1,5}\z' -or
        $cookie -cnotmatch '\ASVPNCOOKIE=[!-~]{1,8192}\z') {
        Write-Status @{ id = $id; state = 'error'; error = 'invalid_request' }
        exit 2
    }
    $servers = [IO.File]::ReadAllText((Join-Path $InstallDir 'servers.json')) | ConvertFrom-Json
    $entry = $servers.PSObject.Properties[$server]
    if ($null -eq $entry -or [string]$entry.Value -cnotmatch '\Apin-sha256:[A-Za-z0-9+/]{43}=\z') {
        Write-Status @{ id = $id; state = 'error'; error = 'unknown_server' }
        exit 2
    }
    $pin = [string]$entry.Value

    $openconnectDir = Join-Path $InstallDir 'openconnect'
    $openconnect = Join-Path $openconnectDir 'openconnect.exe'
    if (-not [IO.File]::Exists($openconnect)) {
        Write-Status @{ id = $id; state = 'error'; error = 'openconnect_missing' }
        exit 2
    }

    $console = New-ConsoleApi

    $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = $openconnect
    $psi.Arguments = "--protocol=fortinet --interface=$AdapterName --servercert=$pin --cookie-on-stdin $server"
    $psi.WorkingDirectory = $openconnectDir
    $psi.UseShellExecute = $false
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    # Ambiente do zero: o vpnc-script monta comandos com variaveis de ambiente (%comspec%,
    # LOG2FILE, INTERNAL_IP6_*...), e as do usuario comum permitiriam injetar comandos.
    $system = [Environment]::SystemDirectory
    $windows = [Environment]::GetFolderPath('Windows')
    $clean = @{
        SystemRoot   = $windows
        windir       = $windows
        SystemDrive  = $windows.Substring(0, 2)
        ComSpec      = "$system\cmd.exe"
        PATH         = "$system;$windows;$system\Wbem"
        PATHEXT      = '.COM;.EXE;.BAT;.CMD'
        TEMP         = "$windows\Temp"
        TMP          = "$windows\Temp"
        ProgramData  = [Environment]::GetFolderPath('CommonApplicationData')
        ProgramFiles = [Environment]::GetFolderPath('ProgramFiles')
    }
    $psi.EnvironmentVariables.Clear()
    foreach ($name in $clean.Keys) { $psi.EnvironmentVariables[$name] = $clean[$name] }

    $stream = New-Object IO.FileStream($logPath, [IO.FileMode]::Create, [IO.FileAccess]::Write, [IO.FileShare]::Read)
    $log = New-Object IO.StreamWriter($stream, $utf8)
    $log.AutoFlush = $true

    $process = [Diagnostics.Process]::Start($psi)
    $process.StandardInput.WriteLine($cookie)
    $process.StandardInput.Close()
    Write-Status @{ id = $id; state = 'running'; pid = $process.Id }

    # So depois de iniciar o filho: o "ignorar Ctrl+C" seria herdado por ele.
    [void]$console::SetConsoleCtrlHandler([IntPtr]::Zero, $true)

    $readers = @($process.StandardOutput, $process.StandardError)
    $pending = @($readers[0].ReadLineAsync(), $readers[1].ReadLineAsync())
    $stopDeadline = $null
    while ($true) {
        foreach ($index in 0, 1) {
            while ($null -ne $pending[$index] -and $pending[$index].IsCompleted) {
                $line = $pending[$index].Result
                if ($null -eq $line) { $pending[$index] = $null }
                else {
                    $log.WriteLine($line)
                    $pending[$index] = $readers[$index].ReadLineAsync()
                }
            }
        }
        if ($process.HasExited) { break }

        if ($null -eq $stopDeadline) {
            $stop = ''
            try { if ([IO.File]::Exists($stopPath)) { $stop = [IO.File]::ReadAllText($stopPath).Trim() } } catch {}
            if ($stop -eq $id) {
                # Ctrl+C: o OpenConnect encerra a sessao e desfaz rotas e DNS.
                [void]$console::GenerateConsoleCtrlEvent(0, 0)
                $stopDeadline = [DateTime]::UtcNow.AddSeconds($StopTimeoutSeconds)
            }
        } elseif ([DateTime]::UtcNow -ge $stopDeadline) {
            $process.Kill()
        }
        Start-Sleep -Milliseconds 200
    }
    # Ultimas linhas, sem esperar para sempre por netos que herdaram os pipes.
    foreach ($index in 0, 1) {
        while ($null -ne $pending[$index] -and $pending[$index].Wait(500)) {
            $line = $pending[$index].Result
            if ($null -eq $line) { $pending[$index] = $null }
            else {
                $log.WriteLine($line)
                $pending[$index] = $readers[$index].ReadLineAsync()
            }
        }
    }
    Write-Status @{ id = $id; state = 'exited'; pid = $process.Id; exit_code = $process.ExitCode }
} catch {
    try {
        [IO.File]::WriteAllText((Join-Path $DataDir 'helper.log'), "$(Get-Date -Format s) $_", $utf8)
        Write-Status @{ id = $id; state = 'error'; error = 'helper_failed' }
    } catch {}
    if ($null -ne $process -and -not $process.HasExited) { $process.Kill() }
    exit 1
} finally {
    if ($null -ne $log) { $log.Dispose() }
}
