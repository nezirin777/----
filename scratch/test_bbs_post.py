import sys
import os

# UTF-8 出力
if sys.platform.startswith('win'):
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cgi_py.user.bbs
from cgi_py.user.bbs import bbs_action

def dummy_print_html(template_name, context, cookies):
    print("print_html called with:", template_name)
    from sub_def.utils import _jinja_env
    template = _jinja_env.get_template(template_name)
    template.render(**context)
    print("Render successful for:", template_name)

def dummy_error(msg):
    print("error() called:", msg)
    sys.exit(1)

import sub_def.utils
sub_def.utils.print_html = dummy_print_html
sub_def.utils.error = dummy_error

# モック化
cgi_py.user.bbs.print_html = dummy_print_html
cgi_py.user.bbs.error = dummy_error

def main():
    FORM = {
        "name": "ねじりん",
        "sub": "テストタイトル",
        "message": "テスト本文",
        "smail": "1",
        "no": "new",
        "oya": ""
    }
    session = {"username": "ねじりん"}
    
    # ユーザーロード関数のモック
    cgi_py.user.bbs.load_user_full = lambda name: {
        "name": "ねじりん",
        "shopname": "ぽっぽ屋",
        "id": 1,
        "money": 100000
    }
    
    print("Testing bbs_action (POST)...")
    bbs_action(FORM, session, [])

if __name__ == "__main__":
    main()
