#!/usr/bin/env -S uv run --script
# /// script
# requires-python = "==3.13.*"
# dependencies = [
#     "mitmproxy==12.3.1",
# ]
# ///

import argparse
import json
import os
import pathlib
from dataclasses import dataclass
from dataclasses import field

import mitmproxy
import mitmproxy.ctx
import mitmproxy.http


@dataclass
class EgressFilter:
    allowlist: set[str] = field(default_factory=set)
    request_count: int = 0
    block_count: int = 0

    def load(self, loader) -> None:
        allowlist_path = os.environ.get('DNV_ALLOWLIST_PATH', '/etc/dnv/allowlist.json')
        path = pathlib.Path(allowlist_path)

        if not path.exists():
            mitmproxy.ctx.log.error(f'Allowlist file not found: {allowlist_path}')
            return

        try:
            with open(path) as f:
                data = json.load(f)
                self.allowlist = set(data.get('allowed_domains', []))
            mitmproxy.ctx.log.info(f'Loaded {len(self.allowlist)} allowlist entries from {allowlist_path}')
        except (json.JSONDecodeError, OSError) as e:
            mitmproxy.ctx.log.error(f'Failed to load allowlist: {e}')

    def is_allowed(self, host: str) -> bool:
        host = host.lower()

        if host in self.allowlist:
            return True

        for allowed in self.allowlist:
            if allowed.startswith('*.'):
                domain = allowed[2:]
                if host == domain or host.endswith('.' + domain):
                    return True

        return False

    def http_connect(self, flow: mitmproxy.http.HTTPFlow) -> None:
        self.request_count += 1
        host = flow.request.host

        if not self.is_allowed(host):
            self.block_count += 1
            mitmproxy.ctx.log.warn(f'BLOCKED CONNECT [{self.block_count}/{self.request_count}] {host}')
            flow.response = mitmproxy.http.Response.make(
                403,
                b'Egress blocked by dnv policy\n',
                {'Content-Type': 'text/plain'},
            )
        else:
            mitmproxy.ctx.log.info(f'ALLOWED CONNECT [{self.request_count}] {host}')

    def request(self, flow: mitmproxy.http.HTTPFlow) -> None:
        self.request_count += 1
        host = flow.request.host
        method = flow.request.method
        path = flow.request.path

        if not self.is_allowed(host):
            self.block_count += 1
            mitmproxy.ctx.log.warn(f'BLOCKED [{self.block_count}/{self.request_count}] {method} {host}{path}')
            flow.response = mitmproxy.http.Response.make(
                403,
                b'Egress blocked by dnv policy\n',
                {'Content-Type': 'text/plain'},
            )
        else:
            mitmproxy.ctx.log.info(f'ALLOWED [{self.request_count}] {method} {host}{path}')

    def response(self, flow: mitmproxy.http.HTTPFlow) -> None:
        if flow.response is not None:
            mitmproxy.ctx.log.info(
                f'RESPONSE {flow.response.status_code} from {flow.request.host} ({len(flow.response.content)} bytes)'
            )

    def error(self, flow: mitmproxy.http.HTTPFlow) -> None:
        mitmproxy.ctx.log.error(f'ERROR connecting to {flow.request.host}: {flow.error.reply}')


addons = [EgressFilter()]


def run() -> None:
    from mitmproxy.tools.main import mitmdump

    parser = argparse.ArgumentParser(description='DNV egress filtering proxy')
    parser.add_argument(
        '--allowlist',
        default='/etc/dnv/allowlist.json',
        help='Path to allowlist JSON file (default: /etc/dnv/allowlist.json)',
    )
    parser.add_argument(
        '--listen-host',
        default='0.0.0.0',
        help='Listen host (default: 0.0.0.0)',
    )
    parser.add_argument(
        '--listen-port',
        type=int,
        default=8080,
        help='Listen port (default: 8080)',
    )
    args = parser.parse_args()

    os.environ['DNV_ALLOWLIST_PATH'] = args.allowlist

    mitmdump(
        [
            '--listen-host',
            args.listen_host,
            '--listen-port',
            str(args.listen_port),
            '--set',
            'ignore_hosts=^.*$',
            '-s',
            __file__,
        ]
    )


if __name__ == '__main__':
    run()
