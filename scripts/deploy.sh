#!/bin/bash
# Deploys the backend and the web app. Sign in first with `aws login`.
# Optional: COORDINATOR_EMAIL=name@example.org scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."
export SAM_CLI_TELEMETRY=0 PYTHONWARNINGS=ignore
STACK=pala-alert  # The first working name. Renaming a stack would rebuild everything.
REGION="$(aws configure get region)"

python3.12 -m unittest discover -s tests
eval "$(aws configure export-credentials --format env)"
sam build
options=()
if [ -n "${COORDINATOR_EMAIL:-}" ]; then options+=("CoordinatorEmail=$COORDINATOR_EMAIL"); fi
if [ -n "${CONNECT_INSTANCE:-}" ]; then
  options+=("ConnectInstance=$CONNECT_INSTANCE" "ConnectFlow=${CONNECT_FLOW:?}" "ConnectFrom=${CONNECT_FROM:?}"
    "TestPhone=${TEST_PHONE:?}" "TestFarmer=${TEST_FARMER:?}")
fi
if [ "${#options[@]}" -gt 0 ]; then options=(--parameter-overrides "${options[@]}"); fi
sam deploy --stack-name "$STACK" --region "$REGION" --resolve-s3 --capabilities CAPABILITY_IAM \
  --no-confirm-changeset --no-fail-on-empty-changeset --tags project=pala-alert ${options[@]+"${options[@]}"}

output() {
  aws cloudformation describe-stacks --stack-name "$STACK" --region "$REGION" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
site="$(mktemp -d)"
trap 'rm -rf "$site"' EXIT
cp -R web "$site/web"
echo "self.PALA_API = \"$(output ApiUrl)\";" > "$site/web/config.js"
(cd "$site/web" && zip -qr ../site.zip .)

app="$(output AmplifyAppId)"
read -r job upload <<< "$(aws amplify create-deployment --app-id "$app" --branch-name main --region "$REGION" \
  --query '[jobId,zipUploadUrl]' --output text)"
curl -fsS -H "Content-Type: application/zip" -T "$site/site.zip" "$upload"
aws amplify start-deployment --app-id "$app" --branch-name main --job-id "$job" --region "$REGION" > /dev/null
while true; do
  status="$(aws amplify get-job --app-id "$app" --branch-name main --job-id "$job" --region "$REGION" \
    --query job.summary.status --output text)"
  case "$status" in
    SUCCEED) break ;;
    FAILED|CANCELLED) echo "Web deployment $status"; exit 1 ;;
  esac
  sleep 3
done
echo "Farmer app:    $(output AppUrl)"
echo "KVK dashboard: $(output AppUrl)/kvk.html"
