"""Fixed-source, verified Decky release staging. Never installs or executes downloaded code."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import stat
import tempfile
import urllib.error
import urllib.request
import zipfile

REPO = "OneimadO/decky-mod-manager"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
ASSET = "Decky-Mod-Manager.zip"
NAME = "Decky Mod Manager"
ROOT = "Decky-Mod-Manager"
LIMIT = 32 * 1024**2
EXPANDED_LIMIT = 128 * 1024**2
REQUIRED = {"plugin.json", "package.json", "main.py", "dist/index.js", "core/__init__.py", "games/registry.py"}
VERSION = re.compile(r"(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})")
HASH = re.compile(r"[a-f0-9]{64}")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def version(value):
    require(isinstance(value, str) and VERSION.fullmatch(value), "Version de plugin invalide.")
    return tuple(map(int, value.split(".")))

def read_version(root):
    return json.loads((root / "package.json").read_text())["version"]

def sha(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for b in iter(lambda: f.read(512*1024), b""):
            h.update(b)
        return h.hexdigest()

def release_info(raw, installed):
    """Trust only the canonical repo, stable semantic versions and GitHub's asset digest."""
    require(isinstance(raw, dict) and raw.get("draft") is False and raw.get("prerelease") is False,
            "Publication GitHub non stable ou incomplète.")
    tag = raw.get("tag_name")
    require(isinstance(tag, str) and tag.startswith("v"), "Tag GitHub invalide.")
    latest = tag[1:]
    if version(latest) <= version(installed):
        return {"installed": installed, "latest": latest, "available": False}
    assets = [a for a in raw.get("assets", []) if isinstance(a, dict) and a.get("name") == ASSET]
    require(len(assets) == 1, "Paquet installable absent ou ambigu dans la release.")
    a = assets[0]
    link = f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}"
    digest = a.get("digest") or ""
    require(a.get("state") == "uploaded" and a.get("browser_download_url") == link
            and type(a.get("size")) is int and 0 < a["size"] <= LIMIT
            and isinstance(digest, str) and digest.startswith("sha256:") and HASH.fullmatch(digest[7:]),
            "Paquet GitHub non vérifiable (URL, taille ou SHA-256 manquant).")
    return {"installed": installed, "latest": latest, "available": True,
            "size": a["size"], "digest": digest[7:], "url": link,
            "notes": str(raw.get("body") or "")[:3500]}

def request(url):
    from urllib.parse import urlsplit
    class GitHubRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            u=urlsplit(newurl)
            require(u.scheme=="https" and u.hostname in {"github.com","release-assets.githubusercontent.com","objects.githubusercontent.com","github-releases.githubusercontent.com"}
                    and not u.username and not u.password, "Redirection GitHub non autorisée.")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    return urllib.request.build_opener(GitHubRedirect()).open(urllib.request.Request(url, headers={
        "User-Agent": "Decky-Mod-Manager", "Accept": "application/vnd.github+json" if url == API else "application/octet-stream",
    }), timeout=20)

def latest(installed):
    try:
        with request(API) as r:
            require(r.geturl() == API, "Redirection GitHub inattendue.")
            data = r.read(2*1024**2+1)
            require(len(data) <= 2*1024**2, "Réponse GitHub trop grande.")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"installed": installed, "available": False, "unpublished": True}
        raise
    return release_info(json.loads(data), installed)

def validate_zip(path, expected):
    version(expected)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= LIMIT, "Archive absente ou trop volumineuse.")
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        require(len(entries) <= 2000 and sum(i.file_size for i in entries) <= EXPANDED_LIMIT, "Archive trop volumineuse.")
        seen = set()
        files = set()
        for i in entries:
            n = i.filename.rstrip("/")
            p = PurePosixPath(n)
            require(n and not p.is_absolute() and "\\" not in n and ":" not in n and "\0" not in n and
                    n == str(p) and ".." not in p.parts and p.parts[0] == ROOT and
                    (len(p.parts) > 1 or i.is_dir()) and
                    stat.S_IFMT(i.external_attr >> 16) in (0,stat.S_IFREG,stat.S_IFDIR) and not i.flag_bits & 1 and n.casefold() not in seen,
                    "Entrée ZIP dangereuse ou dupliquée.")
            seen.add(n.casefold())
            if not i.is_dir():
                files.add("/".join(p.parts[1:]))
        for f in files:
            require(not any(str(parent) in files for parent in PurePosixPath(f).parents), "Conflit fichier/dossier dans le ZIP.")
        require(REQUIRED <= files, "Paquet Decky incomplet.")
        # Reject unexpected install-time downloads or root privileges.
        def manifest(n):
            i = z.getinfo(ROOT+"/"+n)
            require(i.file_size <= 128*1024, "Manifeste trop grand.")
            return json.loads(z.read(i))
        plugin, pkg = manifest("plugin.json"), manifest("package.json")
        require(plugin.get("name") == NAME and plugin.get("api_version") == 1 and plugin.get("flags") == [],
                "Identité ou privilèges Decky inattendus.")
        require(pkg.get("name") == "decky-mod-manager" and pkg.get("version") == expected and not pkg.get("remote_binary"),
                "Version ou paquet inattendu.")
        require(z.testzip() is None, "Archive ZIP corrompue.")
    return True

def package_runtime(root, target, expected):
    """Shared CI/rollback builder: actual runtime only, never include local data or history."""
    require(read_version(root) == expected, "Version du paquet incohérente.")
    files = [root / n for n in ("plugin.json", "package.json", "main.py", "dist/index.js", "LICENSE", "CHANGELOG.md", "README.md")]
    if (root / "dist/index.js.map").is_file():
        files.append(root / "dist/index.js.map")
    for directory in ("core", "games", "licenses"):
        base = root / directory
        for p in base.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith("test_") and p.suffix != ".pyc":
                files.append(p)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(files):
            # docs may not exist in the previous installed runtime ZIP
            if not p.exists() and p.name in ("README.md", "CHANGELOG.md"):
                continue
            require(p.is_file() and p.resolve() == p and not p.is_symlink(), "Fichier runtime non sûr : "+p.name)
            z.write(p, ROOT+"/"+p.relative_to(root).as_posix())
    validate_zip(target, expected)
    return sha(target)

def directory(home):
    p = home / ".local/share/decky-mod-manager/updates"
    require(p.resolve() == p, "Dossier de mises à jour redirigé.")
    p.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(p.resolve() == p and p.is_dir(), "Dossier de mises à jour non sûr.")
    return p

def atomic_zip(dest, builder):
    require(not dest.is_symlink(), "Destination redirigée.")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        p = Path(tmp)/"payload.zip"
        builder(p)
        p.replace(dest)
    return dest

def backups(home, installed):
    p = directory(home)
    available = []
    for f in p.glob("backup-*.zip"):
        m = re.fullmatch(r"backup-(\d+\.\d+\.\d+)-([a-f0-9]{64})\.zip", f.name)
        if not m or f.is_symlink() or not f.is_file():
            continue
        try:
            if version(m[1]) < version(installed) and f.stat().st_size <= LIMIT:
                available.append((version(m[1]), m[1], m[2], f))
        except ValueError:
            continue
    return sorted(available, reverse=True)

def backup_current(home, root, installed):
    p = directory(home)
    with tempfile.TemporaryDirectory(dir=p) as tmp:
        out = Path(tmp)/"backup.zip"
        digest = package_runtime(root, out, installed)
        dest = p/f"backup-{installed}-{digest}.zip"
        require(not dest.is_symlink(), "Archive de secours redirigée.")
        out.replace(dest)
    return dest

def fetch_zip(info, target):
    from urllib.parse import urlsplit
    with request(info["url"]) as r, target.open("xb") as f:
        u = urlsplit(r.geturl())
        require(u.scheme == "https" and u.hostname in {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com", "github-releases.githubusercontent.com"},
                "Redirection du téléchargement non autorisée.")
        count = 0
        for b in iter(lambda: r.read(512*1024), b""):
            count += len(b)
            require(count <= info["size"] <= LIMIT, "Taille anormale du téléchargement.")
            f.write(b)
        require(count == info["size"], "Téléchargement incomplet.")
    require(sha(target) == info["digest"], "Empreinte SHA-256 incorrecte.")
    validate_zip(target, info["latest"])

def check(home, root):
    installed = read_version(root)
    old = backups(home, installed)
    try:
        info = latest(installed)
    except Exception as e:
        info = {"installed": installed, "available": False, "error": "GitHub : "+str(e)}
    info["rollback"] = old[0][1] if old else None
    return info

def stage(home, root, requested, rollback=False):
    installed = read_version(root)
    version(requested)
    p = directory(home)
    if rollback:
        matches = [x for x in backups(home, installed) if x[1] == requested]
        require(matches, "Aucune copie locale de cette version.")
        _, _, digest, source = matches[0]
        require(sha(source) == digest, "Copie de secours modifiée.")
        validate_zip(source, requested)
        artifact = source
    else:
        info = latest(installed)
        require(info.get("available") and info["latest"] == requested, "La release a changé : actualise avant d'installer.")
        digest = info["digest"]
        artifact = p/f"update-{requested}-{digest}.zip"
        if not artifact.is_file() or artifact.is_symlink() or sha(artifact) != digest:
            atomic_zip(artifact, lambda f: fetch_zip(info, f))
        validate_zip(artifact, requested)
    # Preserve the running version before even asking Decky for confirmation.
    previous = backup_current(home, root, installed)
    return {"artifact": "file://"+str(artifact), "name": NAME, "version": requested,
            "hash": digest, "rollback": rollback, "backup": str(previous)}

if __name__ == "__main__":
    import sys
    root = Path(__file__).resolve().parent.parent
    home = Path.home().resolve()
    try:
        require(os.geteuid() != 0, "Mises à jour interdites en root.")
        if sys.argv[1:] == ["check"]:
            result = check(home, root)
        elif len(sys.argv) == 3 and sys.argv[1] in ("stage", "rollback"):
            result = stage(home, root, sys.argv[2], sys.argv[1] == "rollback")
        else:
            raise ValueError("Action de mise à jour inconnue.")
        print(json.dumps(result, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
