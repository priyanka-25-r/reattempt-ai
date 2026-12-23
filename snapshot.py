"""Small pilot fallback for Vercel projects without a SQL integration."""

import os, contextvars, contextlib, sqlite3, time, secrets, zlib
from vercel.blob.sync import get_blob, put_blob, delete_blob
from vercel.blob import BlobNotFoundError

active = contextvars.ContextVar("active", default=None)


@contextlib.contextmanager
def snapshot(scope, write):
    path = "desk/" + scope + ".bin"
    lock = path + ".lock"
    lease = None
    if write:
        for i in range(8):
            try:
                lease = put_blob(
                    lock,
                    str(time.time()).encode(),
                    access="private",
                    cache_control_max_age=0,
                )
                break
            except Exception:
                try:
                    old = get_blob(lock, access="private")
                    if time.time() - float(old.body) > 330:
                        delete_blob(lock, if_match=old.metadata.etag)
                except BlobNotFoundError:
                    pass
                time.sleep(0.35)
        if not lease:
            raise RuntimeError("busy")
    con = sqlite3.connect(":memory:")
    token = active.set(con)
    try:
        try:
            previous = zlib.decompress(get_blob(path, access="private").body)
            con.deserialize(previous)
        except BlobNotFoundError:
            previous = None
        yield con
        if write or previous is None:
            current = con.serialize()
            if previous != current:
                put_blob(
                    path,
                    zlib.compress(current, 1),
                    access="private",
                    allow_overwrite=True,
                    cache_control_max_age=0,
                )
    finally:
        con.close()
        active.reset(token)
        if lease:
            delete_blob(lock, if_match=lease.etag)
