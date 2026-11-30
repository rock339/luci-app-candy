#!/bin/sh
# Static checks for luci-app-candy.
# Requires: node, jq, shellcheck and gettext (msgfmt).

set -eu

ROOT=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"

printf '==> JavaScript syntax\n'
for file in htdocs/luci-static/resources/*.js htdocs/luci-static/resources/view/candy/*.js; do
	[ -f "$file" ] || continue
	node --check "$file"
done

printf '==> JSON syntax\n'
for file in root/usr/share/luci/menu.d/*.json root/usr/share/rpcd/acl.d/*.json; do
	[ -f "$file" ] || continue
	jq empty "$file"
done

printf '==> Shell syntax\n'
for file in candy-go/files/candy.init candy-go/files/candy.uci-defaults \
	root/usr/libexec/candy-logtail scripts/check.sh; do
	sh -n "$file"
done

printf '==> ShellCheck\n'
shellcheck -s sh -e SC2096,SC2154 \
	candy-go/files/candy.init \
	candy-go/files/candy.uci-defaults \
	root/usr/libexec/candy-logtail \
	scripts/check.sh

printf '==> Gettext catalog\n'
msgfmt -c -o /dev/null po/zh_Hans/candy.po

printf 'All checks passed.\n'
