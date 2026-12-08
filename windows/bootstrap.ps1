# Instalador de uma linha do openfortivpn-gui para Windows.
#
#   irm https://github.com/@REPOSITORY@/releases/latest/download/install-windows.ps1 | iex
#
# Para o icone abrir junto com o Windows:
#   & ([scriptblock]::Create((irm https://github.com/@REPOSITORY@/releases/latest/download/install-windows.ps1))) -IniciarComWindows
#
# Este arquivo e um modelo: a pipeline de release (tools/build_release.py) preenche a versao e
# os hashes. O que ele faz: instala o Python (via winget) se faltar, baixa o app e o OpenConnect
# da release @VERSION@, confere os hashes, copia o app para
# %LOCALAPPDATA%\Programs\OpenFortVPN-gui e roda o instalador do projeto (windows\install.ps1).
# Mantenha este arquivo em ASCII e sem BOM: o `irm` le o texto sem saber a codificacao.
param([switch]$IniciarComWindows)

& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'   # Invoke-WebRequest fica muito lento com a barra
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 'Tls12'

    $version = '@VERSION@'
    $base = 'https://github.com/@REPOSITORY@/releases/download/@VERSION@'
    $files = @{
        app         = @{ Name = '@APP_ZIP@'; Sha256 = '@APP_ZIP_SHA256@' }
        openconnect = @{ Name = '@OPENCONNECT_ZIP@'; Sha256 = '@OPENCONNECT_SHA256@' }
    }
    $dest = Join-Path $env:LOCALAPPDATA 'Programs\OpenFortVPN-gui'

    if ($version.StartsWith('@')) {
        throw 'Este e o modelo do repositorio. Use o install-windows.ps1 publicado na release.'
    }

    function Find-Python {
        $found = @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$env:ProgramFiles\Python3*\python.exe" -ErrorAction SilentlyContinue)
        return $found.Count -gt 0
    }

    Write-Host "openfortivpn-gui $version" -ForegroundColor Cyan

    if (-not (Find-Python)) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            throw 'Python 3 nao encontrado e o winget nao esta disponivel. Instale o Python 3 (python.org) e rode de novo.'
        }
        Write-Host 'Instalando o Python 3.13 para o seu usuario (winget)...'
        winget install --id Python.Python.3.13 --scope user --exact --silent --accept-package-agreements --accept-source-agreements
        if (-not (Find-Python)) { throw 'A instalacao do Python nao foi concluida.' }
    }

    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("openfortivpn-gui-" + [guid]::NewGuid())
    New-Item -ItemType Directory $tmp | Out-Null
    try {
        foreach ($key in 'app', 'openconnect') {
            $file = $files[$key]
            $path = Join-Path $tmp $file.Name
            Write-Host "Baixando $($file.Name)..."
            Invoke-WebRequest -UseBasicParsing "$base/$($file.Name)" -OutFile $path
            if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $file.Sha256) {
                throw "O arquivo baixado $($file.Name) nao confere com o hash da release. Nada foi instalado."
            }
            $file.Path = $path
        }

        Expand-Archive -LiteralPath $files.app.Path -DestinationPath (Join-Path $tmp 'app')
        Expand-Archive -LiteralPath $files.openconnect.Path -DestinationPath (Join-Path $tmp 'openconnect')

        # Fecha o icone desta instalacao antes de trocar os arquivos.
        $entry = Join-Path $dest 'openfortivpn-gui'
        Get-CimInstance Win32_Process -Filter "Name = 'pythonw.exe'" |
            Where-Object { $_.CommandLine -and $_.CommandLine.Contains($entry) } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

        # Troca o codigo e mantem o ambiente Python (.venv) de uma instalacao anterior.
        New-Item -ItemType Directory -Force $dest | Out-Null
        Get-ChildItem -LiteralPath $dest -Force | Where-Object Name -ne '.venv' | Remove-Item -Recurse -Force
        Copy-Item -Path (Join-Path $tmp 'app\openfortivpn-gui\*') -Destination $dest -Recurse -Force

        $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $dest 'windows\install.ps1'),
            '-OpenConnectDir', (Join-Path $tmp 'openconnect'))
        if ($IniciarComWindows) { $arguments += '-IniciarComWindows' }
        & (Join-Path ([Environment]::SystemDirectory) 'WindowsPowerShell\v1.0\powershell.exe') @arguments
        if ($LASTEXITCODE -ne 0) { throw 'A instalacao nao foi concluida (veja a mensagem acima).' }
    } finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}
