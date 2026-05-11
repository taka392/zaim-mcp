# zaim-mcp

MCP server that exposes the [Zaim](https://zaim.net/) household-account API
as MCP tools. Designed to drop into any MCP-compatible client (Cursor,
Claude Desktop, etc.) via [`uvx`](https://docs.astral.sh/uv/) so there is no
local checkout or `venv` to maintain.

**Credentials live only inside the MCP client's `env` block** — there is no
`.env` file at runtime.

## Tools

| Tool | Purpose |
|------|---------|
| `verify`              | Confirm the credentials work |
| `list_categories`     | All categories (read once per session for ID lookup) |
| `list_genres`         | All genres (sub-categories for payments) |
| `list_accounts`       | All accounts (cash / bank / e-money / ...) |
| `list_transactions`   | Money records, with date / mode / category filters |
| `create_payment`      | Record an expense |
| `create_income`       | Record an income |
| `create_transfer`     | Record a transfer between accounts |
| `delete_record`       | Delete a record by mode + id |
| `monthly_summary`     | Aggregate income / payment for one month |
| `yearly_summary`      | Aggregate income / payment for one year (auto-paginated) |

## Prerequisites

- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/) installed (provides the `uvx` runner). On macOS: `brew install uv`.
- A registered Zaim app at <https://dev.zaim.net/home/clients> (get its
  Consumer Key / Consumer Secret).

## One-time authorization

The included `zaim-mcp-auth` script performs the OAuth 1.0a dance and prints
a ready-to-paste MCP config snippet to stdout.

```bash
ZAIM_CONSUMER_KEY=<consumer key> \
ZAIM_CONSUMER_SECRET=<consumer secret> \
uvx --from git+https://github.com/taka392/zaim-mcp.git zaim-mcp-auth --oob
```

`--oob` (out-of-band) avoids the localhost-callback domain-mismatch error
Zaim raises when your registered app URL is anything other than `localhost`.

The script opens the Zaim authorization page in your browser. After you
approve, Zaim shows a verifier (PIN); paste it into the terminal. The script
then prints something like:

```json
{
  "mcpServers": {
    "zaim": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/taka392/zaim-mcp.git", "zaim-mcp"],
      "env": {
        "ZAIM_CONSUMER_KEY": "...",
        "ZAIM_CONSUMER_SECRET": "...",
        "ZAIM_ACCESS_TOKEN": "...",
        "ZAIM_ACCESS_TOKEN_SECRET": "..."
      }
    }
  }
}
```

Copy that block into the MCP config of whichever client you want to use
(merge it under existing `mcpServers`).

## Register with Cursor

Edit `~/.cursor/mcp.json` and add the `zaim` entry under `mcpServers`. See
[`examples/cursor_mcp_config.example.json`](examples/cursor_mcp_config.example.json).

Reload Cursor (`Cmd+Shift+P` → "Developer: Reload Window") or restart it.

## Register with Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json` and
merge the same entry. See
[`examples/claude_desktop_config.example.json`](examples/claude_desktop_config.example.json).

Restart Claude Desktop.

## Smoke test (optional)

`zaim-mcp-check` reads the same env vars as the server, so you can sanity-check
without going through MCP:

```bash
ZAIM_CONSUMER_KEY=... ZAIM_CONSUMER_SECRET=... \
ZAIM_ACCESS_TOKEN=... ZAIM_ACCESS_TOKEN_SECRET=... \
uvx --from git+https://github.com/taka392/zaim-mcp.git zaim-mcp-check
```

Calls `verify` → `list_categories` → `list_accounts` → `monthly_summary`
for the current month and prints the results.

## Usage tips

- At the start of a session, ask the assistant to call `list_categories`,
  `list_genres`, and `list_accounts` so it can map natural-language names
  (e.g. "ランチ", "Suica") to the numeric IDs the create tools require.
- `monthly_summary` / `yearly_summary` aggregate server-side, so you don't
  burn tokens on full record dumps when you just want totals.
- `delete_record` requires the original record's `mode` (`payment` / `income`
  / `transfer`) plus its `id` — call `list_transactions` first to find it.

## Local development

```bash
git clone https://github.com/taka392/zaim-mcp.git
cd zaim-mcp
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .

# Run the server directly (stdio):
zaim-mcp

# Or via module:
python -m zaim_mcp
```

## Security

- Credentials live only inside the MCP client's config file; the project tree
  itself never holds tokens.
- The Consumer Key / Secret give full read+write access to the household
  account. If a secret leaks, **regenerate it from the Zaim developer
  portal**.

## License

MIT — see [`LICENSE`](LICENSE).
