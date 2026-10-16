"""Cloud-only controls for inert source recovery. Never run on source audio."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock
import zipfile

import package_recovery as producer
import recovery_archive as consumer


def git(root, *args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True,
                            check=False, timeout=30)
    if result.returncode:
        raise AssertionError('synthetic Git setup failed: ' + str(result.returncode))
    return result.stdout


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(data, indent=2) + '\n').encode()
    path.write_bytes(raw)
    return str(path), hashlib.sha256(raw).hexdigest()


def remake_zip(path, manifest, blobs, extra=()):
    with zipfile.ZipFile(path, 'w') as archive:
        producer._write_member(archive, 'RECOVERY-MANIFEST.json', json.dumps(manifest).encode())
        for sha, raw in blobs.items():
            producer._write_member(archive, 'blobs/' + sha, raw)
        for name, raw in extra:
            producer._write_member(archive, name, raw)
    return hashlib.sha256(path.read_bytes()).hexdigest()


class RecoveryControls(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.directory = Path(self.tmp.name)
        self.root = self.directory / 'source'
        self.root.mkdir()
        git(self.root, 'init', '--initial-branch=published')
        git(self.root, 'config', 'user.name', 'Recovery synthetic controls')
        git(self.root, 'config', 'user.email', 'synthetic@example.invalid')
        (self.root / 'base.py').write_bytes(b'base = 1\n')
        git(self.root, 'add', 'base.py')
        git(self.root, 'commit', '-m', 'Published synthetic base')
        base = git(self.root, 'rev-parse', 'HEAD').decode().strip()
        rows, branches = [], []
        for index in range(5):
            branch = 'pending' + str(index)
            git(self.root, 'checkout', '-b', branch, base)
            path, raw = 'pending' + str(index) + '.py', ('value = ' + str(index) + '\n').encode()
            (self.root / path).write_bytes(raw)
            git(self.root, 'add', path)
            git(self.root, 'commit', '-m', 'Unpublished synthetic source ' + str(index))
            commit = git(self.root, 'rev-parse', 'HEAD').decode().strip()
            blob = git(self.root, 'rev-parse', 'HEAD:' + path).decode().strip()
            ref = 'refs/heads/' + branch
            rows.append({'asset_path': 'unpublished-commits/' + commit + '/' + path,
                'source_path': path, 'commit': commit, 'ref': ref, 'Git_blob_sha1': blob,
                'identity': consumer.identity(raw), 'credential_rule_counts': {},
                'lyric_or_embedded_media_rule_counts': {},
                'disposition': 'ALLOW_PRIVATE_SOURCE_RECOVERY_CANDIDATE'})
            branches.append({'commit': commit, 'ref': ref, 'unpublished_commit_count': 1,
                'unpublished_commits': [commit], 'unique_at_tip_paths': [
                    {'path': path, 'object': blob, 'type': 'blob', 'mode': '100644', 'bytes': len(raw)}]})
        self.original = self.root / '.runtime' / 'original.py'
        self.original.parent.mkdir()
        self.original.write_bytes(b'original = True\n')
        (self.root / '.runtime' / 'duplicate.py').write_bytes(self.original.read_bytes())
        self.old = {'status': 'PROPOSAL_ONLY_NO_ASSET_OR_BRANCH_CREATED', 'file_records': rows,
                    'empty_files_reconstruct_from_manifest': [], 'excluded_retained_local_no_upload': []}
        self.ignored = {'status': 'PROPOSAL_ONLY_NOT_COPIED_OR_PUBLISHED', 'files': [
            {'path': '.runtime/' + name, **consumer.identity(self.original.read_bytes()),
             'credential_rule_counts': {}, 'private_or_lyric_rule_counts': {},
             'disposition': 'UNPROVED_PLAIN_SOURCE_RECOVERY_CANDIDATE'}
            for name in ('original.py', 'duplicate.py')]}
        self.risk = {'files': []}
        self.published = {'live_remote_refs': {'refs/heads/published': base}, 'files': []}
        self.metadata = {'branches': branches}
        self.extra = {}
        self.output = self.directory / 'delivery'

    def tearDown(self):
        self.tmp.cleanup()

    def inputs(self):
        data = {'old_proposal': self.old, 'ignored_extension': self.ignored,
                'risk_list': self.risk, 'published_map': self.published,
                'commit_metadata': self.metadata, **self.extra}
        return {role: write_json(self.root / '.runtime' / 'pins' / (role + '.json'), value)
                for role, value in data.items()}

    def package(self, inputs=None):
        return producer.package(source_root=self.root, git_dir=self.root / '.git',
                                output=self.output, inputs=inputs or self.inputs())

    def good_archive(self):
        result = self.package()
        path = self.output / result['archive']
        with zipfile.ZipFile(path) as archive:
            manifest = json.loads(archive.read('RECOVERY-MANIFEST.json'))
            blobs = {r['sha256']: archive.read('blobs/' + r['sha256']) for r in manifest['blobs']}
        return result, manifest, blobs

    def test_complete_deduplicated_portable_recovery_and_exact_five_commit_bundle(self):
        result, manifest, _ = self.good_archive()
        self.assertFalse(result['GitHub_publication'])
        copies = [r for r in manifest['files'] if r['logical_path'].endswith(('original.py', 'duplicate.py'))]
        self.assertEqual(len(copies), 2)
        self.assertEqual(copies[0]['sha256'], copies[1]['sha256'])
        extracted = self.directory / 'portable'
        consumer.inspect_archive(self.output / result['archive'], result['sha256'], output=extracted)
        self.assertEqual((extracted / 'ignored-source/.runtime/original.py').read_bytes(), self.original.read_bytes())
        recovered = self.directory / 'recovered'
        recovered.mkdir()
        git(recovered, 'init', '--initial-branch=published')
        git(recovered, 'fetch', str(self.root), 'refs/heads/published:refs/heads/published')
        bundle = extracted / 'git-history/five-unpublished-commits.bundle'
        git(recovered, 'bundle', 'verify', str(bundle))
        for row in self.metadata['branches']:
            git(recovered, 'fetch', str(bundle), row['ref'] + ':refs/heads/restored-' + row['ref'].split('/')[-1])
            self.assertEqual(git(recovered, 'rev-parse', 'refs/heads/restored-' + row['ref'].split('/')[-1]).decode().strip(), row['commit'])

    def test_tampered_blob_rejected_even_when_archive_hash_is_recomputed(self):
        _, manifest, blobs = self.good_archive()
        sha = next(iter(blobs))
        blobs[sha] = b'tampered'
        path = self.directory / 'tampered.zip'
        digest = remake_zip(path, manifest, blobs)
        target = self.directory / 'not-created'
        with self.assertRaises(consumer.Refused):
            consumer.inspect_archive(path, digest, output=target)
        self.assertFalse(target.exists())

    def test_unsafe_logical_paths_refused(self):
        for value in ('../escape', '/absolute', 'C:/drive', 'a\\b', 'AUX.txt', 'a//b', 'a/../b', 'tail.'):
            with self.subTest(value=value), self.assertRaises(consumer.Refused):
                consumer.logical_path(value)

    def test_case_and_file_directory_collision_refused_before_extraction(self):
        _, manifest, blobs = self.good_archive()
        original = manifest['files'][0]
        for name in (original['logical_path'].upper(), original['logical_path'] + '/child'):
            changed = json.loads(json.dumps(manifest))
            changed['files'].append({**original, 'logical_path': name})
            path = self.directory / ('collision' + str(len(name)) + '.zip')
            digest = remake_zip(path, changed, blobs)
            target = self.directory / ('no-output' + str(len(name)))
            with self.assertRaises(consumer.Refused):
                consumer.inspect_archive(path, digest, output=target)
            self.assertFalse(target.exists())

    def test_duplicate_zip_member_refused(self):
        _, manifest, blobs = self.good_archive()
        sha = next(iter(blobs))
        path = self.directory / 'duplicate.zip'
        digest = remake_zip(path, manifest, blobs, [('blobs/' + sha, blobs[sha])])
        with self.assertRaises(consumer.Refused):
            consumer.inspect_archive(path, digest)

    def test_existing_output_and_link_ancestor_refused(self):
        result, _, _ = self.good_archive()
        target = self.directory / 'existing'
        target.mkdir()
        sentinel = target / 'sentinel.txt'
        sentinel.write_bytes(b'keep')
        with self.assertRaises(consumer.Refused):
            consumer.inspect_archive(self.output / result['archive'], result['sha256'], output=target)
        self.assertEqual(sentinel.read_bytes(), b'keep')
        link = self.directory / 'link'
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest('symlink creation unavailable in this runner')
        with self.assertRaises(consumer.Refused):
            consumer.inspect_archive(self.output / result['archive'], result['sha256'], output=link / 'fresh')

    def test_source_mutation_during_packaging_prevents_final_asset(self):
        original_write = producer._write_member
        changed = False
        def mutate(archive, name, raw):
            nonlocal changed
            original_write(archive, name, raw)
            if name.startswith('blobs/') and not changed:
                self.original.write_bytes(b'changed = True\n')
                changed = True
        with mock.patch.object(producer, '_write_member', side_effect=mutate):
            with self.assertRaisesRegex(consumer.Refused, 'source_changed_before_finalization'):
                self.package()
        self.assertFalse((self.output / 'djai-source-recovery.zip').exists())

    def test_pinned_input_mutation_rejected_before_output(self):
        inputs = self.inputs()
        Path(inputs['risk_list'][0]).write_bytes(b'{}')
        with self.assertRaisesRegex(consumer.Refused, 'input_manifest_SHA256_mismatch'):
            self.package(inputs)
        self.assertFalse(self.output.exists())

    def test_json_capture_argv_is_never_executed(self):
        self.old['file_records'].append({'asset_path': 'canonical-state/STAGED.patch',
            'identity': consumer.identity(b''), 'capture_command': ['malicious', 'command'],
            'credential_rule_counts': {}, 'lyric_or_embedded_media_rule_counts': {},
            'disposition': 'ALLOW_PRIVATE_SOURCE_RECOVERY_CANDIDATE'})
        with self.assertRaisesRegex(consumer.Refused, 'arbitrary_capture_command_refused'):
            self.package()
        self.assertFalse(self.output.exists())

    def test_pending_sha_blocks_all_path_aliases_and_complete_git_history(self):
        row = self.old['file_records'][0]
        self.risk['files'] = [{'path': '.runtime/unrelated.py', 'sha256': row['identity']['sha256']}]
        with self.assertRaisesRegex(consumer.Refused, 'risk_excluded_source_blocks_complete_history'):
            self.package()
        self.assertFalse(self.output.exists())

    def test_hard_rule_cannot_be_waived_by_fixture_review(self):
        self.extra['reviewed_fixtures'] = {'schema': 'djai-independent-source-fixture-review-v1',
            'files': [{'sha256': self.old['file_records'][0]['identity']['sha256'],
                'decision': 'independently_verified_no_real_secret_or_private_lyrics',
                'category': 'synthetic_fixture', 'source_paths': ['pending0.py'],
                'allowed_rule_counts': {'private_key_PEM_like': 1}}]}
        with self.assertRaisesRegex(consumer.Refused, 'invalid_or_hard_rule_fixture_exception'):
            self.package()
        self.assertFalse(self.output.exists())

    def _reviewed_toy(self, review_path):
        path = '.runtime/toy.py'
        raw = b"fixture = {'text': 'synthetic toy'}\n"
        (self.root / path).write_bytes(raw)
        pin = consumer.identity(raw)
        self.ignored['files'].append({'path': path, **pin, 'credential_rule_counts': {},
            'private_or_lyric_rule_counts': {}, 'disposition': 'UNPROVED_PLAIN_SOURCE_RECOVERY_CANDIDATE'})
        self.risk['files'].append({'path': path, 'sha256': pin['sha256']})
        self.extra['reviewed_fixtures'] = {'schema': 'djai-independent-source-fixture-review-v1',
            'files': [{**pin, 'decision': 'independently_verified_no_real_secret_or_private_lyrics',
                'category': 'synthetic_fixture', 'source_paths': [review_path],
                'allowed_rule_counts': {'structured_transcript_text': 1}}]}

    def test_exact_soft_fixture_exception_is_content_and_path_bound(self):
        self._reviewed_toy('.runtime/toy.py')
        _, manifest, _ = self.good_archive()
        row = next(r for r in manifest['files'] if r['logical_path'].endswith('/toy.py'))
        self.assertEqual(row['reviewed_soft_rule_exception'], {'structured_transcript_text': 1})

    def test_different_review_path_cannot_waive_same_hash(self):
        self._reviewed_toy('.runtime/not-toy.py')
        result = self.package()
        self.assertEqual(len(result['excluded_pending_review']), 1)
        self.assertTrue(result['excluded_pending_review'][0]['logical_path'].endswith('/toy.py'))

    def test_unlisted_new_blob_or_changed_ref_blocks_history(self):
        row = self.metadata['branches'][0]
        git(self.root, 'checkout', row['ref'].split('/')[-1])
        (self.root / 'unreviewed.py').write_bytes(b'unreviewed = True\n')
        git(self.root, 'add', 'unreviewed.py')
        git(self.root, 'commit', '-m', 'Unexpected extra commit')
        with self.assertRaisesRegex(consumer.Refused, 'unpublished_ref_changed'):
            self.package()
        self.assertFalse(self.output.exists())

    def test_media_path_and_symlink_source_are_not_capture_candidates(self):
        for name in ('audio.mp3', 'models/weights.bin', '.env', '.git/config'):
            with self.subTest(name=name), self.assertRaises(consumer.Refused):
                producer._local(self.root, name)
        link = self.root / '.runtime/alias.py'
        try:
            link.symlink_to(self.original)
        except OSError:
            self.skipTest('symlink creation unavailable in this runner')
        with self.assertRaises(consumer.Refused):
            producer._local(self.root, '.runtime/alias.py')


if __name__ == '__main__':
    unittest.main(verbosity=2)
