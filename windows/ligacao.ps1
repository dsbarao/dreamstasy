# Fica ligado: mantém o Linux do Dreamstasy acordado e leva as portas do Windows até ele. O endereço dele muda a cada vez que liga.
$nome = 'Dreamstasy'; $portas = 7777, 8096, 5055, 7878, 8989, 9696, 6767, 8080, 7700
$sinal = Join-Path $PSScriptRoot 'ligado'; Remove-Item $sinal -ErrorAction SilentlyContinue
$env:WSL_UTF8 = '1'; $antes = ''
$acordado = Start-Process wsl.exe -ArgumentList "-d $nome -u root --cd / --exec sleep infinity" -WindowStyle Hidden -PassThru
while (-not $acordado.HasExited) {
    $ip = ((& wsl.exe -d $nome -u root --cd / --exec ip -4 -o addr show dev eth0 2>$null) -join ' ') -replace '^.*? inet ([0-9.]+)/.*$', '$1'
    if ($ip -match '^[0-9.]{7,15}$' -and $ip -ne $antes) {
        foreach ($p in $portas) { & netsh.exe interface portproxy set v4tov4 listenport=$p listenaddress=0.0.0.0 connectport=$p connectaddress=$ip | Out-Null }
        $antes = $ip; Set-Content $sinal $ip
    }
    Start-Sleep 30
}
exit 1 # o Linux caiu: a tarefa do Windows liga de novo
