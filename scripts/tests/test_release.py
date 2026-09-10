import importlib.util
from pathlib import Path
import plistlib
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('release', Path(__file__).parents[1] / 'release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.old_root = release.ROOT
        self.addCleanup(setattr, release, 'ROOT', self.old_root)
        release.ROOT = Path(self.temp.name)
        for name in ['.env', '.env.example']:
            (release.ROOT / name).write_text('other=keep\nversion=v1.2.3\n')
        p = release.ROOT / release.PROJECT
        p.parent.mkdir(parents=True)
        p.write_text('MARKETING_VERSION = 1.2.3;\nCURRENT_PROJECT_VERSION = 10;\n' * 2)
        p = release.ROOT / release.PLIST
        p.parent.mkdir(parents=True)
        p.write_bytes(plistlib.dumps({'CFBundleShortVersionString': '1.2.3', 'CFBundleVersion': '10'}))
        release.git('init', '-q')
        release.git('config', 'core.excludesFile', '/dev/null')
        release.git('config', 'user.name', 'Test')
        release.git('config', 'user.email', 'test@example.invalid')
        release.git('config', 'commit.gpgsign', 'false')
        release.git('config', 'tag.gpgsign', 'false')
        release.git('add', '.')
        release.git('commit', '-qm', 'fixture')

    def test_patch_release(self):
        release.release()
        self.assertEqual(release.check(), ('v1.2.4', 11))
        self.assertEqual(release.git('cat-file', '-t', 'v1.2.4'), 'tag')
        self.assertEqual(release.git('status', '--porcelain'), '')
        self.assertIn('other=keep', (release.ROOT / '.env').read_text())

    def test_explicit_version(self):
        release.release('v2.0.0')
        self.assertEqual(release.check('v2.0.0'), ('v2.0.0', 11))

    def test_dirty_tree_rejected(self):
        (release.ROOT / 'unrelated').touch()
        with self.assertRaisesRegex(ValueError, 'clean'):
            release.release()
        self.assertEqual(release.check()[0], 'v1.2.3')

    def test_existing_tag_rejected(self):
        release.git('tag', 'v1.2.4')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            release.release()
        self.assertEqual(release.git('status', '--porcelain'), '')

    def test_invalid_env(self):
        for content in ['', 'version=v1.2.3\nversion=v1.2.3\n', ' version=v1.2.3', 'version=v1.2.3 ', 'version=v01.2.3']:
            with self.subTest(content=content):
                (release.ROOT / '.env').write_text(content)
                with self.assertRaises(ValueError):
                    release.check()

    def test_mismatched_metadata(self):
        (release.ROOT / release.PROJECT).write_text('MARKETING_VERSION = 9.9.9;\nCURRENT_PROJECT_VERSION = 10;')
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            release.check()

    def test_failed_commit_restores_version_files(self):
        hook = release.ROOT / '.git/hooks/pre-commit'
        hook.write_text('#!/bin/sh\nexit 1\n')
        hook.chmod(0o700)
        with self.assertRaises(subprocess.CalledProcessError):
            release.release()
        self.assertEqual(release.check(), ('v1.2.3', 10))
        self.assertEqual(release.git('status', '--porcelain'), '')

    def test_tag_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Tag'):
            release.check('v1.2.4')
