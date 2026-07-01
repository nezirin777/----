import os
import re

def remove_classes_from_html(html_content):
    # class="..." または class='...' をキャッチする正規表現
    # 直前の空白（スペースや改行）を含めてマッチさせる
    pattern = r'\s+class=["\']([^"\']*)["\']'
    
    def repl(match):
        cls_str = match.group(1)
        cls_list = cls_str.split()
        # Javascriptで利用されているクラス名のみを維持
        js_classes = [c for c in cls_list if c in ('tab-content', 'tab-link', 'active')]
        if js_classes:
            return f' class="{" ".join(js_classes)}"'
        else:
            return ''
            
    return re.sub(pattern, repl, html_content, flags=re.IGNORECASE)

def main():
    templates_dir = "../templates"
    if not os.path.exists(templates_dir):
        print(f"Error: Templates directory not found at {templates_dir}")
        return
        
    html_files = [f for f in os.listdir(templates_dir) if f.endswith(".html")]
    print(f"Found {len(html_files)} HTML files in {templates_dir}")
    
    modified_count = 0
    for filename in html_files:
        filepath = os.path.join(templates_dir, filename)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
            
        new_content = remove_classes_from_html(content)
        
        if content != new_content:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            print(f"Modified: {filename}")
            modified_count += 1
            
    print(f"Completed! Modified {modified_count} files.")

if __name__ == "__main__":
    main()
