import os

def fix_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    
    new_content = content
    
    # スライム -> ドラゴン / 竜 への置換
    new_content = new_content.replace("スライム格闘場", "ドラゴンレース場")
    new_content = new_content.replace("スライム競技場", "ドラゴンレース場")
    new_content = new_content.replace("スライム闘技場", "ドラゴンレース場")
    new_content = new_content.replace("スライムレース", "ドラゴンレース")
    new_content = new_content.replace("スライム牧場", "ドラゴン牧場")
    new_content = new_content.replace("スライム厩舎", "ドラゴン厩舎")
    new_content = new_content.replace("スライム", "ドラゴン")
    new_content = new_content.replace("あきスポ", "ドラゴンスポ")
    
    if new_content != content:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"Fixed slime-to-dragon in: {filepath}")

def main():
    templates_dir = "templates"
    for f in os.listdir(templates_dir):
        if f.endswith(".html"):
            fix_file(os.path.join(templates_dir, f))

if __name__ == "__main__":
    main()
