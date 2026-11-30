"""Read-only integrity checks against trusted-at-install file digests.
A digest identifies bytes; it does not establish publisher identity or game loading.
"""
import hashlib, time
from pathlib import Path

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()

def signature(p):
    s=p.stat()
    return [s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_ino]

def assess(game, record, resolve, deep=False):
    paths=list(dict.fromkeys(record.get("files",[])+record.get("shared",[])))
    expected=record.get("hashes",{})
    cached=record.get("audit",{}).get("observations",{})
    counts={"missing":0,"changed":0,"config":0,"unknown":0,"stale":0,"verified":0}
    observations={}
    details=[]
    disk_bytes=logical_bytes=owned_bytes=0
    owned=set(record.get("files",[]));seen=set();seen_owned=set()
    for rel in paths:
        try:
            p=resolve(game,rel)
            if not p.is_file(): counts["missing"]+=1;details.append("Absent : "+rel);continue
            st=p.stat()
            sig=[st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_ino]
            inode=(st.st_dev,st.st_ino)
            if inode not in seen:
                seen.add(inode);disk_bytes+=st.st_blocks*512;logical_bytes+=st.st_size
            if rel in owned and inode not in seen_owned:
                seen_owned.add(inode);owned_bytes+=st.st_blocks*512
            if not expected.get(rel):
                counts["unknown"]+=1;continue
            old=cached.get(rel)
            if deep:
                actual=digest(p)
                if signature(p)!=sig: counts["stale"]+=1;continue
            elif old and old.get("signature")==sig:
                actual=old.get("digest")
            else:
                counts["stale"]+=1;continue
            observations[rel]={"signature":sig,"digest":actual}
            if actual==expected[rel]: counts["verified"]+=1
            elif p.suffix.lower() in (".ini",".cfg",".json",".xml"):
                counts["config"]+=1;details.append("Configuration modifiée : "+rel)
            else:
                counts["changed"]+=1;details.append("Empreinte différente : "+rel)
        except (OSError,ValueError,RuntimeError) as ex:
            counts["missing"]+=1;details.append(str(ex))
        except Exception as ex:
            counts["missing"]+=1;details.append(str(ex))
    if record.get("status")=="en cours" or counts["missing"] or counts["changed"]: label="anomaly"
    elif not paths or counts["unknown"]: label="legacy"
    elif counts["stale"]: label="stale"
    elif counts["config"]: label="config"
    else: label="verified"
    return {**counts,"files":len(paths),"integrity":label,
            "disk_bytes":disk_bytes,"logical_bytes":logical_bytes,"owned_bytes":owned_bytes,
            "tested":bool(record.get("user_confirmed")) and label=="verified",
            "checked":record.get("audit",{}).get("checked"),"details":details[:15],
            "observations":observations}

def verify(game,record,resolve):
    result=assess(game,record,resolve,True)
    record["audit"]={"checked":int(time.time()),"observations":result.pop("observations")}
    if result["integrity"]!="verified": record.pop("user_confirmed",None)
    return result
