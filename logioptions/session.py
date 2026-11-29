"""Activate packaged services in the logged-in user's session, never as root."""
from datetime import datetime
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

UUID = 'logioptions-ring@local'

SYSTEM_EXTENSION = Path('/usr/share/gnome-shell/extensions') / UUID
USER_EXTENSION = Path('.local/share/gnome-shell/extensions') / UUID
# Exact source-installer payloads from the commits that changed the extension.
SOURCE_EXTENSION_DIGESTS = {
    'b06ce685cdcbc66413126a17e09daf7375f84a4944f22a4e84b2731dedeb2bab',  # 913e3a7
    '60ee590c0084c370da38399fea4bb260bc1779c38bf7780f2221a0ed5bfe37b5',  # eae9b06
    '849347bb6a1c3c8c4513b7b3008f9158976e1b41633246a8e9730610cd56cf07',  # 91a06c5
}


def extension_digest(directory):
    """Fingerprint the complete flat installer payload, including filenames."""
    if directory.is_symlink():
        return None
    digest = hashlib.sha256()
    for entry in sorted(directory.iterdir()):
        if entry.is_symlink() or not entry.is_file():
            return None
        digest.update(os.fsencode(entry.name) + b'\0')
        with entry.open('rb') as stream:
            digest.update(hashlib.file_digest(stream, 'sha256').digest())
    return digest.hexdigest()


def extension_override_notice(home):
    extension = home / USER_EXTENSION
    if SYSTEM_EXTENSION.is_dir() and extension.is_dir():
        return (f'A user extension at {extension} takes precedence over the packaged copy. '
                'To use the packaged version, move the user copy to a backup location, '
                'then log out and back in.')


def migrate(home):
    """Retire only recognized source-install overrides, keeping a backup."""
    backup = home / '.config/logioptions/source-install-backup' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    candidates = []
    for unit, module in [('logioptions-ring.service','background'),('logioptions-tray.service','tray')]:
        path = home / '.config/systemd/user' / unit
        if path.is_file() and f'ExecStart=/usr/bin/python3 -m logioptions.{module}' in path.read_text():
            candidates.append(path)
    desktop = home / '.local/share/applications/local.logioptions.Rebuild.desktop'
    if desktop.is_file() and 'Exec=/usr/bin/python3 -m logioptions gui' in desktop.read_text():
        candidates.append(desktop)
    extension = home / USER_EXTENSION
    notice = extension_override_notice(home)
    if notice:
        try:
            local_digest = extension_digest(extension)
            recognized = local_digest and (local_digest in SOURCE_EXTENSION_DIGESTS
                                           or local_digest == extension_digest(SYSTEM_EXTENSION))
        except OSError:
            recognized = False
        if recognized:
            candidates.append(extension)
        else:
            print(notice, file=sys.stderr)
    for path in candidates:
        target = backup / path.relative_to(home)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(target))
    return bool(candidates)


def main(login=True):
    if os.getuid() == 0:
        raise RuntimeError('Run logioptions session as your desktop user, not root')
    from .autostart import enabled as autostart_enabled, UNITS
    if login and not autostart_enabled():
        return
    from .background import lockfile, acquire
    with lockfile('session') as lock:
        if not acquire(lock, blocking=False): return
        migrated = migrate(Path.home())
        subprocess.run(['systemctl','--user','daemon-reload'],check=True)
        # Import the display environment for GTK services on first installation.
        names = [key for key in ('DISPLAY','WAYLAND_DISPLAY','XAUTHORITY','XDG_CURRENT_DESKTOP') if key in os.environ]
        if names:
            subprocess.run(['systemctl','--user','import-environment',*names],check=True)
        from gi.repository import Gio
        settings = Gio.Settings.new('org.gnome.shell')
        enabled = list(settings.get_strv('enabled-extensions'))
        if UUID not in enabled: settings.set_strv('enabled-extensions',enabled+[UUID])
        disabled = list(settings.get_strv('disabled-extensions'))
        if UUID in disabled: settings.set_strv('disabled-extensions',[v for v in disabled if v != UUID])
        Gio.Settings.sync()
        subprocess.run(['systemctl','--user','enable' if autostart_enabled() else 'disable',*UNITS],check=True)
        version = (Path(__file__).resolve().parents[1] / 'VERSION').read_text().strip()
        marker = Path.home() / '.config/logioptions/activated-package-version'
        upgrade = not marker.exists() or marker.read_text().strip() != version
        subprocess.run(['systemctl','--user','restart' if migrated or upgrade else 'start',
                        'logioptions-ring.service','logioptions-tray.service'],check=True)
        marker.parent.mkdir(parents=True,exist_ok=True)
        marker.write_text(version+'\n')
        print('LogiOptions background services activated. A new extension needs a new login session.')
