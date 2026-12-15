#!/usr/bin/env bash
# Option 2 (no Tunnel): only allow Cloudflare IP ranges to reach ports 80/443.
#
# Docker publishes ports through iptables NAT *before* ufw's INPUT rules, so ufw
# cannot block them. Rules for published container ports must go in DOCKER-USER.
# Run as root, at boot and daily (cron) to pick up range changes:
#   0 4 * * * /opt/wagtail/scripts/cloudflare-ips.sh >> /var/log/cf-ips.log 2>&1
set -euo pipefail
CHAIN=CLOUDFLARE-ONLY
IFACE=${EXT_IFACE:-eth0}
PORTS=${PORTS:-80,443}

V4=$(curl -fsS https://www.cloudflare.com/ips-v4)
V6=$(curl -fsS https://www.cloudflare.com/ips-v6)
[ -n "$V4" ] || { echo "empty IPv4 list, aborting"; exit 1; }

apply() {  # $1 = iptables | ip6tables, $2 = ranges
  local ipt=$1 ranges=$2
  $ipt -N "$CHAIN" 2>/dev/null || $ipt -F "$CHAIN"
  for r in $ranges; do $ipt -A "$CHAIN" -s "$r" -j RETURN; done
  $ipt -A "$CHAIN" -j DROP
  # Jump from DOCKER-USER for new inbound connections on the public interface + web ports.
  $ipt -D DOCKER-USER -i "$IFACE" -p tcp -m multiport --dports "$PORTS" -m conntrack --ctstate NEW -j "$CHAIN" 2>/dev/null || true
  $ipt -I DOCKER-USER -i "$IFACE" -p tcp -m multiport --dports "$PORTS" -m conntrack --ctstate NEW -j "$CHAIN"
}

apply iptables "$V4"
if command -v ip6tables >/dev/null && ip6tables -L DOCKER-USER >/dev/null 2>&1; then apply ip6tables "$V6"; fi

# Also print the ranges for Traefik's forwardedHeaders.trustedIPs
echo "$V4 $V6" | tr ' ' '\n' > /etc/traefik-cloudflare-ips.txt
echo "[$(date -Is)] Cloudflare-only rules applied ($(echo "$V4" | wc -l) v4 ranges)"
