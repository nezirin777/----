import sys
import os

# stdoutのエンコーディングを UTF-8 に変更（絵文字クラッシュ防止）
if sys.platform.startswith('win'):
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cgi_py.user.town import town_view, hometown_view

def dummy_print_html(template_name, context, cookies):
    print("print_html called with:", template_name)
    from sub_def.utils import _jinja_env
    template = _jinja_env.get_template(template_name)
    template.render(**context)
    print("Render successful for:", template_name)

# town.py のインポート関数を直接モック化！
import cgi_py.user.town
import sub_def.file_ops
import sub_def.utils

cgi_py.user.town.print_html = dummy_print_html
cgi_py.user.town.error = lambda msg: print("error() called:", msg) or sys.exit(1)

def main():
    session = {"username": "ねじりん"}
    FORM = {}
    
    # ファイルロード関数を確実にモック化
    cgi_py.user.town.load_system_data = lambda: {"state": {"develop": 5000}}
    cgi_py.user.town.load_users_index = lambda: [{"name": "ねじりん", "shopname": "ぽっぽ屋"}]
    cgi_py.user.town.load_user_full = lambda name, idx=None: {"name": "ねじりん", "shopname": "ぽっぽ屋", "money": 100000}
    
    print("Testing town_view...")
    town_view(FORM, session, [])
    
    print("Testing hometown_view...")
    hometown_view(FORM, session, [])

if __name__ == "__main__":
    main()
