#!/usr/bin/env bash
# Step 4b: listings pipeline (S3 + generator Lambda + 12-hour schedule + alarms).
# Read it before running. Creates new resources only; it never touches re-agent's env vars or secrets.
#
#   ALERT_EMAIL=you@example.com bash infra/listings-pipeline.sh
#
# Re-running fails on resources that already exist (by design: nothing is silently overwritten).
set -euo pipefail

: "${ALERT_EMAIL:?set ALERT_EMAIL (kept out of the repo)}"
PROFILE=re-agent-admin
REGION=us-east-1
ACCOUNT=$(aws sts get-caller-identity --profile $PROFILE --query Account --output text)
BUCKET=re-agent-listings-$ACCOUNT
KEY=listings.json
GEN_FN=re-agent-listings-generator
GEN_ROLE=re-agent-listings-generator
SCHED_ROLE=re-agent-listings-scheduler
AGENT_FN=re-agent
ZIP=build/re-agent.zip
AWS="aws --profile $PROFILE --region $REGION"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

[ -f "$ZIP" ] || { echo "build first: python scripts/build_lambda.py"; exit 1; }
SINK=$($AWS lambda get-function-configuration --function-name $AGENT_FN --query 'Environment.Variables.AUDIT_SINK' --output text)
echo "agent AUDIT_SINK=$SINK (generator will use the same)"
[ "$SINK" = "stdout" ] || { echo "expected AUDIT_SINK=stdout on $AGENT_FN; stopping"; exit 1; }

echo "== 1. bucket: private, versioned, encrypted, TLS-only, old versions expire after 30 days"
$AWS s3api create-bucket --bucket $BUCKET >/dev/null
$AWS s3api put-public-access-block --bucket $BUCKET --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
$AWS s3api put-bucket-ownership-controls --bucket $BUCKET --ownership-controls 'Rules=[{ObjectOwnership=BucketOwnerEnforced}]'
$AWS s3api put-bucket-versioning --bucket $BUCKET --versioning-configuration Status=Enabled
$AWS s3api put-bucket-encryption --bucket $BUCKET --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
cat > $TMP/bucket-policy.json <<JSON
{"Version":"2012-10-17","Statement":[{"Sid":"TLSOnly","Effect":"Deny","Principal":"*","Action":"s3:*",
 "Resource":["arn:aws:s3:::$BUCKET","arn:aws:s3:::$BUCKET/*"],"Condition":{"Bool":{"aws:SecureTransport":"false"}}}]}
JSON
$AWS s3api put-bucket-policy --bucket $BUCKET --policy file://$TMP/bucket-policy.json
$AWS s3api put-bucket-lifecycle-configuration --bucket $BUCKET --lifecycle-configuration \
  '{"Rules":[{"ID":"expire-old-versions","Status":"Enabled","Filter":{},"NoncurrentVersionExpiration":{"NoncurrentDays":30}}]}'

echo "== 2. generator role: read/write ONE object, list only that key (so a missing file reads as 404), its own logs"
cat > $TMP/lambda-trust.json <<JSON
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}
JSON
GEN_ROLE_ARN=$($AWS iam create-role --role-name $GEN_ROLE --assume-role-policy-document file://$TMP/lambda-trust.json --query Role.Arn --output text)
cat > $TMP/gen-policy.json <<JSON
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":["s3:GetObject","s3:PutObject"],"Resource":"arn:aws:s3:::$BUCKET/$KEY"},
 {"Effect":"Allow","Action":"s3:ListBucket","Resource":"arn:aws:s3:::$BUCKET","Condition":{"StringEquals":{"s3:prefix":"$KEY"}}},
 {"Effect":"Allow","Action":["logs:CreateLogStream","logs:PutLogEvents"],
  "Resource":"arn:aws:logs:$REGION:$ACCOUNT:log-group:/aws/lambda/$GEN_FN:*"}]}
JSON
$AWS iam put-role-policy --role-name $GEN_ROLE --policy-name listings-object-only --policy-document file://$TMP/gen-policy.json
$AWS logs create-log-group --log-group-name /aws/lambda/$GEN_FN
$AWS logs put-retention-policy --log-group-name /aws/lambda/$GEN_FN --retention-in-days 30
echo "   waiting for the new role to propagate..."; sleep 15

echo "== 3. generator Lambda (same zip, handler src.generator.handler, never runs twice at once)"
GEN_ARN=$($AWS lambda create-function --function-name $GEN_FN --runtime python3.12 --architectures arm64 \
  --handler src.generator.handler --role "$GEN_ROLE_ARN" --zip-file fileb://$ZIP --timeout 60 --memory-size 512 \
  --environment "Variables={LISTINGS_BUCKET=$BUCKET,LISTINGS_KEY=$KEY,AUDIT_SINK=stdout,DATA_MODE=mock}" \
  --query FunctionArn --output text)
$AWS lambda wait function-active-v2 --function-name $GEN_FN
$AWS lambda put-function-concurrency --function-name $GEN_FN --reserved-concurrent-executions 1 >/dev/null \
  || echo "   note: account concurrency limit too low to reserve 1; skipped (the 12-hour schedule never overlaps runs)"

echo "== 4. schedule: every 12 hours, via a role that can invoke only the generator"
cat > $TMP/sched-trust.json <<JSON
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"scheduler.amazonaws.com"},"Action":"sts:AssumeRole",
 "Condition":{"StringEquals":{"aws:SourceAccount":"$ACCOUNT"}}}]}
JSON
SCHED_ROLE_ARN=$($AWS iam create-role --role-name $SCHED_ROLE --assume-role-policy-document file://$TMP/sched-trust.json --query Role.Arn --output text)
cat > $TMP/sched-policy.json <<JSON
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"lambda:InvokeFunction","Resource":"$GEN_ARN"}]}
JSON
$AWS iam put-role-policy --role-name $SCHED_ROLE --policy-name invoke-generator-only --policy-document file://$TMP/sched-policy.json
sleep 10
$AWS scheduler create-schedule --name re-agent-listings-12h --schedule-expression "rate(12 hours)" \
  --flexible-time-window Mode=OFF \
  --target "{\"Arn\":\"$GEN_ARN\",\"RoleArn\":\"$SCHED_ROLE_ARN\",\"RetryPolicy\":{\"MaximumRetryAttempts\":2}}" \
  --query ScheduleArn --output text

echo "== 5. alerts to $ALERT_EMAIL (confirm the subscription email AWS sends you)"
TOPIC=$($AWS sns create-topic --name re-agent-alerts --query TopicArn --output text)
$AWS sns subscribe --topic-arn $TOPIC --protocol email --notification-endpoint "$ALERT_EMAIL" >/dev/null
# a) the agent hit a tool error or fell back to the bundled listings
$AWS logs put-metric-filter --log-group-name /aws/lambda/$AGENT_FN --filter-name tool-errors \
  --filter-pattern '{ ($.event = "tool_error") || ($.event = "listings_fallback") }' \
  --metric-transformations metricName=ToolErrors,metricNamespace=ReAgent,metricValue=1,defaultValue=0
$AWS cloudwatch put-metric-alarm --alarm-name re-agent-tool-errors --namespace ReAgent --metric-name ToolErrors \
  --statistic Sum --period 300 --evaluation-periods 1 --threshold 1 --comparison-operator GreaterThanOrEqualToThreshold \
  --treat-missing-data notBreaching --alarm-actions $TOPIC
# b) a generator run failed
$AWS cloudwatch put-metric-alarm --alarm-name re-agent-generator-errors --namespace AWS/Lambda --metric-name Errors \
  --dimensions Name=FunctionName,Value=$GEN_FN --statistic Sum --period 3600 --evaluation-periods 1 --threshold 1 \
  --comparison-operator GreaterThanOrEqualToThreshold --treat-missing-data notBreaching --alarm-actions $TOPIC
# c) nothing published for 24 hours (schedule stopped, role broken...): listings would go stale
$AWS logs put-metric-filter --log-group-name /aws/lambda/$GEN_FN --filter-name published \
  --filter-pattern '{ $.event = "listings_published" }' \
  --metric-transformations metricName=ListingsPublished,metricNamespace=ReAgent,metricValue=1,defaultValue=0
$AWS cloudwatch put-metric-alarm --alarm-name re-agent-listings-stale --namespace ReAgent --metric-name ListingsPublished \
  --statistic Sum --period 86400 --evaluation-periods 1 --threshold 1 --comparison-operator LessThanThreshold \
  --treat-missing-data breaching --alarm-actions $TOPIC

echo "== 6. first publish (seeds from the bundled mock file)"
$AWS lambda invoke --function-name $GEN_FN --cli-binary-format raw-in-base64-out --payload '{}' $TMP/out.json \
  --query '{status:StatusCode, error:FunctionError}' --output json
cat $TMP/out.json; echo
$AWS s3api head-object --bucket $BUCKET --key $KEY --query '{size:ContentLength, type:ContentType, version:VersionId}' --output json

AGENT_ROLE=$($AWS lambda get-function-configuration --function-name $AGENT_FN --query Role --output text | awk -F/ '{print $NF}')
cat <<NEXT

Done. Remaining, on purpose by hand:
 1. Agent read access (no secrets involved), run:
    $AWS iam put-role-policy --role-name $AGENT_ROLE --policy-name read-listings-object \\
      --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"s3:GetObject","Resource":"arn:aws:s3:::$BUCKET/$KEY"}]}'
 2. Console -> Lambda -> $AGENT_FN -> Configuration -> Environment variables -> Edit -> ADD (don't replace):
      LISTINGS_BUCKET = $BUCKET
      LISTINGS_KEY    = $KEY
 3. Click the confirmation link AWS emailed to $ALERT_EMAIL.
NEXT
