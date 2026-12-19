"""Cross-account backup/restore tests (#343): encrypted archive, direct copy, path guards and checksum verification."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('cstuhub_backup', ROOT / 'scripts/aws/cstuhub_backup.py')
backup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backup)

SRC_ACCOUNT = '111111111111'
DST_ACCOUNT = '222222222222'
PASSPHRASE = 'synthetic-backup-passphrase-123'


class FakeAwsAccount:
    """In-memory DynamoDB + S3 account supporting scan, batch-write-item, list-objects-v2, get/put-object."""

    def __init__(self, account_id, tables=None, objects=None, version_prefix='v'):
        self.account_id = account_id
        self.tables = {k: list(v) for k, v in (tables or {}).items()}
        self.objects = dict(objects or {})
        self.version_prefix = version_prefix
        self.version_counter = 0
        self.calls = []

    def __call__(self, service, operation, *args, region):
        self.calls.append((service, operation, args, region))
        option = lambda flag: args[args.index(flag) + 1]
        if (service, operation) == ('sts', 'get-caller-identity'):
            return {'Account': self.account_id}
        if (service, operation) == ('dynamodb', 'scan'):
            table = option('--table-name')
            items = self.tables.get(table, [])
            if '--select' in args and option('--select') == 'COUNT':
                return {'Count': len(items)}
            return {'Items': [json.loads(json.dumps(i)) for i in items]}
        if (service, operation) == ('dynamodb', 'batch-write-item'):
            raw = option('--request-items')
            payload = json.loads(Path(raw.removeprefix('file://')).read_text() if raw.startswith('file://') else raw)
            for table, reqs in payload.items():
                bucket = self.tables.setdefault(table, [])
                for req in reqs:
                    item = req['PutRequest']['Item']
                    key = backup.table_primary_key(table, item)
                    bucket[:] = [existing for existing in bucket if backup.table_primary_key(table, existing) != key]
                    bucket.append(item)
            return {'UnprocessedItems': {}}
        if (service, operation) == ('s3api', 'list-objects-v2'):
            contents = [{'Key': k, 'Size': len(v)} for k, v in sorted(self.objects.items())]
            return {'Contents': contents, 'IsTruncated': False}
        if (service, operation) == ('s3api', 'get-object'):
            key = option('--key')
            out_path = Path(args[-1])
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(self.objects[key])
            return {'ContentLength': len(self.objects[key])}
        if (service, operation) == ('s3api', 'put-object'):
            key = option('--key')
            body_path = Path(option('--body'))
            self.objects[key] = body_path.read_bytes()
            self.version_counter += 1
            return {'VersionId': f'{self.version_prefix}-{self.version_counter}'}
        raise AssertionError(f'Unexpected AWS call: {service} {operation} {args}')


def sample_source():
    tables = {
        'CSTUHub-Users': [{'id': {'S': 'u1'}, 'displayName': {'S': 'staff'}}],
        'CSTUHub-IdentityLinks': [{'subjectKey': {'S': 'sub-1'}, 'userId': {'S': 'u1'}}],
        'CSTUHub-Partner': [{'id': {'S': 'p1'}, 'type': {'S': 'partner'}, 'name': {'S': 'Partner A'}}],
        'CSTUHub-Business': [
            {'id': {'S': 'b1'}, 'kind': {'S': 'agreement'}},
            {'id': {'S': 'doc-1'}, 'kind': {'S': 'document'},
             'objectKey': {'S': 'documents/ready/mou-1.pdf'},
             'storageVersionId': {'S': 'src-old-version-111'}},
        ],
        'CSTUHub-Sessions': [{'tokenHash': {'S': 'should-never-migrate'}}],
        'CSTUHub-LoginRate': [{'key': {'S': 'ip-1'}}],
    }
    objects = {
        'documents/ready/mou-1.pdf': b'%PDF-1.4 synthetic mou',
        'documents/ready/report-2.txt': b'hello thai \xe0\xb8\xaa\xe0\xb8\xa7\xe0\xb8\xb1\xe0\xb8\xaa\xe0\xb8\x94\xe0\xb8\xb5',
        'documents/staging/temp-upload.tmp': b'skip staging file',
    }
    return FakeAwsAccount(SRC_ACCOUNT, tables=tables, objects=objects)


def run_cli(argv, answers=(), **kwargs):
    output, replies = [], list(answers)
    code = backup.main(argv, ask=lambda prompt, secret=False: replies.pop(0), out=output.append, **kwargs)
    return code, '\n'.join(output)


class BackupGuardTests(unittest.TestCase):
    def test_export_refuses_output_path_inside_repository(self):
        inside = ROOT / 'docs' / 'leaked-backup.cstuhub.enc'
        code, text = run_cli(['export', '--out', str(inside)], aws=sample_source())
        self.assertNotEqual(code, 0)
        self.assertIn('repo', text.lower())
        self.assertFalse(inside.exists())

    def test_dry_run_lists_only_four_data_tables_and_never_sessions_or_loginrate(self):
        src = sample_source()
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / 'backup.enc'
            code, text = run_cli(['export', '--out', str(out_file), '--dry-run'], aws=src)
            self.assertEqual(code, 0, text)
            self.assertEqual(src.calls, [])
            for tbl in ('Users', 'IdentityLinks', 'Partner', 'Business'):
                self.assertIn(f'CSTUHub-{tbl}', text)
            self.assertNotIn('CSTUHub-Sessions', text)
            self.assertNotIn('CSTUHub-LoginRate', text)

    def test_copy_dry_run_prints_plan_without_calling_aws(self):
        src = sample_source()
        dst = FakeAwsAccount(DST_ACCOUNT)
        code, text = run_cli(
            ['copy', '--source-account', SRC_ACCOUNT, '--dest-account', DST_ACCOUNT, '--dry-run'],
            aws_factory=lambda profile: src if profile == 'src' else dst,
        )
        self.assertEqual(code, 0, text)
        self.assertEqual(src.calls, [])
        self.assertEqual(dst.calls, [])
        self.assertIn(SRC_ACCOUNT, text)
        self.assertIn(DST_ACCOUNT, text)
        self.assertNotIn('Sessions', text)
        self.assertNotIn('LoginRate', text)


class EncryptedExportRestoreTests(unittest.TestCase):
    def test_export_encrypts_then_restore_verifies_counts_and_sha256_checksums(self):
        src = sample_source()
        dst = FakeAwsAccount(DST_ACCOUNT)
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'cstuhub-backup.enc'
            code, text = run_cli(['export', '--out', str(archive)],
                                 answers=[PASSPHRASE, PASSPHRASE], aws=src)
            self.assertEqual(code, 0, text)
            self.assertTrue(archive.is_file())
            self.assertEqual(archive.stat().st_mode & 0o777, 0o600)
            raw = archive.read_bytes()
            # Encrypted payload must not expose plaintext PII/table content.
            self.assertNotIn(b'Partner A', raw)
            self.assertNotIn(b'should-never-migrate', raw)
            self.assertNotIn(b'%PDF-1.4 synthetic mou', raw)

            # Wrong passphrase must fail cleanly before touching destination AWS.
            bad_code, bad_text = run_cli(['restore', '--in', str(archive), '--yes'],
                                         answers=['wrong-passphrase-999'], aws=dst)
            self.assertNotEqual(bad_code, 0)
            self.assertIn('passphrase', bad_text.lower())
            self.assertEqual(dst.tables, {})
            self.assertEqual(dst.objects, {})

            # Correct passphrase restores only 4 tables + non-staging S3 objects and verifies checksums.
            ok_code, ok_text = run_cli(['restore', '--in', str(archive), '--yes'],
                                       answers=[PASSPHRASE], aws=dst)
            self.assertEqual(ok_code, 0, ok_text)
            self.assertEqual(set(dst.tables), {
                'CSTUHub-Users', 'CSTUHub-IdentityLinks', 'CSTUHub-Partner', 'CSTUHub-Business'
            })
            self.assertEqual(len(dst.tables['CSTUHub-Users']), 1)
            self.assertEqual(len(dst.tables['CSTUHub-Partner']), 1)
            self.assertEqual(set(dst.objects), {'documents/ready/mou-1.pdf', 'documents/ready/report-2.txt'})
            self.assertEqual(dst.objects['documents/ready/mou-1.pdf'], b'%PDF-1.4 synthetic mou')
            self.assertIn('verified', ok_text.lower())

    def test_restore_remaps_business_storage_version_id_to_destination_s3_version(self):
        src = sample_source()
        dst = FakeAwsAccount(DST_ACCOUNT, version_prefix='dst-ver')
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'cstuhub-backup.enc'
            self.assertEqual(run_cli(['export', '--out', str(archive)],
                                     answers=[PASSPHRASE, PASSPHRASE], aws=src)[0], 0)
            code, text = run_cli(['restore', '--in', str(archive), '--yes'], answers=[PASSPHRASE], aws=dst)
            self.assertEqual(code, 0, text)
            doc = next(i for i in dst.tables['CSTUHub-Business'] if i['id']['S'] == 'doc-1')
            self.assertNotEqual(doc['storageVersionId']['S'], 'src-old-version-111')
            self.assertTrue(doc['storageVersionId']['S'].startswith('dst-ver-'))
            # Ensure S3 put-object happened before Business batch-write-item.
            first_put = next(i for i, c in enumerate(dst.calls) if c[1] == 'put-object')
            last_put = max(i for i, c in enumerate(dst.calls) if c[1] == 'put-object')
            first_batch = next(i for i, c in enumerate(dst.calls) if c[1] == 'batch-write-item')
            self.assertLess(first_put, first_batch)
            self.assertLess(last_put, first_batch)
            self.assertIn('VersionId(s) remapped', text)

    def test_tampered_encrypted_archive_is_rejected_before_any_write(self):
        src = sample_source()
        dst = FakeAwsAccount(DST_ACCOUNT)
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'cstuhub-backup.enc'
            code, text = run_cli(['export', '--out', str(archive)],
                                 answers=[PASSPHRASE, PASSPHRASE], aws=src)
            self.assertEqual(code, 0, text)
            data = bytearray(archive.read_bytes())
            data[-1] ^= 0xFF
            archive.write_bytes(bytes(data))

            bad_code, bad_text = run_cli(['restore', '--in', str(archive), '--yes'],
                                         answers=[PASSPHRASE], aws=dst)
            self.assertNotEqual(bad_code, 0)
            self.assertIn('integrity', bad_text.lower())
            self.assertEqual(dst.tables, {})
            self.assertEqual(dst.objects, {})

    def test_restore_rejects_archive_containing_sessions_or_path_traversal(self):
        # Verify manifest validation rejects forbidden tables and unsafe S3 keys.
        with self.assertRaises(backup.Stop):
            backup.validate_manifest({'tables': {'CSTUHub-Sessions': 1}, 'objects': {}})
        with self.assertRaises(backup.Stop):
            backup.validate_manifest({'tables': {}, 'objects': {'../escape.txt': {'size': 1, 'sha256': '0' * 64}}})
        with self.assertRaises(backup.Stop):
            backup.validate_manifest({'tables': {}, 'objects': {'documents/staging/x': {'size': 1, 'sha256': '0' * 64}}})


class DirectCopyTests(unittest.TestCase):
    def test_direct_copy_transfers_four_tables_and_ready_objects_with_checksum_verification(self):
        src = sample_source()
        dst = FakeAwsAccount(DST_ACCOUNT)
        factories = {'src': src, 'dst': dst}
        code, text = run_cli(
            ['copy', '--source-account', SRC_ACCOUNT, '--dest-account', DST_ACCOUNT,
             '--source-profile', 'src', '--dest-profile', 'dst', '--yes'],
            aws_factory=lambda profile: factories[profile],
        )
        self.assertEqual(code, 0, text)
        self.assertEqual(set(dst.tables), {
            'CSTUHub-Users', 'CSTUHub-IdentityLinks', 'CSTUHub-Partner', 'CSTUHub-Business'
        })
        self.assertNotIn('CSTUHub-Sessions', dst.tables)
        self.assertNotIn('CSTUHub-LoginRate', dst.tables)
        self.assertEqual(set(dst.objects), {'documents/ready/mou-1.pdf', 'documents/ready/report-2.txt'})
        expected_sha = hashlib.sha256(b'%PDF-1.4 synthetic mou').hexdigest()
        self.assertEqual(hashlib.sha256(dst.objects['documents/ready/mou-1.pdf']).hexdigest(), expected_sha)
        self.assertIn('verified', text.lower())

    def test_direct_copy_stops_on_account_mismatch_before_any_write(self):
        src = sample_source()
        dst = FakeAwsAccount('999999999999')
        factories = {'src': src, 'dst': dst}
        code, text = run_cli(
            ['copy', '--source-account', SRC_ACCOUNT, '--dest-account', DST_ACCOUNT,
             '--source-profile', 'src', '--dest-profile', 'dst', '--yes'],
            aws_factory=lambda profile: factories[profile],
        )
        self.assertNotEqual(code, 0)
        self.assertIn(DST_ACCOUNT, text)
        self.assertEqual(dst.tables, {})
        self.assertEqual(dst.objects, {})


if __name__ == '__main__':
    unittest.main()
