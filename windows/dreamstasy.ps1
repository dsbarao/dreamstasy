# Dreamstasy no Windows: prepara um Linux só dele (WSL) e roda ali dentro o mesmo instalador.
# Comece por "Instalar no Windows.cmd". Depois de instalado, aceita as mesmas opções: --atualizar, --senha, --copiar, --ia, --remover...
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$opcoes)
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
$nome = 'Dreamstasy'; $tarefa = 'Dreamstasy'; $continua = 'Dreamstasy continua a instalar'
$casa = Join-Path $env:ProgramFiles 'Dreamstasy'; $projeto = Split-Path $PSScriptRoot
$portas = 7777, 8096, 5055, 7878, 8989, 9696, 6767, 8080, 7700
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false; $env:WSL_UTF8 = '1'

function Para($texto) { Write-Host "`nParou: $texto" -ForegroundColor Yellow; Read-Host "`nAperte Enter para fechar" | Out-Null; exit 1 }
function Roda([string]$linha) { # um programa sem que os avisos dele parem este arquivo, e sem ele esperar uma tecla
    $antes = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    $sem = if ($linha -match '\|') { '' } else { '<nul' }
    try { & cmd.exe /d /c "$linha 2>&1 $sem" } finally { $ErrorActionPreference = $antes }
}
function Tem-Wsl { Test-Path "$env:ProgramFiles\WSL\wsl.exe" } # o comando wsl existe mesmo sem ele, só para oferecer a instalação
function Tem-Linux { (Tem-Wsl) -and (Roda 'wsl.exe --list --quiet') -replace "`0" -contains $nome }
function Meu-Ip {
    $r = Get-NetRoute -DestinationPrefix 0.0.0.0/0 -ErrorAction SilentlyContinue | Sort-Object { $_.RouteMetric + $_.InterfaceMetric } | Select-Object -First 1
    if ($r) { (Get-NetIPAddress -InterfaceIndex $r.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1).IPAddress }
}

$eu = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $eu.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { Para 'abra pelo arquivo "Instalar no Windows.cmd" e aceite o pedido de administrador.' }

function Confere {
    if ([Environment]::OSVersion.Version.Build -lt 19045) { Para 'é preciso o Windows 11, ou o Windows 10 na última versão.' }
    if (-not [Environment]::Is64BitOperatingSystem) { Para 'este processador não serve.' }
    $pc = Get-CimInstance Win32_ComputerSystem
    if ($pc.TotalPhysicalMemory -lt 7.4GB) { Para 'o Windows precisa de 8 GB de memória para isto.' }
    if ((Get-PSDrive $env:SystemDrive[0]).Free -lt 25GB) { Para "faltam 25 GB livres no disco $env:SystemDrive." }
    if (-not $pc.HypervisorPresent -and -not (Get-CimInstance Win32_Processor | Select-Object -First 1).VirtualizationFirmwareEnabled) {
        Para 'a virtualização está desligada. Ligue-a na BIOS do computador (costuma se chamar SVM, VT-x ou Virtualization) e tente de novo.'
    }
    $usadas = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $portas -contains $_.LocalPort }
    if (-not (Tem-Linux) -and $usadas) { Para "a porta $($usadas[0].LocalPort) já está em uso por outro programa." }
}

function Poe-Wsl { # devolve $false quando o Windows precisa reiniciar
    $tem = Tem-Wsl
    $vm = (Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform).State
    if ($tem -and $vm -eq 'Enabled') { return $true }
    Write-Host '   Ligando o Linux que já faz parte do Windows (WSL). Demora alguns minutos.'
    if ($vm -ne 'Enabled') { Enable-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform -All -NoRestart -WarningAction SilentlyContinue | Out-Null }
    if (-not $tem) {
        # o pacote oficial da Microsoft, sempre o mesmo que foi testado; o comando "wsl --install" falha em alguns Windows
        $v = '3.0.5'; $arq = Join-Path $env:TEMP 'wsl-dreamstasy.msi'
        if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $tipo = 'arm64'; $soma = 'sha256:0596d4e3f4df1d7c78eed39ac83576863a9fd663c90fac35f76ba7d2c8d79157' }
        else { $tipo = 'x64'; $soma = 'sha256:2313efc5873e3f8552f42e77f950fabd913c0289078fa89d2100f3421a525eaa' }
        Roda "curl.exe -fsSL --retry 3 -o `"$arq`" https://github.com/microsoft/WSL/releases/download/$v/wsl.$v.0.$tipo.msi" | Out-Null
        if (-not (Test-Path $arq) -or "sha256:$((Get-FileHash $arq).Hash)" -ne $soma) { Remove-Item $arq -ErrorAction SilentlyContinue; Para 'o WSL não foi baixado direito. Confira a internet e tente de novo.' }
        $fim = (Start-Process msiexec.exe -ArgumentList "/i `"$arq`" /qn /norestart" -Wait -PassThru).ExitCode
        Remove-Item $arq -ErrorAction SilentlyContinue
        if ($fim -notin 0, 3010 -or -not (Tem-Wsl)) { Para "o Windows não aceitou instalar o WSL (código $fim)." }
    }
    return $false
}

function Poe-Linux {
    if (-not (Tem-Linux)) {
        Write-Host '   Baixando o Debian'
        $saida = Roda "wsl.exe --install Debian --name $nome --no-launch"
        if (-not (Tem-Linux)) { Write-Host ($saida -replace "`0" | Out-String); Para 'o Debian não foi instalado. Confira a internet e tente de novo.' }
    }
    # só ele: sem ver as pastas do Windows nem abrir programas daqui
    $ajuste = '[boot]\nsystemd=true\n[automount]\nenabled=false\n[interop]\nenabled=false\nappendWindowsPath=false\n[user]\ndefault=root\n'
    $r = Roda "wsl.exe -d $nome -u root --exec sh -c `"printf '$ajuste' > /tmp/w; cmp -s /tmp/w /etc/wsl.conf || { cat /tmp/w > /etc/wsl.conf; echo mudou; }`""
    if ($LASTEXITCODE) { Para "o Linux não abriu. $r" }
    if ($r -contains 'mudou') { Roda "wsl.exe --terminate $nome" | Out-Null }
}

function Poe-Pacote {
    Roda "wsl.exe -d $nome -u root --cd / --exec sh -c `"rm -rf /opt/pacote && mkdir -p /opt/pacote`"" | Out-Null
    Roda "tar.exe -cf - -C `"$projeto`" --exclude .git . | wsl.exe -d $nome -u root --cd / --exec tar -xf - -C /opt/pacote --no-same-owner" | Out-Null
    Roda "wsl.exe -d $nome -u root --cd / --exec test -f /opt/pacote/instalar.sh" | Out-Null
    if ($LASTEXITCODE) { Para 'os arquivos não foram copiados.' }
}

function Poe-Ligacao { # liga junto com o Windows e deixa a TV e o celular da casa alcançarem
    New-Item -ItemType Directory -Force $casa | Out-Null
    Copy-Item (Join-Path $PSScriptRoot 'ligacao.ps1') $casa -Force
    $acao = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$casa\ligacao.ps1`""
    $quem = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType S4U -RunLevel Highest
    $modo = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 99 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable
    Stop-ScheduledTask $tarefa -ErrorAction SilentlyContinue
    Register-ScheduledTask $tarefa -Action $acao -Principal $quem -Settings $modo -Trigger (New-ScheduledTaskTrigger -AtStartup) -Force | Out-Null
    Remove-NetFirewallRule -Name Dreamstasy -ErrorAction SilentlyContinue
    New-NetFirewallRule -Name Dreamstasy -DisplayName 'Dreamstasy (só a rede da casa)' -Direction Inbound -Protocol TCP -LocalPort $portas -RemoteAddress LocalSubnet -Profile Private, Domain -Action Allow | Out-Null
    Start-ScheduledTask $tarefa
    foreach ($i in 1..60) { if ((Test-Path "$casa\ligado") -and (Get-ScheduledTask $tarefa).State -eq 'Running') { return }; Start-Sleep 1 }
    Para 'a ligação com a rede da casa não abriu.'
}

function Instala-Dentro([string[]]$o) { # mostra o andamento e abre a página de instalação sozinho
    $ip = Meu-Ip; if (-not $ip) { $ip = 'localhost' }
    $aqui = if ($o -and $o[0] -in '--atualizar', '--copiar', '--ia', '--sem-ia', '--senha', '--remover', '--voltar') { '/opt/dreamstasy' } else { '/opt/pacote' }
    foreach ($x in $o) { if ($x -notmatch '^[A-Za-z0-9._/-]+$') { Para "não entendi: $x" } }
    $ErrorActionPreference = 'Continue'
    if ($o -and $o[0] -ne '--senha') { # sem página: o Linux fala direto com a janela, para as perguntas aparecerem
        & wsl.exe -d $nome -u root --cd / --exec env "DREAMSTASY_ENDERECO=$ip" bash "$aqui/instalar.sh" @o
    } else {
        & wsl.exe -d $nome -u root --cd / --exec env "DREAMSTASY_ENDERECO=$ip" bash -c 'exec bash $0 $* 2>&1' "$aqui/instalar.sh" @o | ForEach-Object {
            Write-Host "$_`r" # com o wsl aberto, a janela não volta sozinha ao começo da linha
            if ($_ -match "^\s+http://[^ ]+:7700/#([A-Z2-9]{8})\s*$") { Start-Process "http://localhost:7700/#$($Matches[1])" }
        }
    }
    $script:codigo = $LASTEXITCODE; $ErrorActionPreference = 'Stop'
}

if ($opcoes) {
    if (-not (Tem-Linux)) { Para 'instale primeiro.' }
    if ($opcoes[0] -eq '--terminal') { Para 'no Windows, use a página de instalação.' }
    Instala-Dentro $opcoes
    if ($opcoes[0] -eq '--remover' -and $codigo -eq 0) {
        Stop-ScheduledTask $tarefa -ErrorAction SilentlyContinue; Unregister-ScheduledTask $tarefa -Confirm:$false -ErrorAction SilentlyContinue
        Remove-NetFirewallRule -Name Dreamstasy -ErrorAction SilentlyContinue
        foreach ($p in $portas) { Roda "netsh interface portproxy delete v4tov4 listenport=$p listenaddress=0.0.0.0" | Out-Null }
        Remove-Item $casa -Recurse -Force -ErrorAction SilentlyContinue
        Write-Host "`nOs vídeos continuam em \\wsl.localhost\$nome\srv\dreamstasy"
        Write-Host "Para apagar TUDO, até os vídeos: wsl --unregister $nome"
    }
    exit $codigo
}

Write-Host "Dreamstasy no Windows`n"
Write-Host 'Conferindo o computador'
Confere
if (-not (Poe-Wsl)) {
    # depois de reiniciar, continua sozinho quando a mesma pessoa entrar
    $acao = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    $eu = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    Register-ScheduledTask $continua -Action $acao -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $eu) -Principal (New-ScheduledTaskPrincipal -UserId $eu -LogonType Interactive -RunLevel Highest) -Force | Out-Null
    Write-Host "`nFalta reiniciar o Windows. Salve o que estiver aberto."
    Write-Host 'Depois que você entrar de novo, a instalação continua sozinha.'
    if ($env:DREAMSTASY_REINICIA -ne 'sim') { Read-Host "`nAperte Enter para reiniciar agora" | Out-Null }
    Restart-Computer -Force; exit 0
}
Unregister-ScheduledTask $continua -Confirm:$false -ErrorAction SilentlyContinue
Write-Host 'Preparando o Linux do Dreamstasy'
Poe-Linux; Poe-Pacote; Poe-Ligacao
Instala-Dentro @()
if ($codigo) { Para 'a instalação não terminou. Abra de novo o mesmo arquivo: o que já deu certo é mantido.' }
Write-Host "`nEle liga sozinho junto com o Windows. Os vídeos ficam em \\wsl.localhost\$nome\srv\dreamstasy"
Start-Process 'http://localhost:7777'
Read-Host "`nAperte Enter para fechar" | Out-Null
