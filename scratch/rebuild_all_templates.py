import os
import re

def rebuild_template(content, filename):
    # すでに個別対応済みの主要ファイルはスキップ
    if filename in ('base.html', 'index.html', 'main.html', 'town.html'):
        return content, False

    modified = False
    
    # 1. 全体を <div class="card"> で包む (block content から endblock まで)
    # すでに card が含まれている場合は二重に包まない
    if '{% block content %}' in content and '<div class="card">' not in content:
        content = content.replace('{% block content %}', '{% block content %}\n<div class="card">')
        content = re.sub(r'({%\s*endblock\s*%})', r'</div>\n\1', content, count=1)
        modified = True

    # 2. 見出しのクラス付与
    # <h2> / <h3> -> <h2/h3 class="card-title">
    if re.search(r'<h[23](?!\s+class=)', content, flags=re.IGNORECASE):
        content = re.sub(r'<(h[23])([^>]*)>', r'<\1 class="card-title"\2>', content, flags=re.IGNORECASE)
        modified = True

    # 3. テーブルのクラス付与とラッパーで包む
    # <table ...> </table> -> <div class="table-wrapper"><table class="data-table" ...> </table></div>
    # （二重に包まないようにチェック）
    table_pattern = r'(?<!<div class="table-wrapper">)\s*(<table[^>]*>.*?</table>)'
    def repl_table(match):
        table_html = match.group(1)
        # テーブル自体に class="data-table" を付与
        if 'class=' not in table_html:
            table_html = re.sub(r'<table([^>]*)>', r'<table class="data-table"\1>', table_html, flags=re.IGNORECASE)
        return f'\n<div class="table-wrapper">\n{table_html}\n</div>\n'
        
    if re.search(r'<table[^>]*>', content, flags=re.IGNORECASE):
        content = re.sub(table_pattern, repl_table, content, flags=re.DOTALL | re.IGNORECASE)
        modified = True

    # 4. ボタンのクラス付与 (button / input)
    # 送信・更新系は btn btn--primary、その他は btn btn--secondary
    def repl_btn(match):
        tag_type = match.group(1) # button or input
        attrs = match.group(2)
        if 'class=' not in attrs:
            # 送信・実行系のキーワードをチェック
            is_primary = any(kw in attrs for kw in ['submit', '更新', '送信', '決定', '登録', '実行', 'ログイン', '入店', '購入', '売却', '雇う', '移動'])
            if is_primary:
                return f'<{tag_type} class="btn btn--primary" {attrs}>'
            else:
                return f'<{tag_type} class="btn btn--secondary" {attrs}>'
        return match.group(0)
        
    btn_pattern = r'<(button|input)\s+([^>]*type=["\'](?:submit|button|reset)["\'][^>]*)>'
    if re.search(btn_pattern, content, flags=re.IGNORECASE):
        content = re.sub(btn_pattern, repl_btn, content, flags=re.IGNORECASE)
        modified = True

    # buttonタグでtype指定がないものも一律 btn にする
    def repl_tag_btn(match):
        attrs = match.group(2)
        if 'class=' not in attrs:
            return f'<button class="btn btn--primary" {attrs}>'
        return match.group(0)
    content = re.sub(r'<(button)\s+([^>]*[^/])>', repl_tag_btn, content, flags=re.IGNORECASE)

    # 5. フォーム入力部品 (input, select, textarea)
    # <input type="text/password/number">, <select>, <textarea> -> class="form-control"
    input_pattern = r'<(input|select|textarea)\s+([^>]+)>'
    def repl_input(match):
        tag_name = match.group(1).lower()
        attrs = match.group(2)
        
        if 'class=' in attrs:
            return match.group(0)
            
        # テキスト系入力欄か判定 (hidden, submit, checkbox, radio, reset などを除外)
        is_text_input = tag_name in ('select', 'textarea') or (
            tag_name == 'input' and not any(t in attrs.lower() for t in ('type="hidden"', 'type="submit"', 'type="button"', 'type="checkbox"', 'type="radio"', 'type="image"', 'type="file"', 'type="reset"'))
        )
        
        if is_text_input:
            return f'<{tag_name} class="form-control" {attrs}>'
        return match.group(0)
        
    if re.search(input_pattern, content, flags=re.IGNORECASE):
        content = re.sub(input_pattern, repl_input, content, flags=re.IGNORECASE)
        modified = True

    return content, modified

def main():
    templates_dir = "../templates"
    if not os.path.exists(templates_dir):
        print(f"Error: Templates directory not found at {templates_dir}")
        return
        
    html_files = [f for f in os.listdir(templates_dir) if f.endswith(".html")]
    print(f"Scanning {len(html_files)} HTML files for auto-rebuild...")
    
    modified_files_count = 0
    
    for filename in html_files:
        filepath = os.path.join(templates_dir, filename)
        
        # エンコーディングの安全なハンドリング (Shift_JIS / UTF-8 両対応)
        content = None
        for enc in ('utf-8', 'cp932', 'euc-jp'):
            try:
                with open(filepath, "r", encoding=enc) as f:
                    content = f.read()
                break
            except UnicodeDecodeError:
                continue
                
        if content is None:
            print(f"  [Error] Failed to read: {filename}")
            continue
            
        new_content, modified = rebuild_template(content, filename)
        
        if modified:
            # すべて UTF-8 で上書き保存し、文字エンコーディングを統一する
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            print(f"  [Rebuilt] {filename}")
            modified_files_count += 1
            
    print(f"\nAll Templates Rebuild Completed!")
    print(f"  Total Files Modified: {modified_files_count}")

if __name__ == "__main__":
    main()
