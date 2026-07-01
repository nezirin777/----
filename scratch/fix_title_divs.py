import os
import re

def fix_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    
    # regex で {% block title %}...</div> を {% block title %}... に置換する
    # 例: {% block title %}ギルド一覧</div> の </div> 部分を削除
    pattern = re.compile(r"({%\s*block\s+title\s*%}[^<]+)</div>", re.IGNORECASE)
    
    new_content, count = pattern.subn(r"\1", content)
    
    # 複数行や複雑なパターンも考慮 (非貪欲マッチで {% block title %} から最初の </div> までの </div> を消す)
    # ただし基本は1行内に収まっているはず
    if count > 0:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"Fixed {count} title block div(s) in: {filepath}")

def main():
    templates_dir = "templates"
    for f in os.listdir(templates_dir):
        if f.endswith(".html"):
            fix_file(os.path.join(templates_dir, f))

if __name__ == "__main__":
    main()
