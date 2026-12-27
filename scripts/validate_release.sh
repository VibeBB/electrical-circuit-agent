#!/usr/bin/env bash
set -euo pipefail

fail() {
  printf '::error::%s\n' "$1" >&2
  exit 1
}

[[ "$GITHUB_EVENT_NAME" == push && "$GITHUB_REF" == "refs/tags/$GITHUB_REF_NAME" ]] ||
  fail "Expected a tag push"
jq -es 'length == 1 and .[0].deleted == false' "$GITHUB_EVENT_PATH" >/dev/null ||
  fail "Expected a non-deletion tag push"
commit=$(git rev-parse --verify "$GITHUB_REF^{commit}") || fail "Tag must name a commit"
[[ "$commit" == "$(git rev-parse HEAD)" &&
   "$commit" == "$(git rev-parse "$GITHUB_SHA^{commit}")" ]] ||
  fail "Tag, event, and checkout must resolve to the same commit"
git merge-base --is-ancestor "$commit" refs/remotes/origin/main ||
  fail "Tagged commit is not in main history"
remote_refs=$(git ls-remote --exit-code origin "$GITHUB_REF" "$GITHUB_REF^{}") ||
  fail "Cannot resolve the remote tag"
remote_commit=$(awk -v ref="$GITHUB_REF" '
  $2 == ref { tag = $1 }
  $2 == ref "^{}" { peeled = $1 }
  END { if (tag != "") print (peeled != "" ? peeled : tag) }
' <<< "$remote_refs")
[[ "$commit" == "$remote_commit" ]] ||
  fail "Remote tag and checkout must resolve to the same commit"

endpoint="repos/$GITHUB_REPOSITORY/environments/production"
gh api "$endpoint" | jq -e '
  .can_admins_bypass == false and
  .deployment_branch_policy.protected_branches == false and
  .deployment_branch_policy.custom_branch_policies == true and
  any(.protection_rules[]; .type == "required_reviewers" and
    (.reviewers | type == "array" and length > 0))
' >/dev/null || fail "production must require reviewers and disallow administrator bypass"
gh api --paginate --slurp "$endpoint/deployment-branch-policies?per_page=100" | jq -e '
  length > 0 and all(.[]; .branch_policies | type == "array") and
  ([.[].branch_policies[] | {type, name}] == [{type: "tag", name: "v*"}])
' >/dev/null || fail "production must allow only the v* tag policy"
releases_json=$(gh api --paginate --slurp "repos/$GITHUB_REPOSITORY/releases?per_page=100") ||
  fail "Cannot query GitHub Releases for $GITHUB_REPOSITORY"
jq -e 'length > 0 and all(.[]; type == "array") and all(.[][]; .tag_name | type == "string")' <<< "$releases_json" >/dev/null ||
  fail "Cannot confirm there is no existing Release for $GITHUB_REF_NAME (unexpected API payload)"
rc=0
jq -e --arg tag "$GITHUB_REF_NAME" 'any(.[][]; .tag_name == $tag)' <<< "$releases_json" >/dev/null || rc=$?
if [ "$rc" -eq 0 ]; then
  fail "Release $GITHUB_REF_NAME already exists"
elif [ "$rc" -ne 1 ]; then
  fail "Cannot confirm there is no existing Release for $GITHUB_REF_NAME (jq exit $rc)"
fi

python3 -m scripts.validate_release_candidate "$@"
