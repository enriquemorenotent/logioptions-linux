import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from logioptions import session
from logioptions.session import migrate

class SessionTests(unittest.TestCase):
    def test_migrates_only_recognized_source_overrides_and_keeps_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            home=Path(temporary)
            service=home/'.config/systemd/user/logioptions-ring.service'
            service.parent.mkdir(parents=True)
            service.write_text('[Service]\nExecStart=/usr/bin/python3 -m logioptions.background\n')
            custom=service.with_name('logioptions-tray.service');custom.write_text('custom user unit')
            preferences=home/'.config/logioptions/devices.json';preferences.parent.mkdir();preferences.write_text('{}')
            self.assertTrue(migrate(home))
            self.assertFalse(service.exists())
            self.assertEqual(custom.read_text(),'custom user unit')
            self.assertEqual(preferences.read_text(),'{}')
            self.assertEqual(len(list((home/'.config/logioptions/source-install-backup').rglob('logioptions-ring.service'))),1)
            self.assertFalse(migrate(home))

    def test_migrates_exact_payloads_and_preserves_custom_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            system = home / 'system'
            local = home / session.USER_EXTENSION
            system.mkdir()
            (system / 'extension.js').write_text('packaged')
            with patch.object(session, 'SYSTEM_EXTENSION', system):
                for content in ('old', 'packaged'):
                    local.mkdir(parents=True)
                    (local / 'extension.js').write_text(content)
                    old = session.extension_digest(local) if content == 'old' else 'other'
                    with patch.object(session, 'SOURCE_EXTENSION_DIGESTS', {old}):
                        self.assertTrue(migrate(home))
                    self.assertFalse(local.exists())
                backups = (home / '.config/logioptions/source-install-backup').rglob('extension.js')
                self.assertEqual(sorted(p.read_text() for p in backups), ['old', 'packaged'])
                local.mkdir()
                (local / 'extension.js').write_text('packaged')
                (local / 'notes').write_text('my changes')
                with patch('sys.stderr') as stderr:
                    self.assertFalse(migrate(home))
                    self.assertIn(str(local), str(stderr.write.call_args_list))
                self.assertTrue((local / 'notes').exists())
