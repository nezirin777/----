import os
import re

def repair_town_and_hometown(filepath):
    """town.html と hometown.html の壊れた道路スタイルを復元する"""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
        
    # 不完全に削除された道路スタイルを元の動的インラインスタイルに復元する置換パターン
    # 例: align="right"{{ road_a }}'); background-repeat: repeat-x; height: 32px; padding-right: 20px;"
    # -> align="right" style="background-image: url('{{ road_a }}'); background-repeat: repeat-x; height: 32px; padding-right: 20px;"
    
    # 1. 属性があるパターン
    # align="right"{{ road_a }}'); background-repeat: repeat-x; height: 32px; padding-right: 20px;"
    # -> align="right" style="background-image: url('{{ road_a }}'); background-repeat: repeat-x; height: 32px; padding-right: 20px;"
    pattern1 = r'(align=["\'](right|left|center)["\'])\{\{\s*(road_[abc])\s*\}\}\'\);\s*background-repeat:\s*(repeat-x|repeat-y|no-repeat);\s*height:\s*32px;\s*padding-(right|left):\s*20px;"'
    def repl1(m):
        return m.group(1) + ' style="background-image: url(\'{{ ' + m.group(3) + ' }}\'); background-repeat: ' + m.group(4) + '; height: 32px; padding-' + m.group(5) + ': 20px;"'
    
    # 2. 属性がないパターン (td width="32" の直後など)
    # width="32"{{ road_c }}'); background-repeat: no-repeat; width: 32px; height: 32px;"
    # -> width="32" style="background-image: url('{{ road_c }}'); background-repeat: no-repeat; width: 32px; height: 32px;"
    pattern2 = r'(width=["\']32["\'])\{\{\s*(road_[abc])\s*\}\}\'\);\s*background-repeat:\s*(repeat-x|repeat-y|no-repeat);\s*width:\s*32px;\s*height:\s*32px;"'
    def repl2(m):
        return m.group(1) + ' style="background-image: url(\'{{ ' + m.group(2) + ' }}\'); background-repeat: ' + m.group(3) + '; width: 32px; height: 32px;"'
        
    # 3. road_b のパターン (縦道路)
    # align="center"{{ road_b }}'); background-repeat: repeat-y; width: 32px; height: 80px;"
    # -> align="center" style="background-image: url('{{ road_b }}'); background-repeat: repeat-y; width: 32px; height: 80px;"
    pattern3 = r'(align=["\']center["\'])\{\{\s*(road_[abc])\s*\}\}\'\);\s*background-repeat:\s*repeat-y;\s*width:\s*32px;\s*height:\s*80px;"'
    def repl3(m):
        return m.group(1) + ' style="background-image: url(\'{{ ' + m.group(2) + ' }}\'); background-repeat: repeat-y; width: 32px; height: 80px;"'

    content = re.sub(pattern1, repl1, content)
    content = re.sub(pattern2, repl2, content)
    content = re.sub(pattern3, repl3, content)
    
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Repaired road styles in: {os.path.basename(filepath)}")

def repair_main_html(filepath):
    """main.html の店舗マップテーブルの壊れたtdタグを修復する (静的インラインスタイルなので、ただのtdにクリーンアップする)"""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
        
    # 例: <td./image/map/shop1a.png'); width: 208px; height: 64px;">
    # -> <td style="background-image: url('./image/map/shop1a.png'); width: 208px; height: 64px;"> (一旦元に戻してから静的スタイル削除に回す)
    # または直接きれいな <td> にする
    pattern = r'<td\./image/map/shop[^>]*>'
    content = re.sub(pattern, '<td>', content)
    
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Repaired: {os.path.basename(filepath)}")

def repair_palace_files(filepath):
    """palace_success.html と palace_view.html を修復する"""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
        
    # 例: <div ./image/palace.png'); background-repeat: repeat-x; padding: var(--space-xl);"./image/palace.png');">
    # -> <div> (静的スタイルなので、ただのdivにクリーンアップ)
    pattern = r'<div\s+\./image/palace[^>]*>'
    content = re.sub(pattern, '<div>', content)
    
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Repaired: {os.path.basename(filepath)}")

def remove_static_styles_safely(html_content, filename):
    """ダブル/シングルクォーテーションを別々にキャッチしてネストに対応する安全なパーサー"""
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
            return match.group(0) # 動的なのでそのまま残す
        else:
            static_count += 1
            print(f"  [Remove] {filename}: style=\"{style_val}\"")
            return '' # 静的なので削除
            
    # 1. ダブルクォーテーションの style="..."
    content = re.sub(r'\s+style="([^"]*)"', repl, html_content, flags=re.IGNORECASE)
    # 2. シングルクォーテーションの style='...'
    content = re.sub(r"\s+style='([^']*)'", repl, content, flags=re.IGNORECASE)
    
    return content, static_count, dynamic_count

def main():
    templates_dir = "../templates"
    
    # 1. 壊れてしまったファイルを修復
    repair_town_and_hometown(os.path.join(templates_dir, "town.html"))
    repair_town_and_hometown(os.path.join(templates_dir, "hometown.html"))
    repair_main_html(os.path.join(templates_dir, "main.html"))
    repair_palace_files(os.path.join(templates_dir, "palace_success.html"))
    repair_palace_files(os.path.join(templates_dir, "palace_view.html"))
    
    # 2. 安全な削除処理を全ファイルに実行
    html_files = [f for f in os.listdir(templates_dir) if f.endswith(".html")]
    print(f"\nProcessing {len(html_files)} files with safe parser...")
    
    total_static_removed = 0
    total_dynamic_kept = 0
    modified_files_count = 0
    
    for filename in html_files:
        filepath = os.path.join(templates_dir, filename)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
            
        new_content, static_removed, dynamic_kept = remove_static_styles_safely(content, filename)
        
        if static_removed > 0:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            modified_files_count += 1
            total_static_removed += static_removed
            
        total_dynamic_kept += dynamic_kept
            
    print(f"\nStyle Removal Safe Process Completed!")
    print(f"  Modified Files: {modified_files_count}")
    print(f"  Static Styles Removed: {total_static_removed}")
    print(f"  Dynamic Styles Kept: {total_dynamic_kept}")

if __name__ == "__main__":
    main()
