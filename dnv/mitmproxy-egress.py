#!/usr/bin/env -S uv run --script
# /// script
# requires-python = "==3.13.*"
# dependencies = [
#     "mitmproxy==10.4.2",
# ]
# ///
"""
Egress-filtering forward proxy addon for dnv agent containers.

Blocks all outbound traffic except to allowlisted domains.
Logs all requests (allowed and blocked) for audit.

This is a mitmproxy addon. Run with:
    mitmdump --listen-host 0.0.0.0 --listen-port 8080 -s mitmproxy-egress.py

Or use the provided run() function to start the proxy programmatically.
"""

import json
import pathlib
import sys
from dataclasses import dataclass, field

from mitmproxy import ctx, http


@dataclass
class EgressFilter:
    """Addon that blocks egress to non-allowlisted hosts and logs requests."""

    allowlist: set[str] = field(default_factory=set)
    request_count: int = 0
    block_count: int = 0

    def load(self, loader) -> None:
        """Load allowlist from JSON config file."""
        import os

        allowlist_path = os.environ.get("DNV_ALLOWLIST_PATH", "/etc/dnv/allowlist.json")
        path = pathlib.Path(allowlist_path)

        if not path.exists():
            ctx.log.error(f"Allowlist file not found: {allowlist_path}")
            ctx.log.error("Starting with empty allowlist - all egress will be blocked")
            return

        try:
            with open(path) as f:
                data = json.load(f)
                self.allowlist = set(data.get("allowed_domains", []))
            ctx.log.info(f"Loaded {len(self.allowlist)} allowlist entries from {allowlist_path}")
        except (json.JSONDecodeError, OSError) as e:
            ctx.log.error(f"Failed to load allowlist: {e}")
            ctx.log.error("Starting with empty allowlist - all egress will be blocked")

    def is_allowed(self, host: str) -> bool:
        """Check if host is in the allowlist (supports wildcard subdomains)."""
        host = host.lower()

        # Exact match
        if host in self.allowlist:
            return True

        # Wildcard subdomain match (*.example.com matches sub.example.com)
        for allowed in self.allowlist:
            if allowed.startswith("*."):
                domain = allowed[2:]
                if host == domain or host.endswith("." + domain):
                    return True

        return False

    def request(self, flow: http.HTTPFlow) -> None:
        """Handle request: block if not allowlisted, log all requests."""
        self.request_count += 1
        host = flow.request.host
        method = flow.request.method
        path = flow.request.path

        if not self.is_allowed(host):
            self.block_count += 1
            ctx.log.warn(
                f"BLOCKED [{self.block_count}/{self.request_count}] "
                f"{method} {host}{path}"
            )
            flow.response = http.Response.make(
                403,
                b"Egress blocked by dnv policy\n",
                {"Content-Type": "text/plain"},
            )
        else:
            ctx.log.info(
                f"ALLOWED [{self.request_count}] {method} {host}{path}"
            )

    def response(self, flow: http.HTTPFlow) -> None:
        """Log response status for allowed requests."""
        if flow.response is not None:
            ctx.log.info(
                f"RESPONSE {flow.response.status_code} "
                f"from {flow.request.host} "
                f"({len(flow.response.content)} bytes)"
            )

    def error(self, flow: http.HTTPFlow) -> None:
        """Log connection errors."""
        ctx.log.error(
            f"ERROR connecting to {flow.request.host}: {flow.error.reply}"
        )


# mitmproxy addon entry point
addons = [EgressFilter()]


def run() -> None:
    """Run the egress-filtering forward proxy programmatically."""
    from mitmproxy.tools.main import mitmdump

    allowlist_path = sys.argv[1] if len(sys.argv) > 1 else "/etc/dnv/allowlist.json"

    print("=" * 60)
    print("dnv egress-filtering forward proxy")
    print(f"Allowlist: {allowlist_path}")
    print("Listening on: 0.0.0.0:8080")
    print("=" * 60)

    # Set allowlist path via environment variable
    import os
    os.environ["DNV_ALLOWLIST_PATH"] = allowlist_path

    mitmdump([
        "--listen-host", "0.0.0.0",
        "--listen-port", "8080",
        "--set", "block_tls=true",
        "-s", __file__,
    ])


if __name__ == "__main__":
    run()