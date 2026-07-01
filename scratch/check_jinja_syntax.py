import os
import sys
from jinja2 import TemplateSyntaxError

# プロジェクトルートのパスを追加
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sub_def.utils import _jinja_env

def main():
    templates_dir = "../templates"
    if not os.path.exists(templates_dir):
        print("Not found")
        return
        
    html_files = [f for f in os.listdir(templates_dir) if f.endswith(".html")]
    print(f"Jinja2 Syntax Check for {len(html_files)} files using production environment...")
    
    errors = 0
    for filename in html_files:
        try:
            # 本番環境からテンプレートをロードしてパースチェック
            _jinja_env.get_template(filename)
        except TemplateSyntaxError as e:
            print(f"  [SyntaxError] {filename} (line {e.lineno}): {e.message}")
            errors += 1
        except Exception as e:
            print(f"  [Error] {filename}: {e}")
            errors += 1
            
    print(f"\nCompleted. Total errors found: {errors}")

if __name__ == "__main__":
    main()
