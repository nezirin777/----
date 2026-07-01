import os

dir_path = "旧版/program"
results = []

for root, dirs, files in os.walk(dir_path):
    for file in files:
        if file.endswith(".cgi"):
            filepath = os.path.join(root, file)
            try:
                content = open(filepath, "rb").read().decode("cp932", errors="ignore")
                if "pushlog" in content.lower():
                    lines = content.splitlines()
                    for idx, line in enumerate(lines):
                        if "pushlog" in line.lower():
                            results.append(f"{filepath}:{idx+1}: {line.strip()}")
            except Exception as e:
                pass

with open("scratch/search_wis_results.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(results))
print("Search finished. Results saved to scratch/search_wis_results.txt")
