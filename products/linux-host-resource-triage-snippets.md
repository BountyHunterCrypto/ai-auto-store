# Linux Process, Port & Disk Triage Shell Snippets (.sh)

## Port, Socket & Connection Triage (ss, lsof, netstat)

```sh
# All listening TCP/UDP sockets with owning PID/process (fast, netlink-based)
ss -tulpn

# Exact port lookup (replace 8080) without DNS/service resolution
ss -lptn 'sport = :8080'
ss -apn 'sport = :8080 or dport = :8080'

# lsof equivalents (slower on high socket counts; -nP disables DNS/port name lookup)
lsof -nP -iTCP -sTCP:LISTEN
lsof -nP -i :8080

# Legacy netstat fallback (minimal images / older distros)
netstat -tulpn
netstat -anp | grep ':8080 '

# Socket state distribution (spot TIME_WAIT storms or CLOSE_WAIT leaks)
ss -tan | awk 'NR>1 {print $1}' | sort | uniq -c | sort -rn

# Inspect CLOSE_WAIT sockets + owning PIDs (app failing to close() sockets)
ss -tanp state close-wait

# Ephemeral port exhaustion check (used vs available range)
cat /proc/sys/net/ipv4/ip_local_port_range
ss -tan | awk 'NR>1 {print $4}' | awk -F: '{print $NF}' | sort -u | wc -l

# Inspect network namespace of a container/process by PID
nsenter -t <PID> -n ss -tulpn
```

## CPU, Memory & OOM Killer Diagnostics (ps, vmstat, dmesg)

```sh
# Top 20 CPU consumers (RSS in KB; -ww avoids truncation)
ps -eo pid,ppid,user:15,%cpu,%mem,rss:10,vsz:10,stat,comm --sort=-%cpu | head -n 21

# Top 20 memory consumers (sorted by physical RSS)
ps -eo pid,ppid,user:15,%mem,rss:10,vsz:10,stat,args --sort=-rss | head -n 21

# Find Zombie (Z) and Uninterruptible Sleep / I/O-blocked (D) processes + kernel wait channel
ps -eo pid,ppid,stat,wchan:24,comm | awk 'NR==1 || $3 ~ /[DZ]/'

# Per-thread CPU breakdown for a hot process
ps -T -p <PID> -o pid,spid,psr,%cpu,stat,comm --sort=-%cpu | head -n 20

# Live CPU queue, memory, swap, and I/O wait (1s interval, 10 samples; skip row 1 boot averages)
# Watch: r (> vCPU count = CPU saturation), b (I/O blocked), si/so (active swapping), wa (I/O wait %)
vmstat -SM 1 10

# Kernel OOM killer events with human timestamps (requires CAP_SYSLOG / root on host)
dmesg -T | grep -iE 'killed process|out of memory|oom-killer|invoked oom'
dmesg -T | grep -i -B 15 -A 5 'Killed process'

# Systemd journal fallback for OOM events
journalctl -k --since "24 hours ago" | grep -iE 'killed process|oom|out of memory'

# Container / cgroup v2 memory limits, current usage, and OOM kill counter
cat /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory.events 2>/dev/null

# Container / cgroup v1 memory usage and OOM failcnt fallback
cat /sys/fs/cgroup/memory/memory.usage_in_bytes /sys/fs/cgroup/memory/memory.limit_in_bytes /sys/fs/cgroup/memory/memory.failcnt 2>/dev/null
```

## Disk Space, Inode & Deleted-Open-File Recovery (df, du, lsof +L1)

```sh
# Filesystem capacity and types (exclude tmpfs/squashfs noise)
df -hT -x tmpfs -x devtmpfs -x squashfs

# Inode exhaustion check (100% IUse% causes "No space left on device" even with free GBs)
df -i -x tmpfs -x devtmpfs -x squashfs

# Top-level directory sizes on root mount (-x stays on single filesystem, avoids /proc,/sys,/mnt)
du -xhd1 / 2>/dev/null | sort -rh | head -n 20

# Deep directory scan on target path (e.g., /var)
du -xh --max-depth=3 /var 2>/dev/null | sort -rh | head -n 25

# Largest individual files on current filesystem (>100MB)
find / -xdev -type f -size +100M -printf '%s\t%p\n' 2>/dev/null | sort -nr | head -n 25 | numfmt --to=iec --field=1

# Find deleted files still held open by processes (classic df vs du mismatch)
lsof +L1 -nP | awk 'NR==1 || $7 > 1048576' | sort -k7 -rn

# Procfs fallback when lsof is missing (lists PID, FD, and deleted target)
ls -l /proc/[0-9]*/fd/* 2>/dev/null | grep '(deleted)'

# Recover an unlinked open file before killing/restarting the process
cp /proc/<PID>/fd/<FD> /tmp/recovered_file

# Reclaim disk space immediately WITHOUT restarting the process (truncates inode to 0 bytes)
: > /proc/<PID>/fd/<FD>
```

## Disk I/O & Systemd Service Failure Inspection (iostat, iotop, journalctl)

```sh
# Extended block device stats (1s interval, 5 samples; skip first boot-summary block)
# Watch: r_await/w_await (ms latency), aqu-sz (queue depth), %util (>80% = saturation on single-queue)
iostat -xz 1 5

# Live per-process disk I/O (accumulated, active processes only)
iotop -aoP

# Non-interactive sysstat fallback for per-process I/O (when iotop is unavailable)
pidstat -d 1 5

# List all failed systemd units
systemctl --failed --no-pager

# Inspect service crash state, exit code, restart count, and cgroup PIDs
systemctl status <SERVICE> -l --no-pager
systemctl show <SERVICE> -p MainPID,ExecMainCode,ExecMainStatus,NRestarts,MemoryCurrent,TasksCurrent

# Tail live logs for a unit; jump to recent errors with catalog explanations
journalctl -u <SERVICE> -f
journalctl -xeu <SERVICE> --no-pager

# Filter unit logs by time window and priority (err..emerg)
journalctl -u <SERVICE> -p err..emerg --since "2 hours ago" --no-pager

# Inspect logs across previous boot (after host reboot/kernel panic)
journalctl -b -1 -p warning..emerg --no-pager

# Check journal disk consumption and safely reclaim space
journalctl --disk-usage
journalctl --vacuum-size=200M
```

## Copy-Paste Sourceable Shell Helper Functions (triage_port, triage_oom, triage_unlinked)

```sh
# Source into current shell: source triage_helpers.sh (or add to ~/.bashrc / ~/.zshrc)

triage_port() {
  local port="$1"
  if [ -z "$port" ]; then
    echo "Usage: triage_port <port>" >&2
    return 1
  fi
  echo "=== Socket Table (port $port) ==="
  if command -v ss >/dev/null 2>&1; then
    ss -apn "sport = :$port or dport = :$port"
  elif command -v netstat >/dev/null 2>&1; then
    netstat -anp 2>/dev/null | grep -E ":$port\b"
  fi
  if command -v lsof >/dev/null 2>&1; then
    echo "=== Open FDs (lsof) ==="
    lsof -nP -i ":$port" 2>/dev/null
  elif command -v fuser >/dev/null 2>&1; then
    echo "=== Owning PIDs (fuser) ==="
    fuser -v "$port/tcp" "$port/udp" 2>&1
  fi
}

triage_oom() {
  local since="${1:-24 hours ago}"
  echo "=== Kernel / Journal OOM Events ==="
  if dmesg -T >/dev/null 2>&1; then
    dmesg -T | grep -iE 'killed process|out of memory|oom-killer|oom_reaper' | tail -n 30
  elif command -v journalctl >/dev/null 2>&1; then
    journalctl -k --since "$since" --no-pager | grep -iE 'killed process|out of memory|oom' | tail -n 30
  else
    echo "dmesg/journalctl unavailable or unprivileged." >&2
  fi
  if [ -r /sys/fs/cgroup/memory.events ]; then
    echo "=== Cgroup v2 Memory Events ==="
    cat /sys/fs/cgroup/memory.events
  elif [ -r /sys/fs/cgroup/memory/memory.oom_control ]; then
    echo "=== Cgroup v1 OOM Control ==="
    cat /sys/fs/cgroup/memory/memory.oom_control
  fi
  echo "=== Top 10 RSS Consumers ==="
  ps -eo pid,ppid,user:12,%mem,rss:10,stat,comm --sort=-rss | head -n 11
}

triage_unlinked() {
  local min_mb="${1:-10}"
  local min_bytes=$((min_mb * 1048576))
  echo "=== Deleted Open Files (>= ${min_mb}MB) ==="
  if command -v lsof >/dev/null 2>&1; then
    lsof +L1 -nP 2>/dev/null | awk -v min="$min_bytes" 'NR==1 || ($7 ~ /^[0-9]+$/ && $7 >= min)' | sort -k7 -rn
  else
    echo "lsof missing; scanning /proc/*/fd (sizes via stat -L):"
    local fd target size pid fdnum comm
    for fd in /proc/[0-9]*/fd/*; do
      target=$(readlink "$fd" 2>/dev/null) || continue
      case "$target" in
        *"(deleted)")
          size=$(stat -Lc '%s' "$fd" 2>/dev/null || echo 0)
          if [ "$size" -ge "$min_bytes" ]; then
            pid="${fd#/proc/}"; pid="${pid%%/*}"
            fdnum="${fd##*/}"
            comm=$(cat "/proc/$pid/comm" 2>/dev/null || echo "?")
            printf "PID=%-7s COMM=%-16s FD=%-5s SIZE=%-12s TARGET=%s\n" "$pid" "$comm" "$fdnum" "$size" "$target"
          fi
          ;;
      esac
    done
  fi
  echo "Hint: Truncate in place without restart: : > /proc/<PID>/fd/<FD>"
}
```
