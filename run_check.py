"""一次性启动脚本：设置凭证并调用存活检查。"""
import os
import sys

os.environ["FEISHU_APP_ID"] = "cli_a69d1835a472d00c"
os.environ["FEISHU_APP_SECRET"] = "yU2yKHQ90f3YNH1ofEiusf3oSUrrNWpg"

sys.argv = [
    "存活.py",
    "--feishu-url",
    "https://c8hktoruel.feishu.cn/sheets/IKi3sR4llh3JQ1tfr7Mcnf3un9e?sheet=1jXAns",
]

exec(open("存活.py", encoding="utf-8").read())
