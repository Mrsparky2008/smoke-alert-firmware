# Smoke Alert inspection link (us-east-1). Safe to re-run. Creates or updates:
#   DynamoDB  smoke-alert-tests                 links (CODE#), unit reports (UNIT#), records (REPORT#)
#   S3        smoke-alert-tests-<account>       recordings and photos, private
#   IAM       inline policy on smoke-alert-ingest-role (this Lambda shares that role)
#   Lambda    smoke-alert-inspect + a public function URL (the code in each link is the key)
$ErrorActionPreference = 'Continue'
$r = 'us-east-1'; $acct = '112204437014'; $role = 'smoke-alert-ingest-role'; $fn = 'smoke-alert-inspect'
$table = 'smoke-alert-tests'; $bucket = "smoke-alert-tests-$acct"
$endpoint = 'a1r41kptqxpcmm-ats.iot.us-east-1.amazonaws.com'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$tmp = Join-Path ([IO.Path]::GetTempPath()) 'sa-inspect'; New-Item -ItemType Directory -Force $tmp | Out-Null

# --- table ---
$has = aws dynamodb describe-table --table-name $table --region $r --query Table.TableArn --output text 2>$null
if (-not $has) {
  aws dynamodb create-table --table-name $table --attribute-definitions AttributeName=pk,AttributeType=S AttributeName=sk,AttributeType=S `
    --key-schema AttributeName=pk,KeyType=HASH AttributeName=sk,KeyType=RANGE --billing-mode PAY_PER_REQUEST --region $r --query TableDescription.TableArn --output text
  aws dynamodb wait table-exists --table-name $table --region $r
  aws dynamodb update-time-to-live --table-name $table --time-to-live-specification "Enabled=true,AttributeName=ttl" --region $r | Out-Null
}
Write-Host "table: $table"

# --- bucket (private) ---
aws s3api head-bucket --bucket $bucket 2>$null
if ($LASTEXITCODE -ne 0) {
  aws s3api create-bucket --bucket $bucket --region $r | Out-Null
  aws s3api put-public-access-block --bucket $bucket --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
}
Write-Host "bucket: $bucket"

# --- permissions (shared role) ---
$pol = @{ Version = '2012-10-17'; Statement = @(
  @{ Effect = 'Allow'; Action = @('dynamodb:GetItem', 'dynamodb:PutItem', 'dynamodb:Query'); Resource = "arn:aws:dynamodb:${r}:${acct}:table/$table" },
  @{ Effect = 'Allow'; Action = 'iot:Publish'; Resource = "arn:aws:iot:${r}:${acct}:topic/smokealert/*/cmd" },
  @{ Effect = 'Allow'; Action = 'iot:SearchIndex'; Resource = "arn:aws:iot:${r}:${acct}:index/AWS_Things" },
  @{ Effect = 'Allow'; Action = @('s3:GetObject', 's3:PutObject'); Resource = "arn:aws:s3:::$bucket/*" }
) } | ConvertTo-Json -Depth 5 -Compress
[IO.File]::WriteAllText("$tmp\policy.json", $pol)
aws iam put-role-policy --role-name $role --policy-name inspect-access --policy-document "file://$tmp\policy.json"
$roleArn = aws iam get-role --role-name $role --query Role.Arn --output text

# --- lambda: three flat files at the zip root ---
Copy-Item "$here\index.mjs", "$here\page.html" $tmp -Force
Copy-Item "$here\..\test-page\t3.mjs" $tmp -Force
$zip = "$tmp\inspect.zip"; Remove-Item $zip -ErrorAction SilentlyContinue
Compress-Archive -Path "$tmp\index.mjs", "$tmp\page.html", "$tmp\t3.mjs" -DestinationPath $zip
$exists = aws lambda get-function --function-name $fn --region $r --query Configuration.FunctionArn --output text 2>$null
if ($exists) {
  aws lambda update-function-code --function-name $fn --zip-file "fileb://$zip" --region $r --query LastModified --output text
} else {
  aws lambda create-function --function-name $fn --runtime nodejs20.x --handler index.handler --role $roleArn `
    --zip-file "fileb://$zip" --timeout 30 --memory-size 512 `
    --environment "Variables={TESTS_TABLE=$table,TESTS_BUCKET=$bucket,IOT_ENDPOINT=$endpoint}" --region $r --query FunctionArn --output text
  aws lambda wait function-active-v2 --function-name $fn --region $r
}

# --- public URL ---
$url = aws lambda get-function-url-config --function-name $fn --region $r --query FunctionUrl --output text 2>$null
if (-not $url) {
  $url = aws lambda create-function-url-config --function-name $fn --auth-type NONE --region $r --query FunctionUrl --output text
  aws lambda add-permission --function-name $fn --statement-id public-url --action lambda:InvokeFunctionUrl `
    --principal '*' --function-url-auth-type NONE --region $r | Out-Null
  aws lambda add-permission --function-name $fn --statement-id public-url-invoke --action lambda:InvokeFunction `
    --principal '*' --invoked-via-function-url --region $r 2>$null | Out-Null
}
Write-Host "url: $url"

# --- the phone uploads recordings straight to the bucket (presigned PUT), so the bucket
#     must accept a PUT from the page's own address and nowhere else ---
$origin = $url.TrimEnd('/')
$cors = @{ CORSRules = @(@{ AllowedOrigins = @($origin); AllowedMethods = @('PUT'); AllowedHeaders = @('content-type'); MaxAgeSeconds = 3000 }) } | ConvertTo-Json -Depth 5 -Compress
[IO.File]::WriteAllText("$tmp\cors.json", $cors)
aws s3api put-bucket-cors --bucket $bucket --cors-configuration "file://$tmp\cors.json"
Write-Host "cors: PUT from $origin"
