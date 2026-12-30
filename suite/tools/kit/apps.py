"""Whether this computer has a program for PowerPoint and Excel files.

Only Windows has to be asked. macOS and Linux say so when nothing opens a file; Windows answers as if it had worked, or
hands the file to any app that once named itself for it.
"""

from __future__ import annotations

import contextlib
import os

PROGRAMS = {'pptx': 'powerpnt.exe', 'xlsx': 'excel.exe'}
# How office programs name their file types: Microsoft Office, LibreOffice, OpenOffice, WPS Office, ONLYOFFICE, SoftMaker.
OFFICE = ('powerpoint.', 'excel.', 'libreoffice', 'soffice', 'openoffice', 'wps.', 'kwpp', 'ket.', 'asc.', 'onlyoffice', 'presentations', 'planmaker', 'softmaker')


def opens() -> dict[str, bool]:
    """For each kind of file, whether an office program is here for it. Empty where the system says so itself."""
    if os.name != 'nt':
        return {}
    import winreg as reg

    def value(root, path: str, name: str = '') -> str:
        with contextlib.suppress(OSError), reg.OpenKey(root, path) as key:
            return str(reg.QueryValueEx(key, name)[0] or '')
        return ''

    def names(root, path: str) -> list[str]:
        out = []
        with contextlib.suppress(OSError), reg.OpenKey(root, path) as key:
            while True:  # ends with an OSError after the last one
                out.append(reg.EnumValue(key, len(out))[0])
        return out

    def office(kind: str) -> bool:
        paths = rf'Software\Microsoft\Windows\CurrentVersion\App Paths\{PROGRAMS[kind]}'
        if value(reg.HKEY_LOCAL_MACHINE, paths) or value(reg.HKEY_CURRENT_USER, paths):
            return True
        explorer = rf'Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.{kind}'
        known = [value(reg.HKEY_CURRENT_USER, rf'{explorer}\UserChoice', 'ProgId'), value(reg.HKEY_CLASSES_ROOT, f'.{kind}'),
                 *names(reg.HKEY_CLASSES_ROOT, rf'.{kind}\OpenWithProgids'), *names(reg.HKEY_CURRENT_USER, rf'{explorer}\OpenWithProgids')]
        known += [value(reg.HKEY_CLASSES_ROOT, rf'{name}\Application', 'ApplicationName') for name in known if name.startswith('AppX')]
        return any(name.lower().startswith(OFFICE) or 'office' in name.lower() or '365' in name for name in known)

    return {kind: office(kind) for kind in PROGRAMS}
