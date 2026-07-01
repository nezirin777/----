import os
import shutil

def main():
    manual_dir = "manual"
    if not os.path.exists(manual_dir):
        print("manual directory does not exist")
        return

    # 残すべきファイル/ディレクトリのリスト
    allowed_files = {
        "1-1.html", "1-2.html", "1-3.html", "1-4.html", "1-5.html",
        "2-1.html", "2-2.html", "2-3.html",
        "3-1.html", "3-2.html", "3-3.html",
        "4-1.html", "4-2.html",
        "index.html",
        "manual.css",
        "back.png", "wall.png",
        "kaoguide.png", "kaolib.png", "kaoslime2.png",
        "gpl.txt", "gpl.text"
    }

    # フォルダの中身を走査して削除
    for item in os.listdir(manual_dir):
        item_path = os.path.join(manual_dir, item)
        if os.path.isdir(item_path):
            print(f"Removing directory: {item_path}")
            shutil.rmtree(item_path)
        else:
            if item not in allowed_files:
                print(f"Removing file: {item_path}")
                os.remove(item_path)

    print("Manual directory cleanup completed successfully!")

if __name__ == "__main__":
    main()
