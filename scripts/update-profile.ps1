# Send the PDF and the summary to the server. The twin uses them from the next message.
#   .\scripts\update-profile.ps1
param([string]$Server = "virtudan")   # the Host name in ~/.ssh/config

$twin = Join-Path $PSScriptRoot "../twin"
foreach ($file in "LinkedIn_DJI.pdf", "summary.txt") {
    # Upload under another name first, so the twin never reads half a file.
    scp (Join-Path $twin $file) "${Server}:virtudan/twin/$file.new"
    if ($LASTEXITCODE -ne 0) { throw "Could not send $file" }
    ssh $Server "mv virtudan/twin/$file.new virtudan/twin/$file"
    if ($LASTEXITCODE -ne 0) { throw "Could not replace $file" }
    Write-Host "Updated $file"
}
