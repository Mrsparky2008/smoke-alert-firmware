# Makes one inspection link: .\newtest.ps1 -Unit smoke-alert-bench-01 -Site "Bench test" -State NSW -Alarms "Hallway","Bedroom"
# Prints the link. Each link is good for one test record. (The portal will do this; this is the bench version.)
param(
  [string]$Unit = 'smoke-alert-bench-01',
  [string]$Site = 'Bench test',
  [ValidateSet('NSW', 'QLD')][string]$State = 'NSW',
  [string[]]$Alarms = @('Bench alarm'),
  [string]$Contact = ''
)
$r = 'us-east-1'
$bytes = New-Object byte[] 16; [Security.Cryptography.RandomNumberGenerator]::Fill($bytes); $code = -join ($bytes | ForEach-Object { $_.ToString('x2') })
$data = @{ unit = $Unit; site = $Site; state = $State; alarms = $Alarms; contact = $Contact; createdAt = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() } | ConvertTo-Json -Compress
$item = @{ pk = @{ S = "CODE#$code" }; sk = @{ S = 'META' }; data = @{ S = $data } } | ConvertTo-Json -Compress -Depth 4
# ASCII only: the AWS CLI on Windows can't read a file:// param holding non-ASCII bytes.
$item = [regex]::Replace($item, '[^\x00-\x7F]', { param($m) '\u{0:x4}' -f [int][char]$m.Value })
$f = Join-Path ([IO.Path]::GetTempPath()) 'sa-newtest.json'; [IO.File]::WriteAllText($f, $item)
aws dynamodb put-item --table-name smoke-alert-tests --item "file://$f" --region $r
Remove-Item $f
$url = aws lambda get-function-url-config --function-name smoke-alert-inspect --region $r --query FunctionUrl --output text
"$($url.TrimEnd('/'))/?c=$code"
