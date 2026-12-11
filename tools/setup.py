"""Initialize local runtime directories and disabled profile settings."""
from pathlib import Path
import shutil
root = Path(__file__).resolve().parents[1]
for folder in ("verification", "data", "models", "reports", "firmware/build"):
    (root / folder).mkdir(parents=True, exist_ok=True)
if not (root / "profiles.json").exists():
    shutil.copyfile(root / "profiles.example.json", root / "profiles.json")
print("Runtime prepared. Monitoring and physical outputs start disabled.")
