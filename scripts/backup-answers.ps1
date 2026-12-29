# Copy the saved answers from the server to the backups folder on this PC.
#   .\scripts\backup-answers.ps1
param(
    [string]$Server = "virtudan",   # the Host name in ~/.ssh/config
    [string]$Folder = (Join-Path $PSScriptRoot "../backups")
)

New-Item -ItemType Directory -Force $Folder | Out-Null
$target = Join-Path $Folder ("qa-" + (Get-Date -Format "yyyy-MM-dd-HHmmss") + ".db")
ssh $Server "cd virtudan && docker compose exec -T twin python qa_store.py backup /data/backup.db && docker compose cp twin:/data/backup.db backup.db" | Out-Host
if ($LASTEXITCODE -ne 0) { throw "The backup failed on the server" }
scp "${Server}:virtudan/backup.db" $target | Out-Host
if ($LASTEXITCODE -ne 0) { throw "Could not download the backup" }
Write-Host "Saved $target"
$target   # for backup-to-git.ps1
