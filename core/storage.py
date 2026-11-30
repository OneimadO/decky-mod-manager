"""Read-only, bounded disk measurement. Never follow symlinks or count hardlinks twice."""
import os, stat, time
from pathlib import Path

def tree(path, seconds=4, max_entries=250000):
    root = Path(path)
    if not root.exists():
        return {"bytes": 0, "logical": 0, "complete": True}
    if root.resolve() != root or root.is_symlink():
        return {"bytes": 0, "logical": 0, "complete": False}
    until = time.monotonic() + seconds
    seen = set()
    allocated = logical = entries = 0
    complete = True
    try:
        device = root.lstat().st_dev
        stack = [root]
        while stack:
            p = stack.pop()
            if entries >= max_entries or time.monotonic() >= until:
                complete = False
                break
            try:
                s = p.lstat()
                entries += 1
                if s.st_dev != device or stat.S_ISLNK(s.st_mode):
                    continue
                if stat.S_ISDIR(s.st_mode):
                    with os.scandir(p) as it:
                        for child in it:
                            if len(stack)+entries >= max_entries or time.monotonic() >= until:
                                complete = False
                                break
                            stack.append(Path(child.path))
                elif stat.S_ISREG(s.st_mode):
                    key = (s.st_dev, s.st_ino)
                    if s.st_nlink > 1:
                        if key in seen:
                            continue
                        seen.add(key)
                    allocated += s.st_blocks * 512
                    logical += s.st_size
            except OSError:
                complete = False
    except OSError:
        complete = False
    return {"bytes": allocated, "logical": logical, "complete": complete}
