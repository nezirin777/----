import os
import re

def fix_navigation(content):
    # パターン: </nav>\n</div>\n{% endblock %} (スペースや改行コードの違いを考慮)
    pattern = r'</nav>\s*</div>\s*(?={%\s*endblock\s*%})'
    new_content, count = re.subn(pattern, '</nav>\n', content, flags=re.IGNORECASE)
    return new_content, count

def main():
    templates_dir = "../templates"
    if not os.path.exists(templates_dir):
        print("Not found")
        return
        
    html_files = [f for f in os.listdir(templates_dir) if f.endswith(".html")]
    print(f"Scanning {len(html_files)} HTML files for broken </div> in navigation block...")
    
    fixed_count = 0
    for filename in html_files:
        filepath = os.path.join(templates_dir, filename)
        
        # 安全なエンコーディングでの読み込み
        content = None
        for enc in ('utf-8', 'cp932', 'euc-jp'):
            try:
                with open(filepath, "r", encoding=enc) as f:
                    content = f.read()
                break
            except UnicodeDecodeError:
                continue
                
        if content is None:
            continue
            
        new_content, count = fix_navigation(content)
        if count > 0:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            print(f"  [Fixed] {filename} (removed {count} broken tag)")
            fixed_count += 1
            
    print(f"\nCompleted! Fixed {fixed_count} templates.")

if __name__ == "__main__":
    main()
