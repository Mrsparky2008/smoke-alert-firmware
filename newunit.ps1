# Set up a new Smoke Alert board: register it in AWS, build its firmware, flash it.
# Procedure and checks: SETUP.md, part A.
#
#   pwsh -File newunit.ps1 -Unit smoke-alert-0002 -Site "12 Smith St" -Flash
#   pwsh -File newunit.ps1 -Unit smoke-alert-0002 -Site "12 Smith St" -Mains -Battery -Flash   (opto board + 18650 fitted)
#
# What it does:
#   1. AWS IoT: two things, <unit> (4G link) and <unit>-wifi (Wi-Fi link), one new
#      certificate shared by both, the smoke-alert-unit policy on it.
#   2. Keys: the master copy is AWS Secrets Manager (OSC-010), smoke-alert/device/<unit>/key
#      and .../cert. A new certificate is stored there the moment it is made; an existing
#      one is pulled from there. certs\<unit>.* is the local working copy (gitignored;
#      never share, never commit). If certs\ and Secrets Manager disagree, it stops.
#   3. A build copy of the sketch in certs\builds\<unit>\SmokeAlert\ with this unit's
#      secrets.h (key, cert and the Wi-Fi setup password smoke-alert/firmware/wifi-setup-pass,
#      all from Secrets Manager), site name and admin number. SmokeAlert\ itself is not
#      touched, except with -SketchSecrets on the bench unit: that rewrites SmokeAlert\secrets.h.
#   Nothing here ever prints a key or password.
#   4. With -Flash: compile, ERASE the board (old saved numbers and Wi-Fi are wiped,
#      which is the point), upload.  -CompileOnly builds without touching a board.
#   5. Adds the unit to the hourly watchdog (cloud/watch).
#
# Safe to re-run for the same unit: existing things and keys are reused, never replaced.
param(
  [Parameter(Mandatory)][string]$Unit,
  [string]$Site = 'Bench test',
  [string]$Admin = '',            # number the unit texts / takes SMS commands from. Blank = none.
  [string]$Port = 'COM5',
  [switch]$Mains,                 # the opto board is fitted: report mains on/off (MAINS_SENSE_FITTED)
  [switch]$Battery,               # an 18650 is in the holder: report its voltage (BATTERY_FITTED)
  [switch]$Flash,
  [switch]$CompileOnly,
  [switch]$NoWatch,
  [switch]$SketchSecrets          # bench unit only: also write SmokeAlert\secrets.h (the working sketch)
)
$ErrorActionPreference = 'Stop'
$r = 'us-east-1'; $policy = 'smoke-alert-unit'
$endpoint = 'a1r41kptqxpcmm-ats.iot.us-east-1.amazonaws.com'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$cli = 'C:\Users\ssuka\Documents\sniffer-tools\arduino-cli\arduino-cli.exe'
$fqbn = 'esp32:esp32:esp32wrover'
$esptool = Get-ChildItem "$env:LOCALAPPDATA\Arduino15\packages\esp32\tools\esptool_py\*\esptool.exe" -ErrorAction SilentlyContinue | Select-Object -Last 1

function Step($t) { Write-Host "`n== $t" -ForegroundColor Cyan }
function Run-Aws { $out = & aws @args 2>&1; if ($LASTEXITCODE -ne 0) { throw "aws $($args[0..1] -join ' ') failed: $out" }; $out }
# Secrets Manager (OSC-010). Values stay in variables: never Write-Host them, never pass them on a command line.
function Get-Sm($name) {
  $o = & aws secretsmanager get-secret-value --secret-id $name --region $r --query SecretString --output json 2>&1
  if ($LASTEXITCODE -ne 0) {
    if ("$o" -match 'ResourceNotFoundException') { return $null }
    throw "Secrets Manager: cannot read $name (not a 'not found'; check AWS access): $o" }
  ($o -join "`n") | ConvertFrom-Json
}
function Put-Sm($name, $value, $desc) {
  $tmp = Join-Path $certs ".sm-$([guid]::NewGuid().ToString('n')).tmp"   # certs\ is gitignored
  [IO.File]::WriteAllText($tmp, $value)
  try { Run-Aws secretsmanager create-secret --name $name --description $desc --secret-string "file://$tmp" --region $r `
          --tags Key=project,Value=oscar-4g --query Name --output text | Out-Null }
  finally { Remove-Item $tmp -Force }
  if ((Get-Sm $name) -cne $value) { throw "Secrets Manager: $name read back different from what was stored" }
  Write-Host "  stored in Secrets Manager: $name"
}
$norm = { param($t) ($t -replace "`r", '').TrimEnd() + "`n" }

# --- checks before anything is created ---
if ($Unit -notmatch '^smoke-alert-[a-z0-9][a-z0-9-]{1,40}$' -or $Unit.EndsWith('-wifi')) {
  throw "Unit must look like smoke-alert-0002 (lower case, digits, dashes; not ending in -wifi)." }
if ($Site.Length -gt 40 -or $Site -match '["\\]') { throw 'Site: up to 40 characters, no quotes or backslashes.' }
if ($Admin -and $Admin -notmatch '^\+61\d{9}$') { throw 'Admin: +61 then 9 digits, or leave it out.' }
# Frankie's recruiting line logs whatever it is sent: fine for a bench unit, never a customer's.
if ($Admin -eq '+61482088976' -and $Site -ne 'Bench test') { throw "Admin +61482088976 is Frankie, allowed only on a 'Bench test' unit." }
if ($SketchSecrets -and $Unit -ne 'smoke-alert-bench-01') { throw '-SketchSecrets is for the bench unit (smoke-alert-bench-01) only.' }
Run-Aws sts get-caller-identity --query Account --output text | Out-Null

$certs = Join-Path $here 'certs'
New-Item -ItemType Directory -Force $certs | Out-Null
$ca = "$certs\AmazonRootCA1.pem"
if (-not (Test-Path $ca)) { Invoke-WebRequest https://www.amazontrust.com/repository/AmazonRootCA1.pem -OutFile $ca }

# --- 1. things ---
Step "AWS: things $Unit and $Unit-wifi"
foreach ($t in $Unit, "$Unit-wifi") {
  & aws iot describe-thing --thing-name $t --region $r --query thingName --output text 2>$null | Out-Null
  if ($LASTEXITCODE -eq 0) { Write-Host "  $t already registered, reusing" }
  else { Run-Aws iot create-thing --thing-name $t --region $r --query thingName --output text | Out-Null; Write-Host "  $t created" }
}

# --- 2. certificate ---
Step 'AWS: certificate'
$certPem = "$certs\$Unit.cert.pem"; $keyPem = "$certs\$Unit.key.pem"; $arnFile = "$certs\$Unit.cert-arn.txt"
$smKey = "smoke-alert/device/$Unit/key"; $smCert = "smoke-alert/device/$Unit/cert"
$haveLocal = (Test-Path $certPem) -and (Test-Path $keyPem) -and (Test-Path $arnFile)
$keyText = Get-Sm $smKey; $c = Get-Sm $smCert; if ($c) { $c = $c | ConvertFrom-Json }   # cert secret is JSON
if ($keyText -and $c) {
  # Secrets Manager has it: that is the master. Make or check the local working copy.
  $certText = $c.certificatePem; $certArn = $c.certificateArn
  if ($haveLocal) {
    if ((& $norm (Get-Content $keyPem -Raw)) -cne (& $norm $keyText) -or (& $norm (Get-Content $certPem -Raw)) -cne (& $norm $certText) -or
        (Get-Content $arnFile -Raw).Trim() -ne $certArn) {
      throw "certs\$Unit.* differ from Secrets Manager ($smKey). Stop: find out which is right before going on." }
  } else {
    [IO.File]::WriteAllText($keyPem, $keyText); [IO.File]::WriteAllText($certPem, $certText); [IO.File]::WriteAllText($arnFile, "$certArn`n")
    Write-Host "  certs\$Unit.* written from Secrets Manager"
  }
  Write-Host "  reusing $certArn (Secrets Manager)"
} elseif ($keyText -or $c) {
  throw "Secrets Manager has only one of $smKey / $smCert. Stop: fix by hand before going on."
} else {
  if ($haveLocal) {
    $certArn = (Get-Content $arnFile -Raw).Trim(); Write-Host "  reusing $certArn (certs\, not yet in Secrets Manager)"
  } else {
    $certArn = Run-Aws iot create-keys-and-certificate --set-as-active --region $r `
      --certificate-pem-outfile $certPem --private-key-outfile $keyPem --query certificateArn --output text
    [IO.File]::WriteAllText($arnFile, "$certArn`n")
    Write-Host "  created $certArn"
  }
  # Into Secrets Manager straight away: the key exists nowhere else, and a flashed unit can't give it back.
  $keyText = & $norm (Get-Content $keyPem -Raw); $certText = & $norm (Get-Content $certPem -Raw)
  Put-Sm $smKey $keyText "OSCAR-4G unit $Unit AWS IoT private key (PEM). Master copy for builds (newunit.ps1)."
  Put-Sm $smCert (@{ certificatePem = $certText; certificateArn = $certArn } | ConvertTo-Json -Compress) "OSCAR-4G unit $Unit AWS IoT certificate PEM + ARN."
}
$setupPass = Get-Sm 'smoke-alert/firmware/wifi-setup-pass'
if (-not $setupPass -or $setupPass -match '["\\\r\n]' -or $setupPass.Length -lt 8 -or $setupPass.Length -gt 63) {
  throw 'Secrets Manager smoke-alert/firmware/wifi-setup-pass missing, or not 8-63 characters without quotes/backslashes (WPA2 rule).' }
Run-Aws iot attach-policy --policy-name $policy --target $certArn --region $r | Out-Null
foreach ($t in $Unit, "$Unit-wifi") { Run-Aws iot attach-thing-principal --thing-name $t --principal $certArn --region $r | Out-Null }
Write-Host "  policy $policy attached; certificate on both things"

# --- 3. build copy with this unit's settings ---
Step 'Firmware: build copy'
$sketch = "$certs\builds\$Unit\SmokeAlert"
New-Item -ItemType Directory -Force $sketch | Out-Null
Get-ChildItem "$here\SmokeAlert" -File | Where-Object { $_.Extension -in '.ino', '.h' -and $_.Name -ne 'secrets.h' } |
  Copy-Item -Destination $sketch -Force
$secrets = "// GENERATED by newunit.ps1 from AWS Secrets Manager - holds this unit's private key. Never commit, never share.`n#pragma once`n" +
  "#define UNIT_ID `"$Unit`"`n#define IOT_ENDPOINT `"$endpoint`"`n#define WIFI_SETUP_PASS `"$setupPass`"`n" +
  "static const char IOT_CA[] = R`"PEM(" + (& $norm (Get-Content $ca -Raw)) + ")PEM`";`n" +
  "static const char IOT_CERT[] = R`"PEM(" + (& $norm $certText) + ")PEM`";`n" +
  "static const char IOT_KEY[] = R`"PEM(" + (& $norm $keyText) + ")PEM`";`n"
[IO.File]::WriteAllText("$sketch\secrets.h", $secrets)
if ($SketchSecrets) { [IO.File]::WriteAllText("$here\SmokeAlert\secrets.h", $secrets); Write-Host '  SmokeAlert\secrets.h rewritten (bench unit)' }
$secrets = $null; $keyText = $null; $setupPass = $null
$ino = "$sketch\SmokeAlert.ino"
$src = [IO.File]::ReadAllText($ino)
$before = $src
$src = [regex]::Replace($src, 'const char \*ADMIN_NUMBER = "[^"]*";', "const char *ADMIN_NUMBER = `"$Admin`";")
$src = [regex]::Replace($src, 'const char \*SITE_NAME    = "[^"]*";', "const char *SITE_NAME    = `"$Site`";")
if (([regex]::Matches($src, [regex]::Escape("ADMIN_NUMBER = `"$Admin`";"))).Count -ne 1 -or
    ([regex]::Matches($src, [regex]::Escape("SITE_NAME    = `"$Site`";"))).Count -ne 1) {
  throw 'Could not set ADMIN_NUMBER / SITE_NAME in SmokeAlert.ino (the lines changed shape?).' }
# What is fitted to THIS unit. The source defaults (false) stay as they are for the bench unit.
foreach ($f in @(@('MAINS_SENSE_FITTED', $Mains), @('BATTERY_FITTED', $Battery))) {
  $pat = "const bool $($f[0])( *)= (true|false);"
  if ([regex]::Matches($src, $pat).Count -ne 1) { throw "Could not set $($f[0]) in SmokeAlert.ino (the line changed shape?)." }
  $src = [regex]::Replace($src, $pat, "const bool $($f[0])`$1= $(if ($f[1]) { 'true' } else { 'false' });")
}
[IO.File]::WriteAllText($ino, $src)
Write-Host "  $sketch  (site '$Site', admin '$(if ($Admin) { $Admin } else { 'none' })', mains sense $(if ($Mains) { 'on' } else { 'off' }), battery $(if ($Battery) { 'on' } else { 'off' }))"

# --- 4. compile / erase / upload ---
if ($Flash -or $CompileOnly) {
  Step 'Firmware: compile'
  $out = "$certs\builds\$Unit\out"
  & $cli compile --fqbn $fqbn --build-path $out $sketch 2>&1 | Select-Object -Last 2
  if ($LASTEXITCODE -ne 0) { throw 'compile failed' }
}
if ($Flash) {
  Step "Board on ${Port}: erase, then upload (close any serial monitor on $Port first)"
  if (-not $esptool) { throw 'esptool not found (Arduino ESP32 core not installed?)' }
  & $esptool.FullName --port $Port erase-flash 2>&1 | Select-Object -Last 1
  if ($LASTEXITCODE -ne 0) { throw "erase failed: is the board on $Port and the port free?" }
  & $cli upload --fqbn $fqbn -p $Port --input-dir $out $sketch 2>&1 | Select-Object -Last 1
  if ($LASTEXITCODE -ne 0) { throw 'upload failed' }
  Write-Host '  flashed'
}

# --- 5. watchdog ---
if (-not $NoWatch) {
  Step 'Watchdog: add the unit'
  $cfg = (Run-Aws lambda get-function-configuration --function-name smoke-alert-watch --region $r --query Environment --output json) | ConvertFrom-Json -AsHashtable
  $vars = $cfg.Variables
  $list = @(($vars.UNITS -split ',') | ForEach-Object { $_.Trim() } | Where-Object { $_ })
  if ($list -contains $Unit) { Write-Host '  already watched' }
  else {
    $vars.UNITS = (@($list) + $Unit) -join ','
    $tmp = Join-Path ([IO.Path]::GetTempPath()) "sa-newunit-env.json"
    [IO.File]::WriteAllText($tmp, (@{ Variables = $vars } | ConvertTo-Json -Compress))
    Run-Aws lambda update-function-configuration --function-name smoke-alert-watch --environment "file://$tmp" --region $r --query LastModified --output text | Out-Null
    Remove-Item $tmp
    Write-Host "  watching: $($vars.UNITS)"
  }
}

Step 'Done. Next (SETUP.md part A, from step 5):'
Write-Host "  - SIM in, aerials on, power up. Serial should show: MQTT connected to AWS IoT as $Unit"
Write-Host "  - Telegram should show: Unit started (via 4G data)"
Write-Host "  - Wi-Fi: send WIFISETUP, join the unit's hotspot from a phone, pick the network"
Write-Host "  - Then the end-to-end checks in SETUP.md"
