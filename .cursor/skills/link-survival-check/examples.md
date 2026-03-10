# Examples

## Example 1: Use Feishu URL (simplest)

```bash
set FEISHU_APP_ID=cli_a]xxxxxxxxxxxx
set FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxxxxxxxx

python 存活.py --feishu-url "https://sample.feishu.cn/sheets/shtcnmBA7890yGehy8?sheet=0b12ef"
```

## Example 2: Specify token and sheet ID

```bash
python 存活.py --spreadsheet-token shtcnmBA7890yGehy8 --sheet-id 0b12ef
```

## Example 3: Custom columns

Links in column F, status in column M:

```bash
python 存活.py --feishu-url "https://sample.feishu.cn/sheets/shtcnXXX?sheet=abc" --link-col F --status-col M
```

## Example 4: With Autohome cookies

```bash
set AUTOHOME_COOKIES_JSON={"sessionid":"xxx","autoid":"yyy"}
python 存活.py --feishu-url "https://sample.feishu.cn/sheets/shtcnXXX?sheet=abc"
```

## Example 5: Agent invocation (Cursor Skill)

When user says: "帮我检查这个飞书表格里的链接是否还活着 https://xxx.feishu.cn/sheets/shtcnXXX?sheet=abc"

Agent should:

1. Confirm `FEISHU_APP_ID` and `FEISHU_APP_SECRET` are set.
2. Run:

```bash
python 存活.py --feishu-url "https://xxx.feishu.cn/sheets/shtcnXXX?sheet=abc"
```

3. Report the output summary to the user.
