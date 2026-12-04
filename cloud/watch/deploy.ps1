# Smoke Alert watchdog (us-east-1). Safe to re-run. Creates or updates:
#   IAM     inline policy watch-access on smoke-alert-ingest-role (read device shadows)
#           (it already has: the secret, smoke-alert-tests read/write, iot:SearchIndex)
#   Lambda  smoke-alert-watch   cloud/watch/index.mjs
#   Rule    smoke-alert-watch-hourly  EventBridge rate(1 hour) -> the Lambda
$ErrorActionPreference = 'Continue'
$r = 'us-east-1'; $acct = '112204437014'; $role = 'smoke-alert-ingest-role'; $fn = 'smoke-alert-watch'
$endpoint = 'a1r41kptqxpcmm-ats.iot.us-east-1.amazonaws.com'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$tmp = Join-Path ([IO.Path]::GetTempPath()) 'sa-watch'; New-Item -ItemType Directory -Force $tmp | Out-Null

$pol = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"iot:GetThingShadow","Resource":"arn:aws:iot:' + $r + ':' + $acct + ':thing/smoke-alert-*"}]}'
[IO.File]::WriteAllText("$tmp\policy.json", $pol)
aws iam put-role-policy --role-name $role --policy-name watch-access --policy-document "file://$tmp\policy.json"
$roleArn = aws iam get-role --role-name $role --query Role.Arn --output text

Copy-Item "$here\index.mjs" $tmp -Force
$zip = "$tmp\watch.zip"; Remove-Item $zip -ErrorAction SilentlyContinue
Compress-Archive -Path "$tmp\index.mjs" -DestinationPath $zip   # one file at the root
$exists = aws lambda get-function --function-name $fn --region $r --query Configuration.FunctionArn --output text 2>$null
if ($exists) {
  aws lambda update-function-code --function-name $fn --zip-file "fileb://$zip" --region $r --query LastModified --output text
} else {
  aws lambda create-function --function-name $fn --runtime nodejs20.x --handler index.handler --role $roleArn `
    --zip-file "fileb://$zip" --timeout 30 --memory-size 256 `
    --environment "Variables={IOT_ENDPOINT=$endpoint,TESTS_TABLE=smoke-alert-tests,UNITS=smoke-alert-bench-01}" --region $r --query FunctionArn --output text
  aws lambda wait function-active-v2 --function-name $fn --region $r
}

$rule = 'smoke-alert-watch-hourly'
$ruleArn = aws events put-rule --name $rule --schedule-expression 'rate(1 hour)' --region $r --query RuleArn --output text
aws lambda add-permission --function-name $fn --statement-id events-hourly --action lambda:InvokeFunction `
  --principal events.amazonaws.com --source-arn $ruleArn --region $r 2>$null | Out-Null
aws events put-targets --rule $rule --targets "Id=1,Arn=arn:aws:lambda:${r}:${acct}:function:$fn" --region $r --query FailedEntryCount --output text
Write-Host "rule: $ruleArn"
