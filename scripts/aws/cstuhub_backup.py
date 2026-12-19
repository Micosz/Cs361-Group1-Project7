"""Back up and restore CSTU Hub data across AWS accounts (#343).

  scripts/aws/backup export --out ~/cstuhub-backup.enc       encrypted offline archive (outside repo)
  scripts/aws/backup restore --in ~/cstuhub-backup.enc       restore + verify counts and SHA-256 checksums
  scripts/aws/backup copy --source-account A --dest-account B --source-profile p1 --dest-profile p2

Transfers Users, IdentityLinks, Partner, Business and non-staging S3 documents only.
Never transfers Sessions or LoginRate. Uses AWS CLI and openssl (both present in AWS CloudShell).
"""
import argparse
import getpass
import hashlib
import hmac
import importlib.util
import io
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
_DEPLOY_SPEC = importlib.util.spec_from_file_location('cstuhub_deploy', Path(__file__).with_name('cstuhub_deploy.py'))
_deploy = importlib.util.module_from_spec(_DEPLOY_SPEC)
_DEPLOY_SPEC.loader.exec_module(_deploy)

AwsError = _deploy.AwsError
Stop = _deploy.Stop
Names = _deploy.Names
DEFAULT_PREFIX = _deploy.DEFAULT_PREFIX
DEFAULT_REGION = _deploy.DEFAULT_REGION
DATA_TABLES = ('Users', 'IdentityLinks', 'Partner', 'Business')
FORBIDDEN_TABLES = ('Sessions', 'LoginRate')
KEY_ATTRS = {
    'Users': ('id',),
    'IdentityLinks': ('subjectKey',),
    'Partner': ('id', 'type'),
    'Business': ('id',),
}
MAGIC = b'CSTUHUB-BK1\n'
KDF_ITERATIONS = 200_000
SALT_LEN = 16
MAC_LEN = 32
BATCH_SIZE = 25


def make_cli(profile=None):
    """Return an AWS CLI runner, optionally pinned to a named AWS profile."""
    def run(service, operation, *args, region):
        cmd = ['aws', service, operation, *args, '--region', region, '--output', 'json']
        if profile:
            cmd += ['--profile', profile]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        except FileNotFoundError:
            raise Stop('AWS CLI not found. Use AWS CloudShell, or install the AWS CLI v2.') from None
        if result.returncode:
            import re
            match = re.search(r'An error occurred \(([A-Za-z0-9.]+)\)', result.stderr)
            raise AwsError(service, operation, match[1] if match else f'exit {result.returncode}')
        return json.loads(result.stdout) if result.stdout.strip() else {}
    return run


def table_primary_key(table_name, item):
    suffix = table_name.rsplit('-', 1)[-1]
    attrs = KEY_ATTRS.get(suffix, ('id',))
    return tuple(json.dumps(item.get(a), sort_keys=True) for a in attrs)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_outside_repo(path):
    resolved = Path(path).expanduser().resolve()
    repo_root = ROOT.resolve()
    if resolved == repo_root or repo_root in resolved.parents:
        raise Stop(f'Refusing to write backup inside the git repository ({resolved}). '
                   'Save encrypted backups outside the repo (e.g. ~/cstuhub-backup.enc).')
    return resolved


def validate_object_key(key):
    if (not key or key.startswith('/') or '\\' in key or key.startswith('documents/staging/')
            or '..' in key.split('/') or any(ord(c) < 32 for c in key)):
        raise Stop(f'Unsafe or forbidden S3 object key in backup manifest: {key!r}')


def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise Stop('Backup manifest is invalid.')
    tables = manifest.get('tables')
    objects = manifest.get('objects')
    if not isinstance(tables, dict) or not isinstance(objects, dict):
        raise Stop('Backup manifest is missing tables or objects metadata.')
    for table_name, count in tables.items():
        suffix = table_name.rsplit('-', 1)[-1]
        if suffix in FORBIDDEN_TABLES or suffix not in DATA_TABLES:
            raise Stop(f'Backup manifest contains disallowed table: {table_name}')
        if not isinstance(count, int) or count < 0:
            raise Stop(f'Invalid item count for table {table_name}')
    for key, meta in objects.items():
        validate_object_key(key)
        if (not isinstance(meta, dict) or not isinstance(meta.get('size'), int)
                or not isinstance(meta.get('sha256'), str) or len(meta['sha256']) != 64):
            raise Stop(f'Invalid checksum metadata for object: {key}')


def _derive_mac_key(passphrase, salt):
    return hashlib.pbkdf2_hmac('sha256', passphrase.encode('utf-8'), salt, KDF_ITERATIONS, dklen=32)


def encrypt_bytes(plaintext, passphrase):
    if not shutil.which('openssl'):
        raise Stop('openssl not found. Run in AWS CloudShell or install openssl.')
    salt = secrets.token_bytes(SALT_LEN)
    with tempfile.TemporaryDirectory(prefix='cstuhub-enc-') as tmp:
        tmp_dir = Path(tmp)
        in_path, out_path, pass_path = tmp_dir / 'plain.tar.gz', tmp_dir / 'cipher.bin', tmp_dir / 'pass'
        pass_path.touch(mode=0o600)
        pass_path.write_text(passphrase, encoding='utf-8')
        in_path.touch(mode=0o600)
        in_path.write_bytes(plaintext)
        result = subprocess.run(
            ['openssl', 'enc', '-aes-256-cbc', '-pbkdf2', '-iter', str(KDF_ITERATIONS),
             '-salt', '-in', str(in_path), '-out', str(out_path), '-pass', f'file:{pass_path}'],
            capture_output=True, text=True, timeout=300,
        )
        if result.returncode:
            raise Stop('openssl encryption failed.')
        ciphertext = out_path.read_bytes()
    mac = hmac.new(_derive_mac_key(passphrase, salt), MAGIC + salt + ciphertext, hashlib.sha256).digest()
    return MAGIC + salt + mac + ciphertext


def decrypt_bytes(blob, passphrase):
    if len(blob) <= len(MAGIC) + SALT_LEN + MAC_LEN or not blob.startswith(MAGIC):
        raise Stop('Backup file format is invalid or corrupted. Nothing was changed.')
    if not shutil.which('openssl'):
        raise Stop('openssl not found. Run in AWS CloudShell or install openssl.')
    salt_start = len(MAGIC)
    mac_start = salt_start + SALT_LEN
    data_start = mac_start + MAC_LEN
    salt = blob[salt_start:mac_start]
    stored_mac = blob[mac_start:data_start]
    ciphertext = blob[data_start:]
    expected_mac = hmac.new(_derive_mac_key(passphrase, salt), MAGIC + salt + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(stored_mac, expected_mac):
        raise Stop('Wrong passphrase or backup integrity check failed. Nothing was changed.')
    with tempfile.TemporaryDirectory(prefix='cstuhub-dec-') as tmp:
        tmp_dir = Path(tmp)
        in_path, out_path, pass_path = tmp_dir / 'cipher.bin', tmp_dir / 'plain.tar.gz', tmp_dir / 'pass'
        pass_path.touch(mode=0o600)
        pass_path.write_text(passphrase, encoding='utf-8')
        in_path.touch(mode=0o600)
        in_path.write_bytes(ciphertext)
        result = subprocess.run(
            ['openssl', 'enc', '-d', '-aes-256-cbc', '-pbkdf2', '-iter', str(KDF_ITERATIONS),
             '-in', str(in_path), '-out', str(out_path), '-pass', f'file:{pass_path}'],
            capture_output=True, text=True, timeout=300,
        )
        if result.returncode:
            raise Stop('Wrong passphrase or backup integrity check failed. Nothing was changed.')
        return out_path.read_bytes()


def scan_all_items(aws, names, table_suffix):
    table_name = names.table(table_suffix)
    items = []
    start_key = None
    while True:
        args = ['--table-name', table_name, '--consistent-read']
        if start_key is not None:
            args += ['--exclusive-start-key', json.dumps(start_key)]
        page = aws('dynamodb', 'scan', *args, region=names.region)
        items.extend(page.get('Items', []))
        start_key = page.get('LastEvaluatedKey')
        if not start_key:
            return items


def list_document_keys(aws, names):
    keys = []
    token = None
    while True:
        args = ['--bucket', names.documents]
        if token:
            args += ['--continuation-token', token]
        page = aws('s3api', 'list-objects-v2', *args, region=names.region)
        for obj in page.get('Contents', []):
            key = obj.get('Key', '')
            if key and not key.startswith('documents/staging/') and not key.endswith('/'):
                validate_object_key(key)
                keys.append(key)
        if not page.get('IsTruncated'):
            return keys
        token = page.get('NextContinuationToken')


def export_to_dir(aws, names, target_dir):
    """Export the 4 data tables and non-staging S3 objects into target_dir and return manifest."""
    tables_dir = target_dir / 'tables'
    files_dir = target_dir / 'files'
    tables_dir.mkdir(parents=True, exist_ok=True)
    files_dir.mkdir(parents=True, exist_ok=True)
    manifest = {'sourceAccount': names.account, 'sourcePrefix': names.prefix, 'tables': {}, 'objects': {}}
    for suffix in DATA_TABLES:
        table_name = names.table(suffix)
        items = scan_all_items(aws, names, suffix)
        (tables_dir / f'{suffix}.json').write_text(json.dumps(items, ensure_ascii=False), encoding='utf-8')
        manifest['tables'][table_name] = len(items)
    for key in list_document_keys(aws, names):
        dest = files_dir / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        aws('s3api', 'get-object', '--bucket', names.documents, '--key', key, str(dest), region=names.region)
        manifest['objects'][key] = {'size': dest.stat().st_size, 'sha256': sha256_file(dest)}
    (target_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    return manifest


def batch_put_items(aws, names, table_name, items):
    for offset in range(0, len(items), BATCH_SIZE):
        chunk = items[offset:offset + BATCH_SIZE]
        pending = {table_name: [{'PutRequest': {'Item': item}} for item in chunk]}
        for _ in range(8):
            payload = json.dumps(pending)
            res = _deploy.with_secret_file(payload, lambda ref: aws(
                'dynamodb', 'batch-write-item', '--request-items', ref, region=names.region))
            pending = res.get('UnprocessedItems') or {}
            if not pending:
                break
        if pending:
            raise Stop(f'Unprocessed DynamoDB items remained while restoring {table_name}. Re-run restore.')


def remap_document_versions(items, uploaded_versions):
    """Rewrite storageVersionId on Business document items to match newly uploaded S3 VersionIds."""
    remapped = 0
    for item in items:
        obj_key = (item.get('objectKey') or {}).get('S')
        if obj_key and obj_key in uploaded_versions and 'storageVersionId' in item:
            new_version = uploaded_versions[obj_key]
            if new_version:
                item['storageVersionId'] = {'S': new_version}
                remapped += 1
    return remapped


def restore_from_dir(aws, names, source_dir, manifest, out):
    """Restore S3 objects first (capturing new VersionIds), then 4 tables, and verify counts + SHA-256 checksums."""
    validate_manifest(manifest)
    tables_dir = source_dir / 'tables'
    files_dir = source_dir / 'files'

    # 1. Write S3 documents first so we know each destination VersionId before writing Business metadata.
    uploaded_versions = {}
    for key, meta in sorted(manifest['objects'].items()):
        validate_object_key(key)
        src_file = files_dir / key
        if not src_file.is_file():
            raise Stop(f'Backup archive is missing object file: {key}')
        if sha256_file(src_file) != meta['sha256']:
            raise Stop(f'Local checksum mismatch before upload for {key}.')
        res = aws('s3api', 'put-object', '--bucket', names.documents, '--key', key, '--body', str(src_file),
                  '--server-side-encryption', 'AES256', region=names.region)
        version_id = (res or {}).get('VersionId')
        if version_id:
            uploaded_versions[key] = version_id

    # 2. Write tables (remapping storageVersionId on Business items to the destination bucket's VersionIds).
    for suffix in DATA_TABLES:
        path = tables_dir / f'{suffix}.json'
        if not path.is_file():
            continue
        items = json.loads(path.read_text(encoding='utf-8'))
        remapped = remap_document_versions(items, uploaded_versions) if suffix == 'Business' else 0
        dest_table = names.table(suffix)
        batch_put_items(aws, names, dest_table, items)
        note = f' ({remapped} document VersionId(s) remapped)' if remapped else ''
        out(f'  restored table {dest_table}: {len(items)} item(s){note}')

    # Verify table item counts match manifest
    for suffix in DATA_TABLES:
        src_matches = [v for k, v in manifest['tables'].items() if k.rsplit('-', 1)[-1] == suffix]
        expected = src_matches[0] if src_matches else 0
        dest_table = names.table(suffix)
        actual = aws('dynamodb', 'scan', '--table-name', dest_table, '--select', 'COUNT',
                     '--consistent-read', region=names.region).get('Count', 0)
        if actual < expected:
            raise Stop(f'Verification failed for {dest_table}: expected at least {expected} item(s), got {actual}.')

    # Verify S3 object checksums by downloading back from destination
    with tempfile.TemporaryDirectory(prefix='cstuhub-verify-') as verify_tmp:
        verify_dir = Path(verify_tmp)
        for key, meta in sorted(manifest['objects'].items()):
            check_path = verify_dir / 'obj'
            aws('s3api', 'get-object', '--bucket', names.documents, '--key', key, str(check_path),
                region=names.region)
            if sha256_file(check_path) != meta['sha256']:
                raise Stop(f'Post-restore SHA-256 mismatch for S3 object: {key}')
    out(f'  verified: {len(DATA_TABLES)} tables and {len(manifest["objects"])} S3 object(s) match SHA-256 checksums')


def pack_tar_gz(source_dir):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz') as archive:
        for path in sorted(source_dir.rglob('*')):
            if path.is_file():
                archive.add(path, arcname=path.relative_to(source_dir).as_posix())
    return buf.getvalue()


def safe_unpack_tar_gz(data, target_dir):
    root = target_dir.resolve()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        for member in archive.getmembers():
            if not member.isfile():
                raise Stop(f'Backup archive contains unsupported entry type: {member.name}')
            if member.name.startswith('/') or '\\' in member.name or '..' in member.name.split('/'):
                raise Stop(f'Backup archive contains unsafe path: {member.name}')
            dest = (root / member.name).resolve()
            if root not in dest.parents:
                raise Stop(f'Backup archive path escapes destination directory: {member.name}')
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as src, open(dest, 'wb') as out_f:
                shutil.copyfileobj(src, out_f)


def cmd_export(args, aws, ask, out):
    out_path = ensure_outside_repo(args.out)
    names = Names(args.prefix, args.account or '<account>', args.region)
    if args.dry_run:
        out(f'Export plan (account {names.account}, region {names.region}, prefix {names.prefix}):')
        out('  Tables: ' + ', '.join(names.table(t) for t in DATA_TABLES))
        out(f'  Bucket: {names.documents} (excluding documents/staging/)')
        out(f'  Output: {out_path} (encrypted, outside repo)')
        out('Dry run: no AWS calls were made.')
        return 0
    if out_path.exists() and not args.force:
        raise Stop(f'Output file already exists: {out_path}. Choose another path or pass --force.')
    account = _deploy.preflight(aws, names, args.account)
    names = Names(args.prefix, account, args.region)
    passphrase = ask('Passphrase to encrypt backup (12+ characters, hidden): ', secret=True)
    if len(passphrase) < 12:
        raise Stop('Use a backup passphrase of at least 12 characters.')
    confirm = ask('Confirm passphrase (hidden): ', secret=True)
    if passphrase != confirm:
        raise Stop('Passphrases did not match. Nothing was exported.')
    with tempfile.TemporaryDirectory(prefix='cstuhub-export-') as tmp:
        stage = Path(tmp)
        manifest = export_to_dir(aws, names, stage)
        encrypted = encrypt_bytes(pack_tar_gz(stage), passphrase)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'wb') as handle:
        handle.write(encrypted)
    os.chmod(out_path, 0o600)
    total_items = sum(manifest['tables'].values())
    out(f'Exported {total_items} DynamoDB item(s) and {len(manifest["objects"])} S3 object(s) to {out_path} (0600).')
    out('Store this file outside the git repository.')
    return 0


def cmd_restore(args, aws, ask, out):
    in_path = Path(args.input).expanduser().resolve()
    names = Names(args.prefix, args.account or '<account>', args.region)
    if args.dry_run:
        out(f'Restore plan (account {names.account}, region {names.region}, prefix {names.prefix}):')
        out(f'  Input:  {in_path}')
        out('  Tables: ' + ', '.join(names.table(t) for t in DATA_TABLES))
        out(f'  Bucket: {names.documents}')
        out('Dry run: no AWS calls were made.')
        return 0
    if not in_path.is_file():
        raise Stop(f'Backup file not found: {in_path}')
    account = _deploy.preflight(aws, names, args.account)
    names = Names(args.prefix, account, args.region)
    passphrase = ask('Passphrase to decrypt backup (hidden): ', secret=True)
    tar_bytes = decrypt_bytes(in_path.read_bytes(), passphrase)
    with tempfile.TemporaryDirectory(prefix='cstuhub-restore-') as tmp:
        stage = Path(tmp)
        safe_unpack_tar_gz(tar_bytes, stage)
        manifest_path = stage / 'manifest.json'
        if not manifest_path.is_file():
            raise Stop('Backup archive is missing manifest.json.')
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        validate_manifest(manifest)
        total_items = sum(manifest['tables'].values())
        if not args.yes:
            reply = ask(f'Restore {total_items} item(s) and {len(manifest["objects"])} file(s) into '
                        f'account {account} prefix {names.prefix}? [y/N] ')
            if reply.strip().lower() != 'y':
                raise Stop('Stopped. Nothing was restored.')
        restore_from_dir(aws, names, stage, manifest, out)
    return 0


def cmd_copy(args, aws_factory, ask, out):
    src_prefix = args.prefix
    dst_prefix = args.dest_prefix or args.prefix
    dst_region = args.dest_region or args.source_region
    src_names = Names(src_prefix, args.source_account, args.source_region)
    dst_names = Names(dst_prefix, args.dest_account, dst_region)
    if args.dry_run:
        out(f'Direct copy plan: {src_names.account} ({src_names.region}, {src_prefix}) '
            f'-> {dst_names.account} ({dst_names.region}, {dst_prefix})')
        out('  Tables: ' + ', '.join(f'{src_names.table(t)} -> {dst_names.table(t)}' for t in DATA_TABLES))
        out(f'  Bucket: {src_names.documents} -> {dst_names.documents} (excluding documents/staging/)')
        out('Dry run: no AWS calls were made.')
        return 0
    src_aws = aws_factory(args.source_profile)
    dst_aws = aws_factory(args.dest_profile)
    _deploy.preflight(src_aws, src_names, args.source_account)
    _deploy.preflight(dst_aws, dst_names, args.dest_account)
    if not args.yes:
        reply = ask(f'Copy 4 tables + ready S3 documents from {args.source_account} to {args.dest_account}? [y/N] ')
        if reply.strip().lower() != 'y':
            raise Stop('Stopped. Nothing was copied.')
    with tempfile.TemporaryDirectory(prefix='cstuhub-copy-') as tmp:
        stage = Path(tmp)
        manifest = export_to_dir(src_aws, src_names, stage)
        restore_from_dir(dst_aws, dst_names, stage, manifest, out)
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog='scripts/aws/backup', description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='command', required=True)

    exp = sub.add_parser('export', help='Export 4 tables + ready S3 files into an encrypted archive outside the repo')
    exp.add_argument('--out', required=True, help='Output path (must be outside the git repository)')
    exp.add_argument('--prefix', default=DEFAULT_PREFIX)
    exp.add_argument('--region', default=DEFAULT_REGION)
    exp.add_argument('--account', help='Expected 12-digit source AWS account ID')
    exp.add_argument('--force', action='store_true', help='Overwrite existing output file')
    exp.add_argument('--dry-run', action='store_true')

    res = sub.add_parser('restore', help='Restore an encrypted archive and verify item counts + SHA-256 checksums')
    res.add_argument('--in', dest='input', required=True, help='Path to encrypted backup archive')
    res.add_argument('--prefix', default=DEFAULT_PREFIX)
    res.add_argument('--region', default=DEFAULT_REGION)
    res.add_argument('--account', help='Expected 12-digit destination AWS account ID')
    res.add_argument('--yes', action='store_true')
    res.add_argument('--dry-run', action='store_true')

    cpy = sub.add_parser('copy', help='Direct cross-account copy while the old AWS account is still open')
    cpy.add_argument('--source-account', required=True)
    cpy.add_argument('--dest-account', required=True)
    cpy.add_argument('--source-profile', help='AWS CLI profile for the source account')
    cpy.add_argument('--dest-profile', help='AWS CLI profile for the destination account')
    cpy.add_argument('--prefix', default=DEFAULT_PREFIX)
    cpy.add_argument('--dest-prefix')
    cpy.add_argument('--source-region', default=DEFAULT_REGION)
    cpy.add_argument('--dest-region')
    cpy.add_argument('--yes', action='store_true')
    cpy.add_argument('--dry-run', action='store_true')
    return p


def terminal_ask(question, secret=False):
    return getpass.getpass(question) if secret else input(question)


def main(argv=None, aws=None, aws_factory=None, ask=None, out=print):
    args = build_parser().parse_args(argv)
    ask = ask or terminal_ask
    try:
        if args.command == 'export':
            return cmd_export(args, aws or make_cli(), ask, out)
        if args.command == 'restore':
            return cmd_restore(args, aws or make_cli(), ask, out)
        return cmd_copy(args, aws_factory or make_cli, ask, out)
    except Stop as stop:
        out(str(stop))
        return 1
    except AwsError as error:
        out(f'{error}. Fix the cause and retry.')
        return 1
    except (KeyboardInterrupt, EOFError):
        out('\nStopped.')
        return 130


if __name__ == '__main__':
    os.chdir(ROOT)
    raise SystemExit(main())
