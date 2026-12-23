#!/bin/bash
set -e
# 1. private cable to the Windows 7 PC: static, no gateway, no IPv6, never a default route
nmcli con delete hplc-link 2>/dev/null || true
nmcli con add type ethernet ifname eth0 con-name hplc-link ipv4.method manual ipv4.addresses 192.168.77.1/24 \
  ipv4.never-default yes ipv4.gateway "" ipv6.method disabled connection.autoconnect yes connection.autoconnect-priority 50
nmcli con modify "Wired connection 1" connection.autoconnect no 2>/dev/null || true
# 2. never route between the cable and the campus
cat > /etc/sysctl.d/99-hplc-noforward.conf <<'S'
net.ipv4.ip_forward = 0
net.ipv6.conf.all.forwarding = 0
S
/usr/sbin/sysctl --system >/dev/null
ufw default deny routed
# 3. shared folder, only for the PC on the cable
apt-get -y install samba
id hplc >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin hplc
usermod -aG hplc "${SUDO_USER:?run with sudo from your own account}"
mkdir -p /srv/hplc/comm /srv/hplc/data /srv/hplc/macros
chown -R hplc:hplc /srv/hplc; chmod -R 2775 /srv/hplc
cat > /etc/samba/smb.conf <<'S'
[global]
   workgroup = WORKGROUP
   server role = standalone server
   interfaces = lo eth0
   bind interfaces only = yes
   hosts allow = 127.0.0.1 192.168.77.2
   hosts deny = ALL
   server min protocol = SMB2_02
   disable netbios = yes
   smb ports = 445
   map to guest = never
   log level = 1
   load printers = no
   printing = bsd
   printcap name = /dev/null
   disable spoolss = yes
[hplc]
   path = /srv/hplc
   valid users = hplc
   force user = hplc
   force group = hplc
   read only = no
   create mask = 0664
   directory mask = 2775
   oplocks = no
   level2 oplocks = no
S
testparm -s >/dev/null
systemctl disable --now nmbd 2>/dev/null || true
systemctl enable --now smbd
install -m 755 "$(dirname "$0")/90-smbd-eth0" /etc/NetworkManager/dispatcher.d/90-smbd-eth0
ufw allow in on eth0 from 192.168.77.2 to any port 445 proto tcp
echo "== done =="; nmcli -t -f NAME,DEVICE con show --active; ufw status | head -12; sysctl net.ipv4.ip_forward
