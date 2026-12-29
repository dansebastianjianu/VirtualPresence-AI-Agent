# Try the Arm server, then the AMD one, until Oracle has room for one of them.
# It stops at the first success, or at any error that waiting won't fix.
#   .\create-server.ps1
param([int]$Minutes = 10)   # shorter waits can make Oracle refuse the requests

Set-Location $PSScriptRoot
terraform init -input=false
if ($LASTEXITCODE -ne 0) { throw "terraform init failed" }

while ($true) {
    foreach ($server in "arm", "amd") {
        Write-Host "$(Get-Date -Format 'HH:mm') Trying the $server server"
        $log = @(terraform apply -input=false -auto-approve -no-color "-var=server=$server" 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -eq 0) {
            Write-Host "The server is ready:"
            terraform output
            return
        }
        # No room, too many requests, or a dropped connection: worth another try.
        if (-not ($log -match "Out of (host )?capacity|TooManyRequests|dial tcp|timeout")) {
            $log | Out-Host
            throw "This error needs fixing before trying again"
        }
        $log -match "Error:" | Out-Host
    }
    Write-Host "No room yet. Next try in $Minutes minutes. Press Ctrl+C to stop."
    Start-Sleep -Seconds ($Minutes * 60)
}
