"""Stage changes to a fixed list of files. Never walk a user's Scripts tree."""
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import os
import shutil
import stat
import tempfile


def check_path(path, *, directory=False):
    """Reject redirected paths and special files, including Windows junctions."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)):
        raise ValueError(f"Expected a regular {'folder' if directory else 'file'}: {path}")


def _read(root, name):
    for parent in reversed(name.parents):
        check_path(root / parent, directory=True)
    path = root / name
    check_path(path)
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(data)


def _commit(root, work, names, originals, backup):
    staged = work / "new"
    changed = [n for n in names if _read(staged, n) != originals[n]]
    if not changed:
        return
    previous = work / "previous"
    for name, data in originals.items():
        if data is not None:
            _write(previous / name, data)
    if backup and any(originals[n] is not None for n in changed):
        folder = root / "DSR_Backups"
        check_path(folder, directory=True)
        folder.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = folder / f"{stamp}-{backup}-{work.name[-8:]}"
        if os.path.lexists(target):
            raise FileExistsError(target)
        previous.rename(target)
        previous = target

    done = []
    created = []
    try:
        for name in changed:
            if _read(root, name) != originals[name]:
                raise RuntimeError(f"File changed during operation: {root / name}")
            path = root / name
            for part in reversed(name.parents):
                if not (root / part).exists():
                    (root / part).mkdir()
                    created.append(root / part)
            if (staged / name).exists():
                (staged / name).replace(path)
            else:
                path.unlink()
            done.append(name)
    except BaseException as error:
        failed = []
        for name in reversed(done):
            try:
                if originals[name] is None:
                    (root / name).unlink(missing_ok=True)
                else:
                    restore = work / "restore"
                    restore.write_bytes(originals[name])
                    restore.replace(root / name)
            except OSError:
                failed.append(str(name))
        for directory in reversed(created):
            try:
                directory.rmdir()
            except OSError:
                pass  # Never remove a nonempty directory.
        if failed:
            error_msg = f"Rollback incomplete for {', '.join(failed)}. Recovery files: {previous}"
            raise RecoveryNeeded(error_msg) from error
        raise


class RecoveryNeeded(RuntimeError):
    """Leave the recovery directory in place when Windows also blocks rollback."""


@contextmanager
def edit_files(root, names, backup=None):
    """Edit a private copy. Commit only listed files, rolling back on I/O errors."""
    root = Path(root)
    names = list(dict.fromkeys(Path(n) for n in names))
    if any(n.anchor or '..' in n.parts or not n.parts for n in names):
        raise ValueError("Expected relative file names")
    check_path(root, directory=True)
    root.mkdir(exist_ok=True)
    originals = {name: _read(root, name) for name in names}
    work = Path(tempfile.mkdtemp(prefix=".dsr-", dir=root))
    try:
        staged = work / "new"
        staged.mkdir()
        for name, data in originals.items():
            if data is not None:
                _write(staged / name, data)
        yield staged
        _commit(root, work, names, originals, backup)
    except RecoveryNeeded:
        work = None
        raise
    finally:
        if work is not None:
            # Only our unique scratch directory. No recursive cleanup of user folders.
            shutil.rmtree(work, ignore_errors=True)
