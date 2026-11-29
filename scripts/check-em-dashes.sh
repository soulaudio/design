#!/bin/sh
# House style: no em dashes in prose or comments. Use a comma where one joined
# clauses, a colon where it introduced an explanation, or parentheses.
#
# Enforced because it does not hold on its own: a swept tree grows them back one
# PR at a time. A rule nothing checks is a rule that decays. (En dashes in
# ranges like A-Z / 0-9 are fine, this only flags the em dash.)
#
# Run with no arguments to check the whole tree.
set -eu

offenders=$(
	git grep -I -n -- '—' \
		| grep -v '^scripts/check-em-dashes.sh:' \
		|| true
)

if [ -n "$offenders" ]; then
	echo "em dashes found. Use a comma, a colon, or parentheses instead:" >&2
	echo "$offenders" >&2
	echo >&2
	echo "If one is a deliberate glyph rather than punctuation, add it to the" >&2
	echo "allow list in scripts/check-em-dashes.sh and say why." >&2
	exit 1
fi
