# Send a command to a unit over its data link. The reply shows in the Contractors Telegram.
#
#   pwsh -File sendcmd.ps1 -Unit smoke-alert-0002 -Cmd STATUS
#   pwsh -File sendcmd.ps1 -Unit smoke-alert-0002 -Cmd WIFISETUP
#
# Goes over 4G unless -Wifi. Commands sent this way run as admin. The list:
#   STATUS, PING, LIST, TEST (test alert), ALARMTEST [s] (press the alarm's TEST),
#   WIFISETUP (setup hotspot, 10 min), WIFIFORGET, WIFIOFF [min], TESTMODE [min], USAGE
param([Parameter(Mandatory)][string]$Unit, [Parameter(Mandatory)][string]$Cmd, [switch]$Wifi)
$topic = if ($Wifi) { "smokealert/$Unit-wifi/cmd" } else { "smokealert/$Unit/cmd" }
aws iot-data publish --topic $topic --qos 1 --cli-binary-format raw-in-base64-out --payload $Cmd `
  --endpoint-url https://a1r41kptqxpcmm-ats.iot.us-east-1.amazonaws.com --region us-east-1
if ($LASTEXITCODE -eq 0) { Write-Host "Sent '$Cmd' to $topic. Watch Telegram for the reply." }
