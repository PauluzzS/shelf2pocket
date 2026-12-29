#!/bin/sh
set -eu
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo 'Run sudo sh install.sh /absolute/path/to/books'; exit 1; }
books=$(realpath -e -- "${1:-/srv/books}")
case "$books" in
  /|/home/*|/root/*|/tmp/*|/var/tmp/*|*[!a-zA-Z0-9_./-]*) echo "Use a permanent directory outside home and temporary directories with no spaces or special characters."; exit 1 ;;
esac
test -d "$books"
/usr/bin/python3 -c 'import requests, lxml.etree'
for path in /usr/local/lib/shelf2pocket /etc/shelf2pocket /var/lib/shelf2pocket /usr/local/bin/shelf2pocket-link /etc/systemd/system/shelf2pocket.service /etc/systemd/system/shelf2pocket.timer; do
  if [ -e "$path" ] || [ -L "$path" ]; then echo "Existing installation found at $path. No changes made."; exit 1; fi
done
if id shelf2pocket >/dev/null 2>&1; then echo 'The shelf2pocket user already exists. Installation stopped.'; exit 1; fi
useradd --system --user-group --home-dir /var/lib/shelf2pocket --shell /usr/sbin/nologin shelf2pocket
install -d -m 700 -o shelf2pocket -g shelf2pocket /var/lib/shelf2pocket
install -d -m 750 -g shelf2pocket /etc/shelf2pocket
install -d -m 755 /usr/local/lib/shelf2pocket
install -m 644 LICENSE src/selection.py src/sync.py /usr/local/lib/shelf2pocket/
install -m 755 bin/shelf2pocket-link /usr/local/bin/
install -m 640 -g shelf2pocket client.example.json /etc/shelf2pocket/client.json
install -m 640 -g shelf2pocket config.example.json /etc/shelf2pocket/config.json
sed -i "s|/srv/books|$books|g" /etc/shelf2pocket/config.json
install -m 644 systemd/shelf2pocket.service systemd/shelf2pocket.timer /etc/systemd/system/
sed -i "s|/srv/books|$books|g" /etc/systemd/system/shelf2pocket.service
systemctl daemon-reload
echo 'Installed. Check read permissions, configure API access and follow the README. The timer is disabled.'
