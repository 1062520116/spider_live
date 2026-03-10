---
name: link-survival-check
description: Batch-check whether post links in a Feishu spreadsheet are deleted and write status back. Use when user asks to verify link survival, detect deleted posts, or batch-check links from a Feishu sheet URL.
---

# Link Survival Check (Feishu Edition)

## Purpose

Read links from a Feishu spreadsheet, check whether each link has been deleted on its platform, and write `删除` back to the status column.

## Supported Platforms

- Autohome Koubei (`k.autohome.com`)
- Autohome Forum (`club.autohome.com.cn`)
- Dongchedi (`dongchedi.com` / `dcdapp.com` / `dcd.zjbyte.cn`)

## Prerequisites

1. Install dependencies:

```bash
pip install requests pymysql urllib3
```

2. Set required environment variables:

```bash
set FEISHU_APP_ID=cli_a69d1835a472d00c
set FEISHU_APP_SECRET=yU2yKHQ90f3YNH1ofEiusf3oSUrrNWpg
```

3. Make sure the Feishu app has **spreadsheet read/write** permissions and the target spreadsheet is shared with the app.

## Execution

### Option A: Pass a Feishu URL directly

```bash
python 存活.py --feishu-url "https://xxx.feishu.cn/sheets/shtcnXXXX?sheet=abcdef"
```

### Option B: Pass token and sheet ID separately

```bash
python 存活.py --spreadsheet-token shtcnXXXX --sheet-id abcdef
```

### Optional Arguments

| Argument       | Default | Description          |
|----------------|---------|----------------------|
| `--link-col`   | `E`     | Column containing links |
| `--status-col` | `L`     | Column to write status   |

## Workflow

1. Obtain `tenant_access_token` via Feishu Open API.
2. Read all links from `link_col` (starting row 2).
3. For each link, detect platform and check if deleted.
4. Batch-write results to `status_col`.
5. Print summary: how many marked as deleted.

## Optional Environment Variables

| Variable                | Purpose                              |
|-------------------------|--------------------------------------|
| `AUTOHOME_COOKIES_JSON` | JSON cookies for Autohome Koubei     |
| `PROXY_DB_HOST`         | Proxy DB host (optional proxy pool)  |
| `PROXY_DB_USER`         | Proxy DB user                        |
| `PROXY_DB_PASSWORD`     | Proxy DB password                    |
| `PROXY_DB_NAME`         | Proxy DB name                        |

## Output Convention

- Deleted links: cell value set to `删除`.
- Alive links: cell left empty (no change).
- Network errors: logged to console, row skipped.

## Additional Resources

- For usage examples, see [examples.md](examples.md)
