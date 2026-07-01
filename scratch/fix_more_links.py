import os

def fix_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    
    new_content = content
    
    # guild のパラメータ衝突修正
    new_content = new_content.replace("mode=guild&amp;mode=", "mode=guild&amp;action=")
    new_content = new_content.replace("mode=guild&mode=", "mode=guild&action=")
    
    # slime のパラメータ衝突修正
    new_content = new_content.replace("mode=slime&amp;mode=", "mode=slime&amp;action=")
    new_content = new_content.replace("mode=slime&mode=", "mode=slime&action=")
    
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
