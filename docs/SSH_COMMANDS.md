# Remote SSH command allowlist

`services/ssh_metrics.py` runs only these fixed commands via `exec_command` (no user-controlled shell interpolation):

| Key | Command |
| --- | --- |
| `uptime_probe` | `cat /proc/uptime` |
| `stat` | `head -n1 /proc/stat` |
| `meminfo` | `grep -E '^(MemTotal\|MemAvailable):' /proc/meminfo` |
| `net_dev` | `cat /proc/net/dev` |
| `tcp` | `cat /proc/net/tcp` |
| `udp` | `cat /proc/net/udp` |

**Demo note:** Paramiko `AutoAddPolicy` accepts unknown host keys automatically. Use only on trusted lab hosts.