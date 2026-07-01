import os
import re
import shutil

def convert_to_utf8(src_path, dst_path):
    # コピー先ディレクトリの作成を最優先で実施
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    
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
        # バイナリファイル
        shutil.copy(src_path, dst_path)
        print(f"  [Binary Copy] {os.path.basename(src_path)}")
        return

    # メタタグの文字コード指定を UTF-8 に書き換える
    content = re.sub(r'charset=[\w-]+', 'charset=UTF-8', content, flags=re.IGNORECASE)
    content = re.sub(r'encoding="[\w-]+"', 'encoding="UTF-8"', content, flags=re.IGNORECASE)

    # UTF-8 で書き出し
    with open(dst_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  [Migrated & UTF8] {os.path.basename(src_path)}")

def main():
    dst_manual_dir = "../manual"
    os.makedirs(dst_manual_dir, exist_ok=True)
    
    # 旧版ディレクトリのみを厳密に検出
    dirs = [d for d in os.listdir('..') if os.path.isdir(os.path.join('..', d)) and ('旧' in d or '\x8b\x8c' in d)]
    
    print("Found target source directories (Old version only):", dirs)
    
    migrated_count = 0
    for d in dirs:
        src_root = os.path.join('..', d)
        for root, subdirs, files in os.walk(src_root):
            # 旧版の中のドキュメント、マニュアル、追加、テキストファイルをスキャン
            # ただしプログラムコード（CGIなど）は移行対象外
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                # 移行するべき静的ファイル（テキスト・HTML・画像・CSS等）
                if ext in ('.txt', '.text', '.html', '.css', '.png', '.gif', '.jpg'):
                    src_file = os.path.join(root, file)
                    
                    # 移行先の相対パス設計 (旧版ディレクトリ以下の構造を維持)
                    rel_path = os.path.relpath(src_file, src_root)
                    
                    # パスのクリーンアップ (文字化け部分を除去)
                    clean_rel = rel_path
                    clean_rel = re.sub(r'^.*?[^\w\-\.\/\\].*?[\/\\]', '', clean_rel)
                    
                    dst_file = os.path.join(dst_manual_dir, clean_rel)
                    
                    # 既に存在し、サイズが同じならスキップ
                    if os.path.exists(dst_file) and os.path.getsize(src_file) == os.path.getsize(dst_file):
                        continue
                        
                    convert_to_utf8(src_file, dst_file)
                    migrated_count += 1
                    
    print(f"\nRemaining files migration completed! Total files migrated: {migrated_count}")

if __name__ == "__main__":
    main()
