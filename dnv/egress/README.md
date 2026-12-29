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