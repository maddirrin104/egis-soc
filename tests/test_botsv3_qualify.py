"""Security-critical boundaries for the single approved archive; no network."""
import io
import tarfile
import unittest
from unittest.mock import patch

from scripts import botsv3_qualify as bots


class ArchiveSafetyTests(unittest.TestCase):
    def test_regular_path(self):
        self.assertEqual(bots.safe_member(tarfile.TarInfo('botsv3/default/indexes.conf')),
                         'botsv3/default/indexes.conf')

    def test_traversal_and_windows_paths(self):
        for name in ('../outside', '/absolute', 'C:/outside', 'a\\b', 'a/../b',
                     'a/file:stream', 'a/CON.txt', 'a/trailing.', 'a/space ', 'a/\nfile'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                bots.safe_member(tarfile.TarInfo(name))

    def test_links_devices_fifos_and_sparse(self):
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.CHRTYPE,
                     tarfile.BLKTYPE, tarfile.FIFOTYPE, tarfile.GNUTYPE_SPARSE):
            member = tarfile.TarInfo('botsv3/member')
            member.type = kind
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                bots.safe_member(member)

    def test_negative_size(self):
        member = tarfile.TarInfo('botsv3/file')
        member.size = -1
        with self.assertRaises(ValueError):
            bots.safe_member(member)

    def test_expansion_limit(self):
        with patch.object(bots, 'MAX_EXPANDED', 4):
            reader = bots.BoundedReader(io.BytesIO(b'12345'))
            self.assertEqual(reader.read(4), b'1234')
            with self.assertRaises(ValueError):
                reader.read(1)

    def test_redirect_is_not_followed(self):
        with self.assertRaisesRegex(ValueError, 'UNAPPROVED_REDIRECT'):
            bots.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://other.test')

    def test_privacy_gate_before_network(self):
        with patch.object(bots, 'private_check'), patch.object(bots, 'read', return_value={}), \
                patch.object(bots.urllib.request, 'build_opener') as opener:
            with self.assertRaisesRegex(ValueError, 'EXACT_OWNER_GRANT'):
                bots.acquire()
            opener.assert_not_called()


if __name__ == '__main__':
    unittest.main()
