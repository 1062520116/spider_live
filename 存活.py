# -*- coding: utf-8 -*-
"""
链接存活检查脚本 —— 飞书电子表格版

从飞书电子表格读取链接列，逐行检查链接是否已被删除，
将结果回写到飞书表格的状态列。

支持平台：
  - 汽车之家口碑 (k.autohome.com)
  - 汽车之家论坛 (club.autohome.com.cn)
  - 懂车帝 (dongchedi.com / dcdapp.com / dcd.zjbyte.cn / api.dcarapi.com)

用法：
  python 存活.py --feishu-url "<飞书表格链接>"
  或
  python 存活.py --spreadsheet-token <token> --sheet-id <sheetId>

环境变量：
  FEISHU_APP_ID        飞书应用 App ID
  FEISHU_APP_SECRET    飞书应用 App Secret
  AUTOHOME_COOKIES_JSON  汽车之家口碑 Cookies（可选）
"""

import argparse
import json
import os
import re
import time
import traceback
from typing import Any, Dict, List, Optional, Tuple

import pymysql
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ────────────────────────────────────────────────────────────
# 通用 HTTP headers
# ────────────────────────────────────────────────────────────
DEFAULT_HEADERS = {
    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "accept-language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
    "cache-control": "no-cache",
    "pragma": "no-cache",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
}


# ════════════════════════════════════════════════════════════
#  飞书 API 封装
# ════════════════════════════════════════════════════════════

class FeishuSheet:
    """对飞书电子表格读写的最小封装。"""

    BASE = "https://open.feishu.cn/open-apis"

    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self._token: Optional[str] = None
        self._token_ts: float = 0

    @property
    def token(self) -> str:
        if self._token is None or time.time() - self._token_ts > 6000:
            self._refresh_token()
        return self._token  # type: ignore[return-value]

    def _refresh_token(self) -> None:
        resp = requests.post(
            f"{self.BASE}/auth/v3/tenant_access_token/internal/",
            json={"app_id": self.app_id, "app_secret": self.app_secret},
        )
        data = resp.json()
        if data.get("code") != 0:
            raise RuntimeError(f"获取 tenant_access_token 失败: {data}")
        self._token = data["tenant_access_token"]
        self._token_ts = time.time()

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json; charset=utf-8",
        }

    def read_range(self, spreadsheet_token: str, range_str: str) -> List[List[Any]]:
        """
        读取电子表格指定范围。
        range_str 例: "sheetId!A2:E" 或 "sheetId!A:E"
        返回二维列表。
        """
        url = (
            f"{self.BASE}/sheets/v2/spreadsheets/{spreadsheet_token}"
            f"/values/{range_str}"
        )
        resp = requests.get(url, headers=self._headers())
        body = resp.json()
        if body.get("code") != 0:
            raise RuntimeError(f"飞书读取失败: {body}")
        return body["data"]["valueRange"].get("values", [])

    def write_range(
        self, spreadsheet_token: str, range_str: str, values: List[List[Any]]
    ) -> dict:
        """
        向电子表格指定范围写入数据（覆盖）。
        range_str 例: "sheetId!L2:L100"
        values 二维列表。
        """
        url = (
            f"{self.BASE}/sheets/v2/spreadsheets/{spreadsheet_token}/values"
        )
        payload = {
            "valueRange": {
                "range": range_str,
                "values": values,
            }
        }
        resp = requests.put(url, headers=self._headers(), json=payload)
        body = resp.json()
        if body.get("code") != 0:
            raise RuntimeError(f"飞书写入失败: {body}")
        return body

    def get_sheet_meta(self, spreadsheet_token: str) -> List[dict]:
        """获取电子表格中所有工作表的元信息。"""
        url = f"{self.BASE}/sheets/v2/spreadsheets/{spreadsheet_token}/metainfo"
        resp = requests.get(url, headers=self._headers())
        body = resp.json()
        if body.get("code") != 0:
            raise RuntimeError(f"获取工作表元信息失败: {body}")
        return body["data"]["sheets"]


# ════════════════════════════════════════════════════════════
#  链接存活检查
# ════════════════════════════════════════════════════════════

def get_dcd_ttwid(session: requests.Session) -> str:
    resp = session.get("https://www.dongchedi.com/", headers=DEFAULT_HEADERS, timeout=15)
    return resp.cookies.get_dict().get("ttwid", "")


def first_number(text: str) -> Optional[str]:
    m = re.search(r"\d+", text or "")
    return m.group(0) if m else None


def extract_link_from_cell(cell: Any) -> str:
    if isinstance(cell, str):
        return cell
    if isinstance(cell, (int, float)):
        return str(cell)
    if isinstance(cell, dict):
        link = cell.get("link")
        if isinstance(link, str) and link.startswith(("http://", "https://")):
            return link
        text = cell.get("text")
        if isinstance(text, str) and text.startswith(("http://", "https://")):
            return text
        return ""
    if isinstance(cell, list):
        for item in cell:
            url = extract_link_from_cell(item)
            if url:
                return url
        return ""
    return ""

def load_autohome_cookies() -> Dict[str, str]:
    raw = os.getenv("AUTOHOME_COOKIES_JSON", "{}")
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def is_deleted_k_autohome(link: str, session: requests.Session, cookies: Dict[str, str]) -> bool:
    resp = session.get(link, headers=DEFAULT_HEADERS, cookies=cookies, timeout=15)
    return "您访问的口碑存在异常被隐藏" in resp.text


def is_deleted_club_autohome(link: str, session: requests.Session) -> bool:
    resp = session.get(link, headers=DEFAULT_HEADERS, timeout=10, verify=False)
    return "主楼已被删除" in resp.text


def is_deleted_dongchedi(link: str, session: requests.Session) -> bool:
    ttwid = get_dcd_ttwid(session)
    target = link

    if "dcd.zjbyte.cn" in link or "api.dcarapi.com" in link:
        pid = first_number(link)
        if pid:
            target = f"https://www.dongchedi.com/ugc/article/{pid}?zt=m_station_backflow"
    elif "dcdapp.com" in link:
        pid = first_number(link)
        if pid:
            target = f"https://www.dongchedi.com/ugc/article/{pid}"
    elif "link_source=share" in link or "dongchedi.com/video" in link:
        vid = first_number(link)
        if vid:
            target = f"https://www.dongchedi.com/video/{vid}?zt=m_station_backflow"

    resp = session.get(target, headers=DEFAULT_HEADERS, cookies={"ttwid": ttwid}, timeout=15)
    return resp.status_code == 404 or "您要访问的页面弄丢了" in resp.text


def check_link_deleted(link: str, session: requests.Session, cookies: Dict[str, str]) -> bool:
    """判断链接是否已被删除，返回 True 表示已删。"""
    text = str(link or "").strip()
    if not text:
        return False

    if "k.autohome.com" in text:
        return is_deleted_k_autohome(text, session, cookies)
    if "club.autohome.com.cn" in text or "club.m.autohome.com.cn" in text:
        return is_deleted_club_autohome(text, session)
    if any(kw in text for kw in (
        "dongchedi.com", "dcd.zjbyte.cn", "api.dcarapi.com",
        "dcdapp.com", "link_source=share",
    )):
        return is_deleted_dongchedi(text, session)

    return False


# ════════════════════════════════════════════════════════════
#  从飞书表格 URL 中解析 token 和 sheetId
# ════════════════════════════════════════════════════════════

def parse_feishu_url(url: str) -> Tuple[str, Optional[str]]:
    """
    从飞书表格链接中提取 spreadsheet_token 和 sheet_id。
    支持格式:
      https://xxx.feishu.cn/sheets/shtcnXXXXX?sheet=abcd
      https://xxx.feishu.cn/wiki/shtcnXXXXX?sheet=abcd
    """
    m = re.search(r"/sheets/([a-zA-Z0-9_-]+)", url) or re.search(r"/wiki/([a-zA-Z0-9_-]+)", url)
    if not m:
        raise ValueError(f"无法从链接中提取 spreadsheet_token: {url}")
    token = m.group(1)
    sheet_match = re.search(r"[?&]sheet=([a-zA-Z0-9_-]+)", url)
    sheet_id = sheet_match.group(1) if sheet_match else None
    return token, sheet_id


# ════════════════════════════════════════════════════════════
#  主流程
# ════════════════════════════════════════════════════════════

def run_check(
    feishu: FeishuSheet,
    spreadsheet_token: str,
    sheet_id: str,
    link_col: str = "E",
    status_col: str = "L",
) -> int:
    """
    从飞书表格读取 link_col 列的链接，检查是否已删除，
    把结果写到 status_col 列。返回标记删除的行数。
    """
    read_range = f"{sheet_id}!{link_col}2:{link_col}"
    rows = feishu.read_range(spreadsheet_token, read_range)

    session = requests.Session()
    autohome_cookies = load_autohome_cookies()
    results: List[List[str]] = []
    deleted_count = 0

    for idx, row in enumerate(rows):
        raw_cell = row[0] if row else ""
        link = extract_link_from_cell(raw_cell)
        row_num = idx + 2
        print(f"检查第 {row_num} 行: {link}")
        status = ""
        try:
            if check_link_deleted(link, session, autohome_cookies):
                status = "删除"
                deleted_count += 1
        except Exception as exc:
            print(f"第 {row_num} 行检查失败: {exc}")
        results.append([status])

    if results:
        end_row = len(results) + 1
        write_range = f"{sheet_id}!{status_col}2:{status_col}{end_row}"
        try:
            feishu.write_range(spreadsheet_token, write_range, results)
        except Exception as exc:
            print(f"写回飞书失败（跳过写入，仅输出结果摘要）：{exc}")

    return deleted_count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="通过飞书电子表格检查链接存活状态。")
    parser.add_argument(
        "--feishu-url",
        default=None,
        help="飞书表格的完整链接，自动解析 token 和 sheetId",
    )
    parser.add_argument("--spreadsheet-token", default=None, help="飞书表格 spreadsheet_token")
    parser.add_argument("--sheet-id", default=None, help="飞书表格 sheet_id")
    parser.add_argument("--link-col", default="E", help="链接所在列，默认: E")
    parser.add_argument("--status-col", default="L", help="状态写入列，默认: L")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    app_id = os.getenv("FEISHU_APP_ID", "")
    app_secret = os.getenv("FEISHU_APP_SECRET", "")
    if not app_id or not app_secret:
        raise SystemExit("请设置环境变量 FEISHU_APP_ID 和 FEISHU_APP_SECRET")

    if args.feishu_url:
        spreadsheet_token, sheet_id = parse_feishu_url(args.feishu_url)
        if args.sheet_id:
            sheet_id = args.sheet_id
    elif args.spreadsheet_token:
        spreadsheet_token = args.spreadsheet_token
        sheet_id = args.sheet_id
    else:
        raise SystemExit("请提供 --feishu-url 或 --spreadsheet-token")

    feishu = FeishuSheet(app_id, app_secret)

    if not sheet_id:
        sheets = feishu.get_sheet_meta(spreadsheet_token)
        if not sheets:
            raise SystemExit("该电子表格中没有工作表")
        sheet_id = sheets[0]["sheetId"]
        print(f"未指定 sheet_id，使用第一个工作表: {sheets[0].get('title', sheet_id)}")

    deleted = run_check(
        feishu=feishu,
        spreadsheet_token=spreadsheet_token,
        sheet_id=sheet_id,
        link_col=args.link_col,
        status_col=args.status_col,
    )
    print(f"完成，标记删除 {deleted} 条。")


if __name__ == "__main__":
    main()
