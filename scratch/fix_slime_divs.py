import os

def fix_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    
    # ターゲット: 
    #   </div>
    #   {% endblock %}
    # の部分から余分な </div> を消す
    # ただし navigation ブロック内のみ。
    
    nav_start_idx = content.find("{% block navigation %}")
    if nav_start_idx == -1:
        return
        
    nav_end_idx = content.find("{% endblock %}", nav_start_idx)
    if nav_end_idx == -1:
        return
        
    nav_block = content[nav_start_idx : nav_end_idx]
    
    # nav_blockの末尾の </div> を消す
    # </div> の位置を後ろから探す
    last_div_idx = nav_block.rfind("</div>")
    if last_div_idx != -1:
        # ドットや改行などを含めて、その </div> だけを切り抜く
        fixed_nav_block = nav_block[:last_div_idx] + nav_block[last_div_idx + 6 :]
        new_content = content[:nav_start_idx] + fixed_nav_block + content[nav_end_idx:]
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"Fixed extra div in navigation of: {filepath}")

def main():
    files = [
        "slime_info.html",
        "slime_jock.html",
        "slime_race.html",
        "slime_ranch.html",
        "slime_stable.html"
    ]
    for f in files:
        fix_file(os.path.join("templates", f))

if __name__ == "__main__":
    main()
