# Encrypt the PDF, the summary and the server's saved answers into encrypted/,
# which is safe to push. Needs age:  winget install FiloSottile.age
#   .\scripts\backup-to-git.ps1
param(
    [string]$Server = "virtudan",   # the Host name in ~/.ssh/config
    [string]$Key = (Join-Path $HOME ".virtudan/backup-key.txt")   # never leaves this PC
)
$ErrorActionPreference = "Stop"

$root = Split-Path $PSScriptRoot
$folder = Join-Path $root "encrypted"
$public = Join-Path $folder "public-key.txt"   # can only encrypt, so it can be pushed
New-Item -ItemType Directory -Force $folder | Out-Null

if (-not (Test-Path $public)) {
    if (-not (Test-Path $Key)) {
        New-Item -ItemType Directory -Force (Split-Path $Key) | Out-Null
        age-keygen -o $Key
        if ($LASTEXITCODE -ne 0) { throw "Could not create the key" }
        Write-Host "Created $Key. Keep a copy in a password manager: without it, the backups cannot be opened."
    }
    $value = age-keygen -y $Key
    if ($LASTEXITCODE -ne 0) { throw "Could not read the key" }
    Set-Content -Encoding ascii $public $value
}

$answers = & (Join-Path $PSScriptRoot "backup-answers.ps1") -Server $Server
$files = [ordered]@{
    "LinkedIn_DJI.pdf" = Join-Path $root "twin/LinkedIn_DJI.pdf"
    "summary.txt"      = Join-Path $root "twin/summary.txt"
    "qa.db"            = $answers
}
foreach ($name in $files.Keys) {
    age -R $public -o (Join-Path $folder "$name.age") $files[$name]
    if ($LASTEXITCODE -ne 0) { throw "Could not encrypt $name" }
    Write-Host "Encrypted $name"
}
Write-Host 'To save it on GitHub: git add encrypted; git commit -m "Backup"; git push'
