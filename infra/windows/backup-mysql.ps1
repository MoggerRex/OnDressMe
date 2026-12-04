# Respaldo de la base de datos de OnDressMe (computadora central Windows).
#
# Uso manual (desde cualquier carpeta):
#   powershell -ExecutionPolicy Bypass -File C:\ruta\OnDressMe\infra\windows\backup-mysql.ps1
# Programado: ver infra/README.md, sección "Respaldos automáticos".
#
# Genera ondressme_AAAA-MM-DD_HHMM.sql.gz en la carpeta destino y conserva los últimos $Conservar.
# La contraseña de root nunca pasa por este script: se usa la variable que ya tiene el contenedor.

param(
    [string]$Destino = "$env:USERPROFILE\ondressme-backups",
    [int]$Conservar = 14
)

$ErrorActionPreference = "Stop"
$repo = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$compose = Join-Path $repo "infra\docker-compose.yml"
$fecha = Get-Date -Format "yyyy-MM-dd_HHmm"
$archivo = Join-Path $Destino "ondressme_$fecha.sql.gz"

New-Item -ItemType Directory -Force -Path $Destino | Out-Null

function Invoke-Docker {
    docker compose -f $compose @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose $args fallo (codigo $LASTEXITCODE)" }
}

# El respaldo se crea DENTRO del contenedor y luego se copia: si se pasara por la consola,
# PowerShell 5 cambiaria la codificacion del archivo y el respaldo quedaria danado.
# Sin comillas dobles dentro de sh -c: PowerShell 5 las elimina al pasarlas a docker.
Invoke-Docker exec -T mysql sh -c 'MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysqldump -uroot --single-transaction --databases ondressme --result-file=/tmp/ondressme.sql && gzip -f /tmp/ondressme.sql'
Invoke-Docker cp mysql:/tmp/ondressme.sql.gz $archivo
Invoke-Docker exec -T mysql rm -f /tmp/ondressme.sql.gz

$tamano = [math]::Round((Get-Item $archivo).Length / 1KB, 1)
Write-Output "Respaldo creado: $archivo ($tamano KB)"

# Borra los respaldos mas viejos, conservando los ultimos $Conservar.
Get-ChildItem -Path $Destino -Filter "ondressme_*.sql.gz" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -Skip $Conservar |
    Remove-Item
