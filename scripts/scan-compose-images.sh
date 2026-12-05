#!/usr/bin/env bash
set -euo pipefail

# Supply Compose options such as -p NAME to scan the exact images from that build.
images=$(docker compose "$@" config --images)
reports=$(mktemp -d)
trap 'rmdir "$reports" 2>/dev/null || true' EXIT
result=0

while IFS= read -r image; do
  [[ -n "$image" ]] || continue
  printf '\nImage: %s\n' "$image"
  report="$reports/report.json"
  if trivy image --image-src docker --scanners vuln --format json --output "$report" "$image"; then
    jq -r '
      [.Results[]? | .Vulnerabilities[]?] as $v
      | ("Findings: " + ($v | length | tostring)),
        ($v[] | [.Severity, .VulnerabilityID, .PkgName, .InstalledVersion, (.FixedVersion // "")] | @tsv)
    ' "$report"
    if jq -e 'any(.Results[]? | .Vulnerabilities[]?; .Severity == "CRITICAL" or .Severity == "HIGH")' "$report" >/dev/null; then
      result=1
    fi
  else
    result=1
  fi
  if [[ -f "$report" ]]; then
    unlink "$report"
  fi
done <<< "$images"

exit "$result"
