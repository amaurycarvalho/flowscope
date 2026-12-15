#!/usr/bin/env bash
set -euo pipefail

if ! command -v gh >/dev/null 2>&1; then
  echo "ERROR: the GitHub CLI (gh) is required." >&2
  exit 1
fi

REPO="${1:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}"
MAIN_RULESET_NAME="main-protection"
TAG_PROTECTION_RULESET_NAME="release-tags-protection"
TAG_CREATION_RULESET_NAME="release-tag-creation"
LEGACY_RULESET_NAME="Protect main - Require PR"

echo "Applying repository policy to $REPO"

gh api --method PATCH "repos/$REPO" \
  -F allow_squash_merge=true \
  -F allow_merge_commit=false \
  -F allow_rebase_merge=false \
  -F allow_auto_merge=false \
  -F delete_branch_on_merge=true >/dev/null
echo "  ✓ Squash-only merges, auto-merge disabled, branches deleted on merge"

LEGACY_IDS="$(
  gh api "repos/$REPO/rulesets" \
    --jq ".[] | select(.name == \"$LEGACY_RULESET_NAME\") | .id" || true
)"
if [ -n "$LEGACY_IDS" ]; then
  while IFS= read -r legacy_id; do
    [ -z "$legacy_id" ] && continue
    gh api --method DELETE "repos/$REPO/rulesets/$legacy_id" >/dev/null
    echo "  ✓ Legacy ruleset $LEGACY_RULESET_NAME removed (id $legacy_id)"
  done <<<"$LEGACY_IDS"
else
  echo "  ✓ Legacy ruleset $LEGACY_RULESET_NAME absent"
fi

MAIN_PAYLOAD="$(mktemp)"
TAG_PROTECTION_PAYLOAD="$(mktemp)"
TAG_CREATION_PAYLOAD="$(mktemp)"
trap 'rm -f "$MAIN_PAYLOAD" "$TAG_PROTECTION_PAYLOAD" "$TAG_CREATION_PAYLOAD"' EXIT

cat >"$MAIN_PAYLOAD" <<'JSON'
{
  "name": "main-protection",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": {
    "ref_name": {
      "include": ["refs/heads/main"],
      "exclude": []
    }
  },
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    { "type": "required_linear_history" },
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "require_extra_approval_for_unattributed_changes": false,
        "required_review_thread_resolution": true,
        "allowed_merge_methods": ["squash"]
      }
    },
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "do_not_enforce_on_create": false,
        "required_status_checks": [
          { "context": "commit-lint" },
          { "context": "quality-gate (3.12)" },
          { "context": "quality-gate (3.13)" }
        ]
      }
    }
  ]
}
JSON

RELEASE_APP_ID="${RELEASE_APP_ID:-}"
if [ -z "$RELEASE_APP_ID" ]; then
  RELEASE_APP_ID="$(
    gh api "repos/$REPO/environments/release-automation/variables/RELEASE_APP_ID" \
      --jq .value 2>/dev/null || true
  )"
fi

cat >"$TAG_PROTECTION_PAYLOAD" <<'JSON'
{
  "name": "release-tags-protection",
  "target": "tag",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": {
    "ref_name": {
      "include": ["refs/tags/v*"],
      "exclude": []
    }
  },
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" }
  ]
}
JSON

TAG_CREATION_NOTE="creation restriction pending RELEASE_APP_ID"
if [[ "$RELEASE_APP_ID" =~ ^[0-9]+$ ]]; then
  cat >"$TAG_CREATION_PAYLOAD" <<JSON
{
  "name": "$TAG_CREATION_RULESET_NAME",
  "target": "tag",
  "enforcement": "active",
  "bypass_actors": [
    {
      "actor_id": $RELEASE_APP_ID,
      "actor_type": "Integration",
      "bypass_mode": "always"
    }
  ],
  "conditions": {
    "ref_name": {
      "include": ["refs/tags/v*"],
      "exclude": []
    }
  },
  "rules": [
    { "type": "creation" }
  ]
}
JSON
  TAG_CREATION_NOTE="creation restricted to GitHub App $RELEASE_APP_ID"
fi

upsert_ruleset() {
  local name="$1"
  local payload="$2"
  local ruleset_id
  ruleset_id="$(
    gh api "repos/$REPO/rulesets" \
      --jq ".[] | select(.name == \"$name\") | .id" \
      | head -n1 || true
  )"
  if [ -n "$ruleset_id" ]; then
    gh api --method PUT "repos/$REPO/rulesets/$ruleset_id" --input "$payload" >/dev/null
    echo "  ✓ Ruleset $name updated (id $ruleset_id)"
  else
    gh api --method POST "repos/$REPO/rulesets" --input "$payload" >/dev/null
    echo "  ✓ Ruleset $name created"
  fi
}

upsert_ruleset "$MAIN_RULESET_NAME" "$MAIN_PAYLOAD"
upsert_ruleset "$TAG_PROTECTION_RULESET_NAME" "$TAG_PROTECTION_PAYLOAD"
echo "  ✓ Tag protection v* (deletion/non-fast-forward, no bypass) active"
if [[ "$RELEASE_APP_ID" =~ ^[0-9]+$ ]]; then
  upsert_ruleset "$TAG_CREATION_RULESET_NAME" "$TAG_CREATION_PAYLOAD"
fi
echo "  ✓ Tag creation protection v* ($TAG_CREATION_NOTE)"

echo
echo "Repository policy applied. Configure the release-automation environment with"
echo "RELEASE_APP_CLIENT_ID and RELEASE_APP_ID variables and RELEASE_APP_PRIVATE_KEY"
echo "secret for the GitHub App."
