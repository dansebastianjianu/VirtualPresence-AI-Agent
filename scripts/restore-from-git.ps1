# Decrypt the files in encrypted/ into the restored folder.
#   .\scripts\restore-from-git.ps1
param([string]$Key = (Join-Path $HOME ".virtudan/backup-key.txt"))
$ErrorActionPreference = "Stop"

$root = Split-Path $PSScriptRoot
$folder = Join-Path $root "restored"
New-Item -ItemType Directory -Force $folder | Out-Null
foreach ($name in "LinkedIn_DJI.pdf", "summary.txt", "qa.db") {
    age -d -i $Key -o (Join-Path $folder $name) (Join-Path $root "encrypted/$name.age")
    if ($LASTEXITCODE -ne 0) { throw "Could not decrypt $name" }
    Write-Host "Restored $name"
}
