# One-off setup for the Smoke Alert back end (us-east-1). Safe to re-run: it updates
# what already exists. Creates:
#   IAM role  smoke-alert-ingest-role   CloudWatch logs + READ of the one secret mr-sparky/portal
#             + PutItem on the one table below
#   DynamoDB  smoke-alert-seen          event ids seen in the last day (drops the second copy)
#   Lambda    smoke-alert-ingest        cloud/ingest/index.mjs
#   IoT rules smoke_alert_events        smokealert/<unit>/events  -> Lambda
#             smoke_alert_presence      AWS connect/disconnect for smoke-alert-* -> Lambda (offline alerts)
$ErrorActionPreference = 'Stop'
$r = 'us-east-1'; $acct = '112204437014'; $role = 'smoke-alert-ingest-role'; $fn = 'smoke-alert-ingest'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$tmp = [IO.Path]::GetTempPath()

$secArn = aws secretsmanager describe-secret --secret-id mr-sparky/portal --region $r --query ARN --output text

# --- role ---
$trust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
[IO.File]::WriteAllText("$tmp\sa-trust.json", $trust)
$roleArn = aws iam get-role --role-name $role --query Role.Arn --output text 2>$null
if (-not $roleArn) {
  $roleArn = aws iam create-role --role-name $role --assume-role-policy-document "file://$tmp\sa-trust.json" --query Role.Arn --output text
  Start-Sleep 12   # a new role takes a few seconds before Lambda will accept it
}
aws iam attach-role-policy --role-name $role --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
[IO.File]::WriteAllText("$tmp\sa-inline.json", '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"secretsmanager:GetSecretValue","Resource":"' + $secArn + '"}]}')
aws iam put-role-policy --role-name $role --policy-name read-portal-secret --policy-document "file://$tmp\sa-inline.json"
Write-Host "role: $roleArn"

# --- dedup table: one row per event id, gone after a day (dual connection sends each event twice) ---
$seen = 'smoke-alert-seen'
$has = aws dynamodb describe-table --table-name $seen --region $r --query Table.TableArn --output text 2>$null
if (-not $has) {
  aws dynamodb create-table --table-name $seen --attribute-definitions AttributeName=pk,AttributeType=S `
    --key-schema AttributeName=pk,KeyType=HASH --billing-mode PAY_PER_REQUEST --region $r --query TableDescription.TableArn --output text
  aws dynamodb wait table-exists --table-name $seen --region $r
  aws dynamodb update-time-to-live --table-name $seen --time-to-live-specification "Enabled=true,AttributeName=ttl" --region $r | Out-Null
}
[IO.File]::WriteAllText("$tmp\sa-seen.json", '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"dynamodb:PutItem","Resource":"arn:aws:dynamodb:' + $r + ':' + $acct + ':table/' + $seen + '"}]}')
aws iam put-role-policy --role-name $role --policy-name write-seen-table --policy-document "file://$tmp\sa-seen.json"
Write-Host "table: $seen"

# --- lambda ---
$zip = "$tmp\sa-ingest.zip"; Remove-Item $zip -ErrorAction SilentlyContinue
Compress-Archive -Path "$here\index.mjs" -DestinationPath $zip   # one file at the root: no backslash-path problem
$exists = aws lambda get-function --function-name $fn --region $r --query Configuration.FunctionArn --output text 2>$null
if ($exists) {
  aws lambda update-function-code --function-name $fn --zip-file "fileb://$zip" --region $r --query LastModified --output text
} else {
  aws lambda create-function --function-name $fn --runtime nodejs20.x --handler index.handler --role $roleArn `
    --zip-file "fileb://$zip" --timeout 15 --memory-size 256 `
    --environment "Variables={SECRET_ID=mr-sparky/portal}" --region $r --query FunctionArn --output text
}

# --- hand every kept message on to the Smoke Alert cloud (smoke-alert-api, Sydney): unit register,
#     fleet page, and the offline grace period. Existing variables (ALERT_* etc.) are kept. ---
$cloudFn = 'smoke-alert-api'; $cloudRegion = 'ap-southeast-2'
[IO.File]::WriteAllText("$tmp\sa-cloud.json", '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"lambda:InvokeFunction","Resource":"arn:aws:lambda:' + $cloudRegion + ':' + $acct + ':function:' + $cloudFn + '"}]}')
aws iam put-role-policy --role-name $role --policy-name invoke-smoke-alert-cloud --policy-document "file://$tmp\sa-cloud.json"
aws lambda wait function-updated-v2 --function-name $fn --region $r
$vars = @{}
$cur = aws lambda get-function-configuration --function-name $fn --region $r --query Environment.Variables --output json | ConvertFrom-Json
if ($cur) { $cur.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value } }
$vars['CLOUD_FN'] = $cloudFn; $vars['CLOUD_REGION'] = $cloudRegion
[IO.File]::WriteAllText("$tmp\sa-env.json", (@{ Variables = $vars } | ConvertTo-Json -Compress))
aws lambda update-function-configuration --function-name $fn --environment "file://$tmp\sa-env.json" --region $r --query LastModified --output text
Write-Host "forwards to: $cloudFn ($cloudRegion)"
$fnArn = "arn:aws:lambda:${r}:${acct}:function:$fn"

# --- IoT rules ---
function Put-Rule($name, $sql) {
  $payload = @{ sql = $sql; awsIotSqlVersion = '2016-03-23'; ruleDisabled = $false; actions = @(@{ lambda = @{ functionArn = $fnArn } }) } | ConvertTo-Json -Depth 5 -Compress
  [IO.File]::WriteAllText("$tmp\sa-rule.json", $payload)
  $has = aws iot get-topic-rule --rule-name $name --region $r --query ruleArn --output text 2>$null
  if ($has) { aws iot replace-topic-rule --rule-name $name --topic-rule-payload "file://$tmp\sa-rule.json" --region $r }
  else      { aws iot create-topic-rule  --rule-name $name --topic-rule-payload "file://$tmp\sa-rule.json" --region $r }
  aws lambda add-permission --function-name $fn --statement-id "iot-$name" --action lambda:InvokeFunction `
    --principal iot.amazonaws.com --source-arn "arn:aws:iot:${r}:${acct}:rule/$name" --region $r 2>$null | Out-Null
  Write-Host "rule: $name"
}
Put-Rule 'smoke_alert_events'   "SELECT * FROM 'smokealert/+/events'"
Put-Rule 'smoke_alert_presence' "SELECT * FROM '`$aws/events/presence/+/+' WHERE startswith(clientId, 'smoke-alert-')"
Write-Host "done"
