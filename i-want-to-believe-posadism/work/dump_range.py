import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
chapter = sys.argv[2]
start = int(sys.argv[3])
end = int(sys.argv[4])
rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
for row in rows:
    page = int(row["source_locator"]["page"])
    if row.get("chapter") == chapter and start <= page <= end:
        sys.stdout.write(f"{row['id']}|{row['kind']}|{row['source_text']}\n\n")
