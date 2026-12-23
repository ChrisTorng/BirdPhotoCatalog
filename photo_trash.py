"""Owner-only recoverable removal. Never unlink an original."""
import os, json, uuid, time
from pathlib import Path
from fastapi import Request, HTTPException
from pydantic import BaseModel, Field
from catalog import digest

class TrashBatch(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)
    confirm: str

def trash(cat, ids):
    if not cat.maintenance_lock.acquire(blocking=False):raise ValueError("Archive task running")
    if not cat.scan_lock.acquire(blocking=False):
        cat.maintenance_lock.release()
        raise ValueError("Scan is running; try again when it finishes")
    moved=[]; skipped=[]
    try:
        for sha in dict.fromkeys(ids):
            try:
                with cat.connect() as c:
                    c.execute("BEGIN IMMEDIATE")
                    rows=c.execute("SELECT f.*,r.path base FROM files f JOIN roots r ON r.id=f.root WHERE f.photo=? AND f.available=1",(sha,)).fetchall()
                    if len(rows)!=1:raise ValueError("Missing file or multiple copies; review separately")
                    row=rows[0]
                    if c.execute("SELECT 1 FROM jobs WHERE photo=? AND state='running'",(sha,)).fetchone():raise ValueError("Identification running")
                    base=Path(row["base"]).resolve()
                    src=base/row["path"]
                    if not src.is_file() or src.resolve()!=src.absolute() or not src.resolve().is_relative_to(base):raise ValueError("Unsafe or missing source")
                    trash_root=cat.dir/"photo-trash"
                    roots=[Path(r[0]).resolve() for r in c.execute("SELECT path FROM roots")]
                    if any(trash_root.resolve().is_relative_to(r) for r in roots):raise ValueError("Trash must be outside scanned roots")
                    if src.drive.casefold()!=trash_root.drive.casefold():raise ValueError("Trash is on a different volume")
                    st=src.stat()
                    if (st.st_size,st.st_mtime_ns)!=(row["size"],row["mtime"]) or digest(src)!=sha:raise ValueError("File changed; rescan first")
                    target=trash_root/uuid.uuid4().hex
                    target.mkdir(parents=True,exist_ok=False)
                    dest=target/src.name
                    # Persist recovery information before moving the file.
                    with (target/"manifest.json").open("x",encoding="utf-8") as out:
                        json.dump({"photo":sha,"source":str(src),"stored":str(dest),"at":time.time()},out,ensure_ascii=False)
                        out.flush();os.fsync(out.fileno())
                    if dest.exists():raise ValueError("Trash destination exists")
                    os.rename(src,dest)
                    try:
                        c.execute("UPDATE files SET available=0 WHERE root=? AND path=? AND photo=?",(row["root"],row["path"],sha))
                        c.execute("DELETE FROM jobs WHERE photo=? AND state='pending'",(sha,))
                        c.commit()
                    except Exception:
                        if not src.exists():os.rename(dest,src)
                        raise
                    moved.append(sha)
            except (OSError,ValueError) as e:skipped.append({"id":sha,"reason":str(e)})
        return {"moved":moved,"skipped":skipped}
    finally:
        cat.scan_lock.release();cat.maintenance_lock.release()

def install_trash_routes(app,cat,require):
    @app.post("/api/photos/trash")
    def route(req:Request,b:TrashBatch):
        require(req,"owner")
        if b.confirm!="MOVE SELECTED TO TRASH":raise HTTPException(400,"Confirm selected photos")
        try:return trash(cat,b.ids)
        except ValueError as e:raise HTTPException(409,str(e))
