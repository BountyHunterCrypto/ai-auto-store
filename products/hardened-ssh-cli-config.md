# Hardened Developer SSH Config Blueprint (~/.ssh/config)


## Global Security Hardening & Modern Cipher Defaults

OpenSSH evaluates `~/.ssh/config` top-to-bottom on a **first-match-wins** basis. Place specific `Host` blocks at the top of the file and keep this `Host *` catch-all block at the **bottom** so host-specific overrides take precedence.

```sshconfig
Host *
    # Identity & Auth Hardening
    IdentitiesOnly yes
    PubkeyAuthentication yes
    PasswordAuthentication no
    KbdInteractiveAuthentication no
    GSSAPIAuthentication no
    PreferredAuthentications publickey

    # Agent & Credential Isolation
    ForwardAgent no
    ForwardX11 no
    AddKeysToAgent confirm
    IgnoreUnknown UseKeychain
    UseKeychain yes

    # Host Key & Known Hosts Protection
    StrictHostKeyChecking ask
    HashKnownHosts yes
    VisualHostKey no
    UpdateHostKeys yes

    # Modern Cryptographic Primitives (OpenSSH 9.0+ / Post-Quantum KEX)
    HostKeyAlgorithms ssh-ed25519-cert-v01@openssh.com,ssh-ed25519,rsa-sha2-512-cert-v01@openssh.com,rsa-sha2-512
    PubkeyAcceptedAlgorithms ssh-ed25519-cert-v01@openssh.com,ssh-ed25519,rsa-sha2-512-cert-v01@openssh.com,rsa-sha2-512
    KexAlgorithms sntrup761x25519-sha512@openssh.com,curve25519-sha256,curve25519-sha256@libssh.org
    Ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com,aes128-gcm@openssh.com
    MACs hmac-sha2-512-etm@openssh.com,hmac-sha2-256-etm@openssh.com,umac-128-etm@openssh.com
```

* **`IdentitiesOnly yes`**: Prevents SSH from iterating through every key loaded in `ssh-agent`, eliminating `Too many authentication failures` errors and preventing unintended key disclosure to untrusted servers.
* **`ForwardAgent no`**: Blocks remote root users on compromised hosts from hijacking your local `ssh-agent` socket. Use `ProxyJump` instead of agent forwarding.
* **`sntrup761x25519-sha512@openssh.com`**: Hybrid post-quantum key exchange (falls back cleanly to `curve25519-sha256` on older servers; remove the `sntrup761` entry if targeting OpenSSH `< 9.0`).

---

## Connection Multiplexing (ControlMaster) for Instant Reconnects

Reuse a single authenticated TCP/SSH transport across multiple terminal tabs, `scp`/`rsync` transfers, and `git` operations. Create the socket directory first (`mkdir -p ~/.ssh/sockets && chmod 700 ~/.ssh/sockets`).

```sshconfig
Host *
    ControlMaster auto
    ControlPath ~/.ssh/sockets/%C
    ControlPersist 10m
```

* **`%C` Token**: Expands to a SHA-1 hash of `%l%h%p%r` (local host, remote host, port, remote user), preventing Unix domain socket path truncation errors (`104`-byte limit on macOS, `108`-byte limit on Linux).
* **`ControlPersist 10m`**: Keeps the master connection open in the background for 10 minutes after the last session closes.
* **Override for Dedicated Tunnels**: Disable multiplexing (`ControlMaster no`) inside dedicated port-forwarding `Host` blocks so closing a tunnel cleanly terminates the socket without affecting interactive shells.

---

## Multi-Account Git Hosting (GitHub, GitLab, Bitbucket Key Isolation)

Isolate SSH keys per organization and account so work and personal identities never cross-authenticate.

```sshconfig
# --- GitHub (Work) ---
Host github.com-work
    HostName github.com
    User git
    IdentityFile ~/.ssh/id_ed25519_github_work
    IdentitiesOnly yes

# --- GitHub (Personal) ---
Host github.com-personal
    HostName github.com
    User git
    IdentityFile ~/.ssh/id_ed25519_github_personal
    IdentitiesOnly yes

# --- GitLab (Self-Hosted / Work) ---
Host gitlab.corp.internal
    HostName gitlab.corp.internal
    Port 2222
    User git
    IdentityFile ~/.ssh/id_ed25519_gitlab_work
    IdentitiesOnly yes

# --- Bitbucket (Work) ---
Host bitbucket.org-work
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bitbucket_work
    IdentitiesOnly yes
```

**Repository URL Mapping:**
```bash
# Clone using the specific Host alias
git clone git@github.com-work:acme-org/backend-api.git

# Update an existing repository remote
git remote set-url origin git@github.com-personal:username/dotfiles.git
```

**Automatic Directory-Based Identity in `~/.gitconfig`:**
```ini
[includeIf "gitdir:~/work/"]
    path = ~/.gitconfig-work
```
```ini
# ~/.gitconfig-work
[url "git@github.com-work:"]
    insteadOf = git@github.com:
```

---

## Bastion & ProxyJump Templates for Private VPCs

Route traffic through hardened jump hosts without copying private keys onto bastions or enabling `ForwardAgent`.

```sshconfig
# --- Public Bastion / Jump Host ---
Host bastion-prod
    HostName 203.0.113.10
    Port 22
    User ops-jump
    IdentityFile ~/.ssh/id_ed25519_bastion_prod
    IdentitiesOnly yes
    ForwardAgent no
    PermitLocalCommand no

# --- Private VPC Instances (Single-Hop ProxyJump) ---
Host prod-vpc-* 10.20.*.*
    User ubuntu
    IdentityFile ~/.ssh/id_ed25519_prod_nodes
    IdentitiesOnly yes
    ProxyJump bastion-prod

# --- PCI / Restricted Subnet (Multi-Hop ProxyJump) ---
Host pci-db-* 10.99.*.*
    User dbadmin
    IdentityFile ~/.ssh/id_ed25519_pci
    IdentitiesOnly yes
    ProxyJump bastion-prod,10.20.0.5

# --- AWS EC2 via SSM Session Manager (Zero Open Inbound Ports) ---
Host i-* mi-*
    User ec2-user
    IdentityFile ~/.ssh/id_ed25519_aws_ssm
    IdentitiesOnly yes
    ProxyCommand sh -c "aws ssm start-session --target %h --document-name AWS-StartSSHSession --parameters 'portNumber=%p'"
```

* **Pattern Matching**: Combine aliases and CIDR-like patterns (`Host prod-vpc-* 10.20.*.*`) or use `CanonicalizeHostname yes` with `CanonicalDomains internal.corp` for short-name resolution.
* **Host Key Verification**: `ProxyJump` verifies both the bastion's host key and the final private node's host key end-to-end against your local `~/.ssh/known_hosts`.

---

## Local, Remote & Dynamic SOCKS Port-Forwarding Blocks

Bind all forwarded ports explicitly to `127.0.0.1` to prevent exposing internal VPC services on your local network interface.

```sshconfig
# --- Local Port Forward: Private RDS Postgres & Redis via Bastion ---
# Usage: ssh -N tunnel-prod-db
Host tunnel-prod-db
    HostName 203.0.113.10
    User ops-jump
    IdentityFile ~/.ssh/id_ed25519_bastion_prod
    IdentitiesOnly yes
    ControlMaster no
    ExitOnForwardFailure yes
    LocalForward 127.0.0.1:15432 prod-rds.internal:5432
    LocalForward 127.0.0.1:16379 prod-redis.internal:6379

# --- Remote Port Forward: Expose Local Webhook Listener to Staging ---
# Usage: ssh -N tunnel-webhook-dev
Host tunnel-webhook-dev
    HostName staging-gw.example.com
    User deploy
    IdentityFile ~/.ssh/id_ed25519_staging
    IdentitiesOnly yes
    ControlMaster no
    ExitOnForwardFailure yes
    RemoteForward 127.0.0.1:9000 127.0.0.1:3000

# --- Dynamic SOCKS5 Proxy: Access Internal Dashboards (Vault, ArgoCD, Kibana) ---
# Usage: ssh -N socks-prod-vpc  (Configure browser/curl to socks5h://127.0.0.1:1080)
Host socks-prod-vpc
    HostName 203.0.113.10
    User ops-jump
    IdentityFile ~/.ssh/id_ed25519_bastion_prod
    IdentitiesOnly yes
    ControlMaster no
    ExitOnForwardFailure yes
    DynamicForward 127.0.0.1:1080
```

* **`ExitOnForwardFailure yes`**: Forces SSH to abort immediately if the local port is already bound, preventing silent connection to a stale service.
* **`-N` Flag**: Opens the tunnel without spawning a remote shell (`ssh -fN tunnel-prod-db` runs it in the background).

---

## KeepAlive & Timeout Tuning for Unstable Connections

Prevent hung terminals on spotty Wi-Fi, VPN reconnects, or aggressive NAT firewall timeouts.

```sshconfig
Host *
    # Encrypted Application-Layer KeepAlives
    ServerAliveInterval 30
    ServerAliveCountMax 3

    # Disable OS-Level TCP KeepAlives to Survive Brief Drops
    TCPKeepAlive no

    # Fast Failure on Unreachable Hosts
    ConnectTimeout 10
    ConnectionAttempts 2
```

* **`ServerAliveInterval 30` + `ServerAliveCountMax 3`**: Sends an encrypted heartbeat every 30 seconds of inactivity; drops the dead session cleanly after 3 missed responses (`90` seconds total).
* **`TCPKeepAlive no`**: Standard unencrypted TCP keepalives are spoofable and will prematurely kill sessions during brief mobile/Wi-Fi handoffs. Relying on `ServerAlive*` keeps the session resilient across short packet-loss windows.
* **`ConnectTimeout 10`**: Avoids waiting for the OS default (~75–120s) when targeting a stopped cloud instance or wrong security group.

---

## Quick-Reference Verification & Key Permission Commands

```bash
# 1. Enforce strict permissions (SSH refuses keys/config if group/world writable)
mkdir -p ~/.ssh/sockets
chmod 700 ~/.ssh ~/.ssh/sockets
chmod 600 ~/.ssh/config ~/.ssh/id_*
chmod 644 ~/.ssh/*.pub ~/.ssh/known_hosts

# 2. Generate a hardened Ed25519 key with 100 KDF rounds
ssh-keygen -t ed25519 -a 100 -C "dev@acme.com-work" -f ~/.ssh/id_ed25519_github_work

# 3. Inspect effective resolved configuration for a host (dry-run parser)
ssh -G prod-vpc-01 | grep -E "user|hostname|identityfile|proxyjump|controlpath|ciphers"

# 4. Test Git host key isolation & authentication
ssh -T git@github.com-work
ssh -vvv -T git@github.com-work   # Verbose trace for key negotiation debugging

# 5. Manage ControlMaster multiplexed sockets
ssh -O check bastion-prod         # Verify active master socket PID
ssh -O exit bastion-prod          # Terminate background ControlPersist socket

# 6. Audit and rotate known_hosts entries
ssh-keygen -F 203.0.113.10        # Check if host key exists (works with HashKnownHosts yes)
ssh-keygen -R 203.0.113.10        # Remove stale/rotated host key safely
```
