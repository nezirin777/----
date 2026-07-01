import os
import re

def fix_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    
    # mode=bbs&amp;mode=  を  mode=bbs&amp;action=  に置換
    new_content = content.replace("mode=bbs&amp;mode=", "mode=bbs&amp;action=")
    new_content = new_content.replace("mode=bbs&mode=", "mode=bbs&action=")
    
    if new_content != content:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"Fixed links in: {filepath}")

def main():
    templates_dir = "templates"
    for f in os.listdir(templates_dir):
        if f.endswith(".html"):
            fix_file(os.path.join(templates_dir, f))

if __name__ == "__main__":
    main()
