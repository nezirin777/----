import os
import re

def remove_static_styles(html_content, filename):
    # style="..." または style='...' をキャッチする正規表現
    # 直前の空白（スペース等）を含めてマッチさせる
    pattern = r'\s+style=["\']([^"\']*)["\']'
    
    static_count = 0
    dynamic_count = 0
    
    def repl(match):
        nonlocal static_count, dynamic_count
        style_val = match.group(1)
        
        # 動的構文が含まれるかチェック
        is_dynamic = ('{{' in style_val or '}}' in style_val or 
                      '{%' in style_val or '%}' in style_val)
        
        if is_dynamic:
            dynamic_count += 1
            return match.group(0) # そのまま残す
        else:
            static_count += 1
            print(f"  [Remove] in {filename}: style=\"{style_val}\"")
            return '' # 削除
            
    new_content = re.sub(pattern, repl, html_content, flags=re.IGNORECASE)
    return new_content, static_count, dynamic_count

def main():
    templates_dir = "../templates"
    if not os.path.exists(templates_dir):
        print(f"Error: Templates directory not found at {templates_dir}")
        return
        
    html_files = [f for f in os.listdir(templates_dir) if f.endswith(".html")]
    print(f"Scanning {len(html_files)} HTML files in {templates_dir} one-by-one...")
    
    total_static_removed = 0
    total_dynamic_kept = 0
    modified_files_count = 0
    
    for filename in html_files:
        filepath = os.path.join(templates_dir, filename)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
            
        new_content, static_removed, dynamic_kept = remove_static_styles(content, filename)
        
        if static_removed > 0:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            modified_files_count += 1
            total_static_removed += static_removed
            
        total_dynamic_kept += dynamic_kept
            
    print(f"\nCompleted Style Removal Process!")
    print(f"  Modified Files: {modified_files_count}")
    print(f"  Static Styles Removed: {total_static_removed}")
    print(f"  Dynamic Styles Kept: {total_dynamic_kept}")

if __name__ == "__main__":
    main()
