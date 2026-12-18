#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000/api/v1}"
USERNAME="${API_USERNAME:?Set API_USERNAME to a test account}"
PASSWORD="${API_PASSWORD:?Set API_PASSWORD to the test account password}"

TOKEN="$(curl --fail --silent --show-error -X POST "${BASE_URL}/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "username=${USERNAME}" \
  --data-urlencode "password=${PASSWORD}" | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')"

curl --fail --silent --show-error "${BASE_URL}/obras/" \
  -H "Authorization: Bearer ${TOKEN}"
printf '\n'