import time
from config import SNAPSHOT_DIR, SNAPSHOT_MAX_DAYS


def cleanup_old_snapshots(max_days: int = SNAPSHOT_MAX_DAYS):
    cutoff = time.time() - (max_days * 86400)
    removed = 0
    for f in SNAPSHOT_DIR.glob("*.jpg"):
        if f.stat().st_mtime < cutoff:
            f.unlink(missing_ok=True)
            removed += 1
    print(f"[Cleanup] Deleted {removed} snapshot(s) older than {max_days} days.")


if __name__ == "__main__":
    cleanup_old_snapshots()
