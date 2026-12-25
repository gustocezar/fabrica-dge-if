#!/usr/bin/env bash
# secrets-scanner hook
# Triggered: sessionEnd
# Effect:    scans files modified during the Copilot session for known
#            secret patterns. Prints findings to stderr; exits 0 by default
#            (informational at session end; set SECRETS_SCAN_STRICT=1 to block;
#            CI uses pinned gitleaks with fetch-depth: 0).
#
# Configuration (env vars):
#   SECRETS_SCAN_BASE_REF      git ref to diff against (default: origin/main)
#   SECRETS_SCAN_QUIET         if "1", silent unless findings (default 1)
#   SECRETS_SCAN_STRICT        if "1", exit 1 when findings exist (default 0)
#   SECRETS_SCAN_EXCLUDE       exclude regex (default: vendor/test fixtures)

set -euo pipefail

BASE_REF="${SECRETS_SCAN_BASE_REF:-origin/main}"
QUIET="${SECRETS_SCAN_QUIET:-1}"
STRICT="${SECRETS_SCAN_STRICT:-0}"
EXCLUDE="${SECRETS_SCAN_EXCLUDE:-vendor/|node_modules/|\.venv/|\.git/|\.copilot-mem/|tests/fixtures/}"

# Find changed files (handles push-to-main where BASE_REF == HEAD)
get_changed_files() {
    if git rev-parse --git-dir &>/dev/null; then
        local effective_base="$BASE_REF"
        local head_sha base_sha
        head_sha=$(git rev-parse HEAD 2>/dev/null || true)
        base_sha=$(git rev-parse "$BASE_REF" 2>/dev/null || true)
        if [[ -n "$head_sha" && "$head_sha" == "$base_sha" ]]; then
            if git rev-parse HEAD~1 &>/dev/null; then
                effective_base="HEAD~1"
            fi
        fi
        {
            git diff --name-only --diff-filter=ACMRT "$effective_base" 2>/dev/null || true
            git diff --name-only --diff-filter=ACMRT 2>/dev/null || true
            git diff --cached --name-only --diff-filter=ACMRT 2>/dev/null || true
        } | sort -u | grep -v -E "$EXCLUDE" || true
    else
        find . -type f -not -path '*/\.*' | grep -v -E "$EXCLUDE" || true
    fi
}

# Patterns separated by ASCII Unit Separator (0x1F) so regex '|' alternations are never truncated
SEP=$'\x1f'
PATTERNS=(
    "sk-ant-[a-zA-Z0-9_-]{40,}${SEP}LLM provider API key (sk-ant prefix)${SEP}CRITICAL"
    "sk-proj-[a-zA-Z0-9_-]{40,}${SEP}LLM provider project API key (sk-proj prefix)${SEP}CRITICAL"
    "(^|[^a-zA-Z0-9])sk-[a-zA-Z0-9]{40,}${SEP}Possible LLM provider legacy key (sk- prefix)${SEP}HIGH"
    "ghp_[a-zA-Z0-9]{36,}${SEP}GitHub Personal Access Token (classic)${SEP}CRITICAL"
    "gho_[a-zA-Z0-9]{36,}${SEP}GitHub OAuth token${SEP}CRITICAL"
    "ghu_[a-zA-Z0-9]{36,}${SEP}GitHub user-to-server token${SEP}CRITICAL"
    "ghs_[a-zA-Z0-9]{36,}${SEP}GitHub server-to-server token${SEP}CRITICAL"
    "ghr_[a-zA-Z0-9]{36,}${SEP}GitHub refresh token${SEP}CRITICAL"
    "github_pat_[a-zA-Z0-9_]{82}${SEP}GitHub fine-grained PAT${SEP}CRITICAL"
    "(^|[^a-zA-Z0-9])AKIA[A-Z0-9]{16}${SEP}AWS Access Key ID${SEP}CRITICAL"
    "(^|[^a-zA-Z0-9])ASIA[A-Z0-9]{16}${SEP}AWS Temporary Access Key${SEP}HIGH"
    "aws_secret_access_key[[:space:]]*=[[:space:]]*[A-Za-z0-9/+=]{40}${SEP}AWS Secret Access Key${SEP}CRITICAL"
    "AccountKey=[A-Za-z0-9+/=]{60,}${SEP}Azure Storage Account Key${SEP}CRITICAL"
    "DefaultEndpointsProtocol=https;AccountName=${SEP}Azure Storage Connection String${SEP}HIGH"
    "SharedAccessKey=[A-Za-z0-9+/=]{40,}${SEP}Azure Service Bus / Event Hub key${SEP}CRITICAL"
    "mongodb(\+srv)?://[^/[:space:]]+:[^@[:space:]]+@${SEP}MongoDB connection string with credentials${SEP}CRITICAL"
    "postgres(ql)?://[^/[:space:]]+:[^@[:space:]]+@${SEP}Postgres connection string with credentials${SEP}CRITICAL"
    "mysql://[^/[:space:]]+:[^@[:space:]]+@${SEP}MySQL connection string with credentials${SEP}CRITICAL"
    "eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}${SEP}JWT (verify intent — may be public)${SEP}MEDIUM"
    "-----BEGIN (RSA |EC |DSA |OPENSSH |PRIVATE) KEY-----${SEP}Private key${SEP}CRITICAL"
    "(api[_-]?key|password|passwd|pwd|secret|token)[\"'[:space:]]*[:=][[:space:]]*[\"'][^\"'[:space:]]{12,}${SEP}Hardcoded credential${SEP}HIGH"
    "Authorization:[[:space:]]*Bearer[[:space:]]+[A-Za-z0-9._-]{20,}${SEP}Hardcoded Bearer token${SEP}HIGH"
    "Authorization:[[:space:]]*Basic[[:space:]]+[A-Za-z0-9+/=]{20,}${SEP}Hardcoded Basic auth${SEP}HIGH"
)

red()    { printf "\033[31m%s\033[0m" "$*"; }
yellow() { printf "\033[33m%s\033[0m" "$*"; }
muted()  { printf "\033[2m%s\033[0m" "$*"; }

found_count=0
critical_count=0

scan_file() {
    local file="$1"
    [[ ! -f "$file" ]] && return 0

    if file -b --mime "$file" 2>/dev/null | grep -q binary; then
        return 0
    fi

    for pattern_entry in "${PATTERNS[@]}"; do
        IFS="$SEP" read -r pattern desc severity <<< "$pattern_entry"

        if matches=$(grep -nE "$pattern" "$file" 2>/dev/null); then
            while IFS= read -r match; do
                [[ -z "$match" ]] && continue
                found_count=$((found_count + 1))
                [[ "$severity" == "CRITICAL" ]] && critical_count=$((critical_count + 1))

                local line_no=${match%%:*}
                local content=${match#*:}
                local snippet="${content:0:100}"
                [[ ${#content} -gt 100 ]] && snippet="${snippet}..."

                {
                    case "$severity" in
                        CRITICAL) red "  [$severity]" ;;
                        HIGH)     yellow "  [$severity]" ;;
                        *)        printf "  [%s]" "$severity" ;;
                    esac
                    printf " %s\n" "$desc"
                    printf "      %s:%s\n" "$file" "$line_no"
                    muted "      $snippet"
                    printf "\n\n"
                } >&2
            done <<< "$matches"
        fi
    done
}

files=$(get_changed_files)

if [[ -z "$files" ]]; then
    [[ "$QUIET" == "1" ]] || echo "secrets-scanner: no files to scan" >&2
    exit 0
fi

while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    scan_file "$f"
done <<< "$files"

if [[ "$found_count" -eq 0 ]]; then
    [[ "$QUIET" == "1" ]] || echo "✓ secrets-scanner: clean ($(echo "$files" | wc -l | tr -d ' ') files scanned)" >&2
    exit 0
fi

{
    echo
    if [[ "$critical_count" -gt 0 ]]; then
        red "⚠️  SECRETS SCAN: $found_count finding(s), $critical_count CRITICAL"
        printf "\n"
    else
        yellow "⚠️  SECRETS SCAN: $found_count finding(s)"
        printf "\n"
    fi
    echo "    Review the matches above. If a credential leaked:"
    echo "      1. Revoke it at the provider"
    echo "      2. Remove from git history (\`git filter-repo\` or BFG)"
    echo "      3. Rotate any dependent systems"
    echo
} >&2

if [[ "$STRICT" == "1" ]]; then
    exit 1
fi
exit 0
