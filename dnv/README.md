# DNV Agent Egress Isolation

This directory contains tools for isolating agent containers and controlling their network egress.

## Components

### mitmproxy-egress.py
Forward proxy addon that blocks all outbound traffic except to allowlisted domains. Logs all requests for audit.

**Usage:**
```bash
# Run with default allowlist path (/etc/dnv/allowlist.json)
uv run mitmproxy-egress.py

# Run with custom allowlist path
uv run mitmproxy-egress.py /path/to/allowlist.json
```

### allowlist.json
JSON configuration file listing allowed domains. Supports wildcard subdomains (e.g., `*.npmjs.org`).

**Format:**
```json
{
  "allowed_domains": [
    "registry.npmjs.org",
    "*.github.com",
    "index.crates.io"
  ]
}
```

### profiles-sample.kdl
Sample dnv profiles showing how to configure:
- **egress-proxy**: Sidecar container running mitmproxy
- **agents**: Isolated agent container routing egress through the proxy

## Setup

### 1. Create Internal Network
```bash
podman network create --internal agent-internal
```

The `--internal` flag creates a network with no gateway, preventing direct egress to host/LAN/VPN.

### 2. Add Profiles to dnv.kdl
Copy the profiles from `profiles-sample.kdl` to your `~/.config/dnv.kdl` (or `~/code/neelabalan/dotfiles/.config/dnv.kdl`).

### 3. Start the Proxy Sidecar
```bash
dnv spin --profile egress-proxy --name egress-proxy
```

**Note:** The dnv tool currently starts containers with `bash`. To run the mitmproxy script, you'll need to either:
- Modify the dnv tool to support custom commands
- Use the integration code to override the command when spinning up the sidecar

### 4. Start the Agent Container
```bash
dnv spin --profile agents --name agent
```

The agent container will:
- Run on the isolated `agent-internal` network (no direct egress)
- Route all HTTP/HTTPS traffic through the proxy via environment variables
- Be unable to reach host/LAN/VPN services directly

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│ Host                                                     │
│                                                          │
│  ┌──────────────────────────────────────────────────┐  │
│  │ agent-internal network (no gateway)              │  │
│  │                                                  │  │
│  │  ┌────────────┐         ┌──────────────────┐   │  │
│  │  │   agent    │────────▶│  egress-proxy    │   │  │
│  │  │ container  │         │  (mitmproxy)     │   │  │
│  │  └────────────┘         └──────────────────┘   │  │
│  │                            │                    │  │
│  └────────────────────────────┼────────────────────┘  │
│                               │                        │
│                               ▼                        │
│                    ┌──────────────────┐                │
│                    │  bridge network  │                │
│                    │  (external)      │                │
│                    └──────────────────┘                │
│                               │                        │
└───────────────────────────────┼────────────────────────┘
                                │
                                ▼
                        ┌──────────────┐
                        │  Internet    │
                        │  (allowlisted│
                        │   domains)   │
                        └──────────────┘
```

## Security Properties

1. **Default-deny egress**: Agent cannot make direct outbound connections
2. **Allowlist enforcement**: Only domains in `allowlist.json` are reachable
3. **Audit logging**: All requests (allowed and blocked) are logged
4. **Network isolation**: Agent on internal network with no gateway
5. **No host/LAN/VPN access**: Internal network prevents access to local services

## Notes

- The `ai-net` network for llama-cpp should be used by a separate gateway profile (not included here)
- The gateway connects to `ai-net` and forwards requests to llama-cpp on the host
- The agent connects to the gateway, not directly to `ai-net`
- TLS inspection is enabled (`block_tls=true`) to inspect HTTPS traffic