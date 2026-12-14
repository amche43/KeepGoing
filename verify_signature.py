"""Check embedded Authenticode with Windows without changing the trust store."""
import ctypes as c
import sys
import uuid
from pathlib import Path

DWORD, PTR = c.c_uint32, c.c_void_p


class File(c.Structure):
    _fields_ = [('size', DWORD), ('path', c.c_wchar_p), ('handle', PTR), ('subject', PTR)]


class Trust(c.Structure):
    _fields_ = [('size', DWORD), ('policy', PTR), ('sip', PTR), ('ui', DWORD),
                ('revocation', DWORD), ('choice', DWORD), ('file', PTR),
                ('action', DWORD), ('state', PTR), ('url', PTR), ('flags', DWORD),
                ('context', DWORD), ('settings', PTR)]


def verify(path, test=False):
    file = File(c.sizeof(File), str(Path(path).resolve(strict=True)))
    data = Trust(c.sizeof(Trust), None, None, 2, 0, 1, c.addressof(file))
    if test:
        data.flags = 0x1000  # cache only for the local test certificate
    action = c.create_string_buffer(uuid.UUID('00aac56b-cd44-11d0-8cc2-00c04fc295ee').bytes_le)
    status = c.windll.wintrust.WinVerifyTrust(None, action, c.byref(data)) & 0xffffffff
    expected = 0x800B0109 if test else 0
    if status != expected:
        raise RuntimeError(f'Unexpected WinVerifyTrust result {status:#010x} for {path}')
    print(Path(path).name, 'TEST ONLY: untrusted root' if test else 'trusted', hex(status))


if __name__ == '__main__':
    verify(sys.argv[1], '--test-only' in sys.argv)
