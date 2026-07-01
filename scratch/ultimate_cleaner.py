import os
import re

def clean_html(html_content, filename):
    content = html_content
    removed_classes = 0
    removed_styles = 0
    removed_attrs = 0

    # 1. クラス名の削除 (JS依存以外)
    def repl_class(match):
        nonlocal removed_classes
        cls_str = match.group(1)
        cls_list = cls_str.split()
        js_classes = [c for c in cls_list if c in ('tab-content', 'tab-link', 'active')]
        if js_classes:
            return f' class="{" ".join(js_classes)}"'
        else:
            removed_classes += 1
            return ''
            
    content = re.sub(r'\s+class="([^"]*)"', repl_class, content, flags=re.IGNORECASE)
    content = re.sub(r"\s+class='([^']*)'", repl_class, content, flags=re.IGNORECASE)

    # 2. 静的インラインスタイルの削除 (動的表現を含まないもの)
    def repl_style(match):
        nonlocal removed_styles
        style_val = match.group(1)
        is_dynamic = ('{{' in style_val or '}}' in style_val or 
                      '{%' in style_val or '%}' in style_val)
        if is_dynamic:
            return match.group(0) # 残す
        else:
            removed_styles += 1
            return '' # 削除
            
    content = re.sub(r'\s+style="([^"]*)"', repl_style, content, flags=re.IGNORECASE)
    content = re.sub(r"\s+style='([^']*)'", repl_style, content, flags=re.IGNORECASE)

    # 3. 静的 HTML 装飾属性の削除
    attrs = ['width', 'height', 'align', 'valign', 'border', 'cellpadding', 'cellspacing', 'size']
    for attr in attrs:
        def repl_attr(match):
            nonlocal removed_attrs
            val = match.group(1)
            is_dynamic = ('{{' in val or '}}' in val or 
                          '{%' in val or '%}' in val)
            if is_dynamic:
                return match.group(0) # 残す
            else:
                removed_attrs += 1
                return '' # 削除
                
        content = re.sub(r'\s+' + attr + r'="([^"]*)"', repl_attr, content, flags=re.IGNORECASE)
        content = re.sub(r"\s+" + attr + r"='([^']*)'", repl_attr, content, flags=re.IGNORECASE)

    # noshade 属性の削除
    def repl_noshade(match):
        nonlocal removed_attrs
        removed_attrs += 1
        return ''
    content = re.sub(r'\s+noshade\b', repl_noshade, content, flags=re.IGNORECASE)

    return content, removed_classes, removed_styles, removed_attrs

def main():
    templates_dir = "../templates"
    if not os.path.exists(templates_dir):
        print(f"Error: Templates directory not found at {templates_dir}")
        return
        
    html_files = [f for f in os.listdir(templates_dir) if f.endswith(".html")]
    print(f"Running Ultimate Cleaner on {len(html_files)} files...")
    
    modified_files = 0
    total_classes = 0
    total_styles = 0
    total_attrs = 0
    
    for filename in html_files:
        filepath = os.path.join(templates_dir, filename)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
            
        new_content, rc, rs, ra = clean_html(content, filename)
        
        # 変更があれば上書き
        if rc > 0 or rs > 0 or ra > 0 or content != new_content:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            print(f"  Cleaned: {filename} (Classes: {rc}, Styles: {rs}, Attrs: {ra})")
            modified_files += 1
            total_classes += rc
            total_styles += rs
            total_attrs += ra
            
    print(f"\nUltimate Clean Completed!")
    print(f"  Modified Files: {modified_files}")
    print(f"  Classes Removed: {total_classes}")
    print(f"  Styles Removed: {total_styles}")
    print(f"  Attributes Removed: {total_attrs}")

if __name__ == "__main__":
    main()
