import os
import ast

def get_undefined_names(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=filepath)
        
    defined_names = set(dir(__builtins__))
    used_names = set()
    
    # ASTの探索
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defined_names.add(node.name)
        elif isinstance(node, ast.ClassDef):
            defined_names.add(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                defined_names.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                defined_names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            defined_names.add(node.id)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used_names.add(node.id)
            
    # 関数の引数やローカルインポートは AST の奥にあるため、単純な Store/Import で defined_names に追加されている。
    # それでも undefined なものを抽出
    undefined = used_names - defined_names
    # ノイズの除外 (よくあるグローバルオブジェクトやモジュール内の動的インポートなど)
    undefined = {n for n in undefined if not n.startswith('_') and n not in ('__file__', '__name__', '__doc__')}
    return undefined

def main():
    target_dirs = ["cgi_py", "sub_def"]
    for target in target_dirs:
        if not os.path.exists(target):
            continue
        for root, dirs, files in os.walk(target):
            for file in files:
                if file.endswith(".py"):
                    filepath = os.path.join(root, file)
                    try:
                        undef = get_undefined_names(filepath)
                        # 一部の動的インポートや一時的なローカル変数による判定ミス（誤検知）を除くためのフィルタ
                        # 例えば、関数定義の引数（arg）が AST の Name (Store) に引っかからないことがあるため、
                        # 引数を defined に追加する補正を行う。
                        with open(filepath, "r", encoding="utf-8") as f:
                            src = f.read()
                        
                        # 簡易的に、実際に NameError になる可能性のある怪しい名前に絞る
                        suspicious = []
                        for name in undef:
                            # ソースコード内に "def ...(" や "class "、または引数として定義されていないか
                            # (簡易チェック: 引数定義やローカル割り当てで name が使われている場合は除外)
                            if f" {name}," in src or f"({name}," in src or f"({name})" in src or f" {name} =" in src or f" {name}:" in src:
                                continue
                            suspicious.append(name)
                            
                        if suspicious:
                            print(f"{filepath} has undefined names: {suspicious}")
                    except Exception as e:
                        print(f"Error parsing {filepath}: {e}")

if __name__ == "__main__":
    main()
