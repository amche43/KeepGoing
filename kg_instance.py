"""One desktop per local profile. Windows releases the byte lock on process exit."""
import errno
import msvcrt
from pathlib import Path


class DesktopLease:
    def __init__(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / 'desktop.lock'
        path.touch(exist_ok=True)
        self.file = path.open('r+b', buffering=0)
        try:
            msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            with self.file:
                if exc.errno != errno.EACCES:
                    raise
                # Byte zero stays locked. Byte one requests a window restore.
                self.file.seek(1)
                self.file.write(b'1')
            self.primary = False
        else:
            self.primary = True

    def requested(self):
        self.file.seek(1)
        if self.file.read(1) != b'1':
            return False
        self.file.seek(1)
        self.file.write(b'0')
        return True

    def close(self):
        self.file.close()
