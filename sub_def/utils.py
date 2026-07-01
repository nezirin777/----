import sys
import os
import io
from typing import NoReturn, Any
from jinja2 import Environment, FileSystemLoader, select_autoescape
import datetime

# テンプレートディレクトリの設定
_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

def datetime_format(value, format='%Y/%m/%d %H:%M:%S'):
    if not value:
        return ""
    try:
        dt = datetime.datetime.fromtimestamp(value)
        return dt.strftime(format)
    except Exception:
        return str(value)

_jinja_env = Environment(
    loader=FileSystemLoader(_TEMPLATE_DIR),
    autoescape=select_autoescape(["html", "xml"])
)
_jinja_env.filters['datetime_format'] = datetime_format

def render_template(template_name: str, context: dict[str, Any] | None = None, cookies_to_set: list[str] | None = None) -> str:
    """
    Jinja2 テンプレートをレンダリングして文字列として返す。
    """
    context = context or {}
    
    # ドラゴンレース（スライム）関連テンプレートへの action / rcode の自動インジェクション
    if template_name.startswith("slime_"):
        if "action" not in context:
            import cgi
            form = cgi.FieldStorage()
            action_val = form.getfirst("action") or form.getfirst("mode") or "info"
            if action_val == "slime":
                action_val = form.getfirst("action") or "info"
            context["action"] = action_val
        if "rcode" not in context:
            import cgi
            form = cgi.FieldStorage()
            code_val = form.getfirst("code") or "0"
            context["rcode"] = 1 if code_val == "1" else 0

    template = _jinja_env.get_template(template_name)
    return template.render(**context)

def print_html(template_name: str, context: dict[str, Any] | None = None, cookies_to_set: list[str] | None = None) -> None:
    """
    HTTP ヘッダーを出力し、テンプレートをレンダリングして標準出力する。
    """
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except (AttributeError, io.UnsupportedOperation):
        pass

    html = render_template(template_name, context)
    
    # HTTPヘッダー出力
    headers = [
        "Content-type: text/html; charset=utf-8",
        "Cache-Control: no-cache, no-store",
        "Pragma: no-cache"
    ]
    if cookies_to_set:
        for cookie in cookies_to_set:
            if cookie:
                headers.append(cookie)
    headers.append("")  # ヘッダーの終了
    
    header_str = "\n".join(headers) + "\n"
    try:
        sys.stdout.buffer.write(header_str.encode('utf-8'))
        sys.stdout.buffer.write(html.encode('utf-8'))
        sys.stdout.buffer.flush()
    except Exception:
        # フォールバック
        print(header_str, end="")
        print(html)

def error(message: str, cookies_to_set: list[str] | None = None) -> NoReturn:
    """
    エラー画面を表示してプロセスを終了する（NoReturn）。
    """
    print_html("error.html", {"message": message}, cookies_to_set)
    sys.exit(0)

def redirect(url: str, cookies_to_set: list[str] | None = None) -> NoReturn:
    """
    リダイレクトヘッダーを出力してプロセスを終了する（NoReturn）。
    """
    print("Status: 302 Found")
    print(f"Location: {url}")
    if cookies_to_set:
        for cookie in cookies_to_set:
            if cookie:
                print(cookie)
    print()  # ヘッダーの終了
    sys.exit(0)

import re

def parse_time_or_number(val_str: Any) -> int:
    """
    "3h", "20m", "10k", "20%" などの文字列表中記を整数値（秒数や金額、熟練度基準値）にパースする。
    """
    if val_str is None:
        return 0
    val_str = str(val_str).strip()
    if not val_str:
        return 0
    if val_str.isdigit():
        return int(val_str)
    
    match = re.match(r'^([\-\d\.]+)\s*(|m|h|d|k|%)$', val_str, re.IGNORECASE)
    if not match:
        if re.match(r'^[0-9\+\-\*\(\)\s\.]+$', val_str):
            try:
                # 安全な eval 代替としての利用に留める
                return int(eval(val_str))
            except Exception:
                return 0
        try:
            return int(float(val_str))
        except ValueError:
            return 0
            
    num = float(match.group(1))
    unit = match.group(2).lower()
    
    if unit == 'm':
        num *= 60
    elif unit == 'h':
        num *= 60 * 60
    elif unit == 'd':
        num *= 60 * 60 * 24
    elif unit == 'k':
        num *= 1000
    elif unit == '%':
        num *= 10
    
    return int(num)
