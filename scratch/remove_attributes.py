import os
import re

def remove_static_attributes(html_content, filename):
    attrs = ['width', 'height', 'align', 'valign', 'border', 'cellpadding', 'cellspacing', 'size']
    
    content = html_content
    removed_count = 0
    
    for attr in attrs:
        def repl(match):
            nonlocal removed_count
            val = match.group(1)
            # 動的変数（Jinja2構文）が含まれるかチェック
            is_dynamic = ('{{' in val or '}}' in val or 
                          '{%' in val or '%}' in val)
            
            if is_dynamic:
                return match.group(0) # 動的なので維持
            else:
                removed_count += 1
                print(f"  [Remove] {filename}: {attr}=\"{val}\"")
                return '' # 静的なので削除
                
        # ダブルクォーテーション用: 属性の前に空白（\s+）があるものにマッチ
        content = re.sub(r'\s+' + attr + r'="([^"]*)"', repl, content, flags=re.IGNORECASE)
        # シングルクォーテーション用
        content = re.sub(r"\s+" + attr + r"='([^']*)'", repl, content, flags=re.IGNORECASE)
        
    # 値なし属性 noshade の削除
    def repl_noshade(match):
        nonlocal removed_count
        removed_count += 1
        print(f"  [Remove] {filename}: noshade")
        return ''
        
    content = re.sub(r'\s+noshade\b', repl_noshade, content, flags=re.IGNORECASE)
    
    return content, removed_count

def main():
    templates_dir = "../templates"
    if not os.path.exists(templates_dir):
        print(f"Error: Templates directory not found at {templates_dir}")
        return
        
    html_files = [f for f in os.listdir(templates_dir) if f.endswith(".html")]
    print(f"Scanning {len(html_files)} HTML files for static attributes...")
    
    total_removed = 0
    modified_files_count = 0
    
    for filename in html_files:
        filepath = os.path.join(templates_dir, filename)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
            
        new_content, removed = remove_static_attributes(content, filename)
        
        if removed > 0:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            modified_files_count += 1
            total_removed += removed
            
    print(f"\nStatic HTML Attribute Removal Completed!")
    print(f"  Modified Files: {modified_files_count}")
    print(f"  Removed Attributes: {total_removed}")

if __name__ == "__main__":
    main()
