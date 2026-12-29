#!/usr/bin/env -S uv run --script
# /// script
# requires-python = "==3.13.*"
# dependencies = [
#     "mitmproxy==10.4.2",
# ]
# ///

import json
import os
import pathlib
import sys
from dataclasses import dataclass, field

from mitmproxy import ctx, http


@dataclass
class EgressFilter:
    allowlist: set[str] = field(default_factory=set)
    request_count: int = 0
    block_count: int = 0

    def load(self, loader) -> None:
        allowlist_path = os.environ.get("DNV_ALLOWLIST_PATH", "/etc/dnv/allowlist.json")
        path = pathlib.Path(allowlist_path)

        if not path.exists():
            ctx.log.error(f"Allowlist file not found: {allowlist_path}")
            return

        try:
            with open(path) as f:
                data = json.load(f)
                self.allowlist = set(data.get("allowed_domains", []))
            ctx.log.info(f"Loaded {len(self.allowlist)} allowlist entries from {allowlist_path}")
        except (json.JSONDecodeError, OSError) as e:
            ctx.log.error(f"Failed to load allowlist: {e}")

    def is_allowed(self, host: str) -> bool:
        host = host.lower()

        if host in self.allowlist:
            return True

        for allowed in self.allowlist:
            if allowed.startswith("*."):
                domain = allowed[2:]
                if host == domain or host.endswith("." + domain):
                    return True

        return False

    def request(self, flow: http.HTTPFlow) -> None:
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
        if flow.response is not None:
            ctx.log.info(
                f"RESPONSE {flow.response.status_code} "
                f"from {flow.request.host} "
                f"({len(flow.response.content)} bytes)"
            )

    def error(self, flow: http.HTTPFlow) -> None:
        ctx.log.error(
            f"ERROR connecting to {flow.request.host}: {flow.error.reply}"
        )


addons = [EgressFilter()]


def run() -> None:
    from mitmproxy.tools.main import mitmdump

    allowlist_path = sys.argv[1] if len(sys.argv) > 1 else "/etc/dnv/allowlist.json"

    os.environ["DNV_ALLOWLIST_PATH"] = allowlist_path

    mitmdump([
        "--listen-host", "0.0.0.0",
        "--listen-port", "8080",
        "--set", "block_tls=true",
        "-s", __file__,
    ])


if __name__ == "__main__":
    run()