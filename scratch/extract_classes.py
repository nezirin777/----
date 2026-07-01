import os
import re

def main():
    templates_dir = "../他ゲー参考/templates"
    if not os.path.exists(templates_dir):
        print("Not found")
        return
        
    classes = set()
    pattern = r'class=["\']([^"\']*)["\']'
    
    for f in os.listdir(templates_dir):
        if f.endswith(".html"):
            filepath = os.path.join(templates_dir, f)
            with open(filepath, "r", encoding="utf-8", errors="ignore") as file:
                content = file.read()
                matches = re.findall(pattern, content)
                for m in matches:
                    classes.update(m.split())
                    
    print("Classes found in other game templates:")
    for c in sorted(list(classes)):
        print(f"  - {c}")

if __name__ == "__main__":
    main()
