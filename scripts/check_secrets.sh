#!/usr/bin/env bash
# Secret-scan + path/PII gate: zero findings required.
# Walks an explicit file list so build state (.venv/.git/dist) and this gate's
# own pattern literals are never scanned. Works on BSD and GNU grep.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
SECRET_RE='(ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[bap]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)'
PATH_RE='/Users/[a-z]|/private/|/home/[a-z]'
fail=0

list_files() {
	find . \( -name .venv -o -name .git -o -name dist -o -name node_modules \) -prune -o \
		-type f \( -name '*.py' -o -name '*.toml' -o -name '*.md' -o -name '*.example' \
		-o -name '*.yml' -o -name '*.sh' -o -name '*.json' -o -name '*.ts' -o -name '*.nix' \) \
		! -name 'check_secrets.sh' ! -name 'check_arch.py' -print
}

# scan <regex> <label>: returns 1 when any file matches.
scan() {
	local re="$1" label="$2" f hits found=0
	while IFS= read -r f; do
		if hits="$(grep -En "$re" "$f")"; then
			printf '%s:%s\n' "$f" "$hits" >&2
			found=1
		fi
	done < <(list_files)
	if [ "$found" -ne 0 ]; then
		echo "${label} PRESENT" >&2
		return 1
	fi
	return 0
}

if ! scan "$SECRET_RE" "SECRET FINDINGS"; then
	fail=1
fi
if ! scan "$PATH_RE" "ABSOLUTE-PATH FINDINGS"; then
	fail=1
fi
if [ "$fail" -eq 0 ]; then
	echo "secrets check: ok"
fi
exit "$fail"
