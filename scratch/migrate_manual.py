import os
import re
import shutil

def convert_to_utf8(src_path, dst_path):
    # 安全なエンコーディングでの読み込み
    content = None
    for enc in ('cp932', 'euc-jp', 'utf-8-sig', 'utf-8'):
        try:
            with open(src_path, "r", encoding=enc) as f:
                content = f.read()
            break
        except UnicodeDecodeError:
            continue
            
    if content is None:
        # テキストとして読めないバイナリファイルはそのままコピー
        shutil.copy(src_path, dst_path)
        print(f"  [Binary Copy] {os.path.basename(src_path)}")
        return

    # メタタグの文字コード指定を UTF-8 に書き換える
    # 例: charset=Shift_JIS, charset=sjis, charset=x-sjis
    content = re.sub(r'charset=[\w-]+', 'charset=UTF-8', content, flags=re.IGNORECASE)
    content = re.sub(r'encoding="[\w-]+"', 'encoding="UTF-8"', content, flags=re.IGNORECASE)

    # UTF-8 で書き出し
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    with open(dst_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  [Migrated & UTF8] {os.path.basename(src_path)}")

def main():
    dst_manual_dir = "../manual"
    os.makedirs(dst_manual_dir, exist_ok=True)
    
    # 旧版ディレクトリを自動検出
    dirs = [d for d in os.listdir('..') if os.path.isdir(os.path.join('..', d)) and not any(k in d for k in ('templates', 'image', 'scratch', 'sub_def', 'cgi_py', 'css_js', 'save_data', 'manual', '.git', 'tests', '__pycache__'))]
    
    print("Found potential source directories:", dirs)
    
    migrated_count = 0
    for d in dirs:
        src_root = os.path.join('..', d)
        for root, subdirs, files in os.walk(src_root):
            # "マニュアル" や "追加" などの文字列を Shift_JIS/UTF-8 の両面で判定
            is_manual_dir = any(k in root for k in ('マニュアル', 'manual', '追加', '\x8d\x85\x8f\xaa\x83\x8b', '\x92\xc6\x89\xcb'))
            if is_manual_dir:
                print(f"Migrating from: {root}")
                for file in files:
                    src_file = os.path.join(root, file)
                    # 移行先のパス設計 (manual/直下またはサブ構造)
                    # 階層の末尾部分を維持する
                    rel_path = os.path.relpath(src_file, src_root)
                    
                    # 日本語の化けたディレクトリ名が入るのを防ぎ、綺麗に manual/ の下にフラットまたは clean な名前で整理する
                    # 例: "マニュアル/1-1.html" は "manual/1-1.html" にする
                    clean_rel = rel_path
                    # 化けた文字や日本語部分を置換
                    clean_rel = re.sub(r'^.*?マニュアル.*?[\/\\]', '', clean_rel)
                    clean_rel = re.sub(r'^.*?追加.*?[\/\\]', '', clean_rel)
                    # sjis文字化け部分（\x8d\x85\x8f\xaa\x83\x8b 等）を正規表現でクリーンアップ
                    clean_rel = re.sub(r'^.*?[^\w\-\.\/\\].*?[\/\\]', '', clean_rel)
                    
                    dst_file = os.path.join(dst_manual_dir, clean_rel)
                    convert_to_utf8(src_file, dst_file)
                    migrated_count += 1
                    
    print(f"\nMigration completed! Total files migrated: {migrated_count}")

if __name__ == "__main__":
    main()
