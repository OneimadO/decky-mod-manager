"""Create the installable artifact for GitHub Releases; no workspace data."""
from pathlib import Path
import sys
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from core.updater import ASSET, package_runtime, read_version
out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root/"release"/ASSET
out.parent.mkdir(parents=True, exist_ok=True)
print(package_runtime(root, out, read_version(root)), out)
