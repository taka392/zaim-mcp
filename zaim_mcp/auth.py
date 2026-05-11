"""Run Zaim OAuth 1.0a authorization once and print MCP config to stdout.

Inputs (consumer credentials) can be supplied either way:

    # via environment variables
    ZAIM_CONSUMER_KEY=xxx ZAIM_CONSUMER_SECRET=yyy zaim-mcp-auth

    # or via CLI flags
    zaim-mcp-auth --consumer-key xxx --consumer-secret yyy

Flow:
1. Fetch a request token from Zaim.
2. Open the authorization URL in the user's browser.
3. Receive the verifier on http://localhost:8765/callback (or, with --oob,
   ask the user to paste the verifier shown in the browser).
4. Exchange request token + verifier for an access token.
5. Print a JSON snippet ready to paste into your MCP client's mcp.json `env` block.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional

import requests
from requests_oauthlib import OAuth1

from .client import ACCESS_TOKEN_URL, AUTHORIZE_URL, REQUEST_TOKEN_URL


CALLBACK_HOST = "localhost"
CALLBACK_PORT = 8765
CALLBACK_PATH = "/callback"
CALLBACK_URL = f"http://{CALLBACK_HOST}:{CALLBACK_PORT}{CALLBACK_PATH}"


_callback_event = threading.Event()


class _CallbackHandler(BaseHTTPRequestHandler):
    received: Optional[dict] = None

    def do_GET(self):  # noqa: N802
        if not self.path.startswith(CALLBACK_PATH):
            self.send_response(404)
            self.end_headers()
            return
        query = urllib.parse.urlparse(self.path).query
        params = dict(urllib.parse.parse_qsl(query))
        type(self).received = params
        body = (
            "<html><body style='font-family:sans-serif;padding:40px'>"
            "<h2>Zaim authorization received</h2>"
            "<p>You can close this tab and return to the terminal.</p>"
            "</body></html>"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        _callback_event.set()

    def log_message(self, format, *args):  # noqa: A002
        return


def _wait_for_callback(timeout: float = 300.0) -> Optional[dict]:
    _callback_event.clear()
    server = HTTPServer((CALLBACK_HOST, CALLBACK_PORT), _CallbackHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        _callback_event.wait(timeout=timeout)
        return _CallbackHandler.received
    finally:
        server.shutdown()
        server.server_close()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--consumer-key",
        default=os.getenv("ZAIM_CONSUMER_KEY", "").strip(),
        help="Zaim Consumer Key (defaults to $ZAIM_CONSUMER_KEY).",
    )
    parser.add_argument(
        "--consumer-secret",
        default=os.getenv("ZAIM_CONSUMER_SECRET", "").strip(),
        help="Zaim Consumer Secret (defaults to $ZAIM_CONSUMER_SECRET).",
    )
    parser.add_argument(
        "--oob",
        action="store_true",
        help=(
            "Use out-of-band flow (no local callback server). Use this when "
            "Zaim rejects the localhost callback because of an app-URL domain "
            "mismatch. You will be asked to paste the verifier shown in the "
            "browser into the terminal."
        ),
    )
    parser.add_argument(
        "--command",
        default="uvx",
        help="The MCP-server `command` to embed in the printed snippet.",
    )
    parser.add_argument(
        "--repo-url",
        default="git+https://github.com/taka392/zaim-mcp.git",
        help=(
            "The git URL to use with uvx in the printed snippet. Ignored "
            "if --command is changed and --extra-args is supplied."
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    if not args.consumer_key or not args.consumer_secret:
        print(
            "ERROR: consumer key/secret missing. Set ZAIM_CONSUMER_KEY and "
            "ZAIM_CONSUMER_SECRET or pass --consumer-key / --consumer-secret.",
            file=sys.stderr,
        )
        return 1

    use_oob = bool(args.oob)
    callback_uri = "oob" if use_oob else CALLBACK_URL

    print(
        f"Requesting Zaim request token (mode={'oob' if use_oob else 'callback'})...",
        file=sys.stderr,
    )
    oauth = OAuth1(
        args.consumer_key,
        client_secret=args.consumer_secret,
        callback_uri=callback_uri,
    )
    resp = requests.post(REQUEST_TOKEN_URL, auth=oauth, timeout=30)
    if resp.status_code >= 400:
        print(
            f"Failed to get request token: {resp.status_code} {resp.text}",
            file=sys.stderr,
        )
        return 1
    credentials = dict(urllib.parse.parse_qsl(resp.text))
    request_token = credentials.get("oauth_token", "")
    request_token_secret = credentials.get("oauth_token_secret", "")
    if not request_token or not request_token_secret:
        print(f"Unexpected response: {resp.text}", file=sys.stderr)
        return 1

    authorize_url = f"{AUTHORIZE_URL}?oauth_token={request_token}"
    print(f"\nOpening browser:\n  {authorize_url}\n", file=sys.stderr)
    try:
        webbrowser.open(authorize_url)
    except Exception:
        pass

    verifier = ""
    if use_oob:
        print(
            "After approving in the browser, Zaim will show a verifier (PIN).\n"
            "Paste it below.",
            file=sys.stderr,
        )
        try:
            verifier = input("oauth_verifier> ").strip()
        except EOFError:
            verifier = ""
    else:
        print(f"Waiting for callback on {CALLBACK_URL} ...", file=sys.stderr)
        print(
            "(If it does not arrive, paste the verifier from the browser below.)",
            file=sys.stderr,
        )
        callback = _wait_for_callback()
        verifier = (
            (callback or {}).get("oauth_verifier", "").strip() if callback else ""
        )
        if not verifier:
            try:
                verifier = input("oauth_verifier> ").strip()
            except EOFError:
                verifier = ""

    if not verifier:
        print("No verifier received. Aborting.", file=sys.stderr)
        return 1

    print("Exchanging for access token...", file=sys.stderr)
    oauth = OAuth1(
        args.consumer_key,
        client_secret=args.consumer_secret,
        resource_owner_key=request_token,
        resource_owner_secret=request_token_secret,
        verifier=verifier,
    )
    resp = requests.post(ACCESS_TOKEN_URL, auth=oauth, timeout=30)
    if resp.status_code >= 400:
        print(
            f"Failed to get access token: {resp.status_code} {resp.text}",
            file=sys.stderr,
        )
        return 1
    tokens = dict(urllib.parse.parse_qsl(resp.text))
    access_token = tokens.get("oauth_token", "")
    access_token_secret = tokens.get("oauth_token_secret", "")
    if not access_token or not access_token_secret:
        print(f"Unexpected response: {resp.text}", file=sys.stderr)
        return 1

    snippet = {
        "mcpServers": {
            "zaim": {
                "command": args.command,
                "args": ["--from", args.repo_url, "zaim-mcp"],
                "env": {
                    "ZAIM_CONSUMER_KEY": args.consumer_key,
                    "ZAIM_CONSUMER_SECRET": args.consumer_secret,
                    "ZAIM_ACCESS_TOKEN": access_token,
                    "ZAIM_ACCESS_TOKEN_SECRET": access_token_secret,
                },
            }
        }
    }
    print(
        "\nAuthorization complete. Paste the following into your MCP client config\n"
        "(e.g. ~/.cursor/mcp.json or Claude Desktop's claude_desktop_config.json):\n",
        file=sys.stderr,
    )
    print(json.dumps(snippet, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
