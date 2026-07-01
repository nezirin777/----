import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cgi_py.user.library import library_view

def dummy_print_html(template_name, context, cookies):
    print("print_html called with:", template_name)
    from sub_def.utils import _jinja_env
    # 実際にレンダリングを実行してエラーが出るかチェック
    template = _jinja_env.get_template(template_name)
    template.render(**context)
    print("Render successful!")

def dummy_error(msg):
    print("error() called:", msg)
    sys.exit(1)

import sub_def.utils
sub_def.utils.print_html = dummy_print_html
sub_def.utils.error = dummy_error

def main():
    FORM = {"item_id": "1"} # 試しにアイテムID=1で実行
    session = {"username": "ねじりん"}
    library_view(FORM, session, [])

if __name__ == "__main__":
    main()
