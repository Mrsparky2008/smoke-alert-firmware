# Retire a unit: it can no longer connect to AWS. SETUP.md, part A "Retiring a unit".
#
#   pwsh -File removeunit.ps1 -Unit smoke-alert-0002
#
# Revokes and deletes its certificate, deletes both things, takes it off the watchdog,
# and moves its keys and build to certs\retired\ (kept, not deleted).
# Its Secrets Manager copies (smoke-alert/device/<unit>/key|cert) are left as they are:
# deleting them is Steven's call (OSC-010). The certificate is revoked, so they no longer connect.
param([Parameter(Mandatory)][string]$Unit)
$ErrorActionPreference = 'Continue'
$r = 'us-east-1'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$certs = Join-Path $here 'certs'
if ($Unit -eq 'smoke-alert-bench-01') { $ok = Read-Host "This is the bench unit. Type its name to retire it"; if ($ok -ne $Unit) { exit 1 } }

$arnFile = "$certs\$Unit.cert-arn.txt"
$certArn = if (Test-Path $arnFile) { (Get-Content $arnFile -Raw).Trim() } else { $null }
foreach ($t in $Unit, "$Unit-wifi") {
  $principals = aws iot list-thing-principals --thing-name $t --region $r --query principals --output text 2>$null
  foreach ($p in ($principals -split '\s+' | Where-Object { $_ })) {
    aws iot detach-thing-principal --thing-name $t --principal $p --region $r
    if (-not $certArn) { $certArn = $p }
  }
  aws iot delete-thing --thing-name $t --region $r 2>$null
  Write-Host "thing $t removed"
}
if ($certArn) {
  $certId = $certArn.Split('/')[-1]
  aws iot detach-policy --policy-name smoke-alert-unit --target $certArn --region $r 2>$null
  aws iot update-certificate --certificate-id $certId --new-status INACTIVE --region $r
  aws iot delete-certificate --certificate-id $certId --region $r
  Write-Host "certificate $certId revoked and deleted"
}

$cfg = (aws lambda get-function-configuration --function-name smoke-alert-watch --region $r --query Environment --output json) | ConvertFrom-Json -AsHashtable
$vars = $cfg.Variables
$list = @(($vars.UNITS -split ',') | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $_ -ne $Unit })
if ($list.Count -ne @(($vars.UNITS -split ',') | Where-Object { $_.Trim() }).Count) {
  $vars.UNITS = $list -join ','
  $tmp = Join-Path ([IO.Path]::GetTempPath()) 'sa-removeunit-env.json'
  [IO.File]::WriteAllText($tmp, (@{ Variables = $vars } | ConvertTo-Json -Compress))
  aws lambda update-function-configuration --function-name smoke-alert-watch --environment "file://$tmp" --region $r --query LastModified --output text | Out-Null
  Remove-Item $tmp
  Write-Host "watchdog now watching: $($vars.UNITS)"
}

$ret = "$certs\retired"; New-Item -ItemType Directory -Force $ret | Out-Null
Get-ChildItem $certs -File -Filter "$Unit.*" | Move-Item -Destination $ret -Force
if (Test-Path "$certs\builds\$Unit") { Move-Item "$certs\builds\$Unit" "$ret\build-$Unit" -Force }
Write-Host "keys and build moved to $ret"
