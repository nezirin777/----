import os

def fix_file(filepath, filename):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    
    # navigationブロックからサブナビを完全消去してシンプルな共通ナビにする
    nav_block = """{% block navigation %}
<nav>
    {% if username %}
        <span>経営者: <strong>{{ username }}</strong> 様</span>
        <a href="action.py?mode=my_page">店長室へ戻る</a>
    {% else %}
        <span>ゲスト 様</span>
        <a href="index.py">トップへ戻る</a>
    {% endif %}
</nav>
{% endblock %}"""

    # block content の直後に美しい tab-link メニューを配置する
    # アクティブ判定のために Jinja2 テンプレートロジックを埋め込む
    menu_html = """{% block content %}
<div style="display: flex; gap: var(--space-s); flex-wrap: wrap; margin-bottom: var(--space-m);">
    <a href="action.py?mode=slime&amp;action=info" class="tab-link {% if action == 'info' or not action %}active{% endif %}">📰 ドラゴンスポ</a>
    <a href="action.py?mode=slime&amp;action=rd" class="tab-link {% if action == 'rd' and rcode != 1 %}active{% endif %}">🐲 登竜レース</a>
    <a href="action.py?mode=slime&amp;action=rd&amp;code=1" class="tab-link {% if action == 'rd' and rcode == 1 %}active{% endif %}">🏆 重賞レース</a>
    {% if username %}
        <a href="action.py?mode=slime&amp;action=ranch" class="tab-link {% if action == 'ranch' %}active{% endif %}">🏡 牧場</a>
        <a href="action.py?mode=slime&amp;action=stable" class="tab-link {% if action == 'stable' %}active{% endif %}">🐴 厩舎</a>
        <a href="action.py?mode=slime&amp;action=jock" class="tab-link {% if action == 'jock' %}active{% endif %}">🏇 騎手</a>
    {% endif %}
</div>"""

    # 既存の {% block navigation %}...{% endblock %} を置換
    # パターンの置換
    import re
    content = re.sub(r"{%\s*block\s+navigation\s*%}.*?{%\s*endblock\s*%}", nav_block, content, flags=re.DOTALL)
    
    # 既存の {% block content %} を置換
    content = re.sub(r"{%\s*block\s+content\s*%}", menu_html, content, flags=re.DOTALL)
    
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Moved dragon menu to content block in: {filepath}")

def main():
    files = [
        "slime_info.html",
        "slime_jock.html",
        "slime_race.html",
        "slime_ranch.html",
        "slime_stable.html"
    ]
    for f in files:
        fix_file(os.path.join("templates", f), f)

if __name__ == "__main__":
    main()
