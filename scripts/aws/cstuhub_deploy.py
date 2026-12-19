"""Deploy CSTU Hub (structure and code, no data) into an AWS account, e.g. from AWS CloudShell.

  scripts/aws/deploy                      deploy or update (asks once, then runs to the end)
  scripts/aws/deploy --waf                also create CloudFront WAF in us-east-1 and attach to Amplify
  scripts/aws/deploy --dry-run [--waf]    show the plan only, no AWS calls
  scripts/aws/deploy --set-tu-key         add or replace the TU API key later
  scripts/aws/deploy --prefix t1 --cleanup-test   delete a test deployment (never the production names)

Needs Python 3.9+, the AWS CLI, git, Node.js and npm, all present in AWS CloudShell. No boto3.
"""
import argparse
import base64
import getpass
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PREFIX = 'cstuhub'
DEFAULT_REGION = 'ap-southeast-1'
WAF_REGION = 'us-east-1'  # AWS requires CLOUDFRONT-scoped WAF Web ACLs in us-east-1
PREFIX_PATTERN = r'[a-z][a-z0-9-]{1,15}[a-z0-9]'  # 3-17: bucket names stay within 63 characters
EMAIL_PATTERN = r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
REPO_PATTERN = r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+'
STUDENT_SCOPE = 'cs-program'
FUNCTIONS = ('CSTUHubAuth', 'tuAuthLogin', 'fetchPartnersData', 'getPublicPartners')
TABLES = ('Users', 'IdentityLinks', 'Sessions', 'LoginRate', 'Partner', 'Business')
RETAINED_TABLES = ('Users', 'IdentityLinks', 'Partner', 'Business')
# Course test accounts shown on /login.html, with the role each one gets in the program scope.
ACCOUNTS = (('studenta', 'student'), ('studentb', 'student'), ('coordinatora', 'coordinator'),
            ('coordinatorb', 'coordinator'), ('staff', 'staff'), ('executive', 'executive'),
            ('employee', None))
ITERATIONS = 600_000  # must match backend/auth/course_accounts.py
NO_CHANGES = ("didn't contain changes", 'No updates are to be performed')
sleep = time.sleep


class AwsError(Exception):
    """An AWS CLI call failed. Carries the AWS error code only, never the response body."""

    def __init__(self, service, operation, code):
        super().__init__(f'AWS {service} {operation} failed ({code})')
        self.service, self.operation, self.code = service, operation, code


class Stop(Exception):
    """Stop with a message that tells the user what to do next."""


def parse_github_repo(remote_url):
    """Extract owner/repo from a GitHub HTTPS or SSH git remote URL, or return None."""
    if not remote_url:
        return None
    text = remote_url.strip()
    match = re.fullmatch(r'(?:https://github\.com/|git@github\.com:)([^/\s]+/[^/\s]+?)(?:\.git)?/?', text)
    if not match:
        return None
    repo = match[1]
    if '..' in repo or not re.fullmatch(REPO_PATTERN, repo):
        return None
    return repo


def cli(service, operation, *args, region):
    """Run one AWS CLI call and return its JSON output."""
    try:
        result = subprocess.run(['aws', service, operation, *args, '--region', region, '--output', 'json'],
                                capture_output=True, text=True, timeout=900)
    except FileNotFoundError:
        raise Stop('AWS CLI not found. Use AWS CloudShell, or install the AWS CLI v2.') from None
    if result.returncode:
        match = re.search(r'An error occurred \(([A-Za-z0-9.]+)\)', result.stderr)
        if not match and re.search(r'(?i)token.*expired|expired.*token|credentials', result.stderr):
            raise AwsError(service, operation, 'ExpiredToken')
        raise AwsError(service, operation, match[1] if match else f'exit {result.returncode}')
    return json.loads(result.stdout) if result.stdout.strip() else {}


def preflight(aws, names, expected_account):
    try:
        account = aws('sts', 'get-caller-identity', region=names.region)['Account']
    except AwsError as error:
        if error.code in ('ExpiredToken', 'ExpiredTokenException', 'InvalidClientTokenId', 'UnrecognizedClientException'):
            raise Stop('AWS credentials are missing or expired. In CloudShell they are automatic; '
                       'elsewhere run `aws login` (or `aws configure`) and try again.') from None
        raise
    if expected_account and account != expected_account:
        raise Stop(f'Signed in to account {account}, but --account {expected_account} was given. Nothing was changed.')
    return account


class Names:
    """Resource names for one deployment. The default prefix gives the production names."""

    def __init__(self, prefix, account='<account>', region=DEFAULT_REGION):
        self.prefix, self.account, self.region = prefix, account, region
        self.production = prefix == DEFAULT_PREFIX
        self.bootstrap, self.frontend, self.data, self.backend, self.waf = (
            f'{prefix}-{part}' for part in ('bootstrap', 'frontend', 'data', 'backend', 'waf'))
        self.stacks = (self.bootstrap, self.frontend, self.data, self.backend)
        self.auth_secret, self.tu_secret = f'{prefix}/auth', f'{prefix}/tu'
        self.artifacts = f'{prefix}-artifacts-{account}-{region}'
        self.documents = f'{prefix}-private-documents-{account}-{region}'
        self.documents_backup = f'{prefix}-documents-backup-{account}-{region}'
        self.deploy_role = 'CSTUHubGitHubAuthDeployRole' if self.production else f'{prefix}-GitHubAuthDeployRole'
        self.web_acl = 'CSTUHub-Singapore-Firewall' if self.production else f'{prefix}-Firewall'
        self.alerts_topic = 'CSTUHub-System-Alerts' if self.production else f'{prefix}-System-Alerts'
        self.dashboard = 'CSTUHub-System-Monitoring-Singapore' if self.production else f'{prefix}-System-Monitoring'
        self.budget = 'CSTUHub-Monthly-Budget' if self.production else f'{prefix}-Monthly-Budget'

    def table(self, name):
        return f'CSTUHub-{name}' if self.production else f'{self.prefix}-{name}'

    def function(self, name):
        return name if self.production else f'{self.prefix}-{name}'


def plan(names, commit='<HEAD>', waf=False, repo=None, has_github_token=False):
    """Ordered steps of a deploy. Pure: used by --dry-run and printed before confirmation."""
    repo_label = repo or '<owner/repo>'
    site_mode = f'Amplify GitHub build ({repo_label} main)' if has_github_token else 'npm run build -> Amplify ZIP deploy'
    steps = [
        ('stack', names.bootstrap, f'GitHub OIDC provider + deploy role {names.deploy_role} for {repo_label} (main)'),
        ('stack', names.frontend, 'Amplify app + Lambda artifact bucket ' + names.artifacts),
        ('stack', names.data, 'DynamoDB (PITR + deletion protection) '
         + ', '.join(names.table(t) for t in TABLES)
         + f' + S3 {names.documents} -> ready backup {names.documents_backup}'),
        ('secret', names.auth_secret, 'CSRF / identity secrets + course test accounts'),
        ('accounts', names.table('Users'), 'course test accounts: ' + ', '.join(a for a, _ in ACCOUNTS)),
        ('package', commit, 'Lambda ' + ', '.join(names.function(f) for f in FUNCTIONS)),
        ('stack', names.backend, f'Lambda x4 (90d logs) + HTTP API (50 rps / 100 burst) + 10 alarms -> SNS '
         f'{names.alerts_topic} + dashboard {names.dashboard} + AWS Budget {names.budget}'),
        ('stack', names.frontend, 'Amplify /api rewrites -> HTTP API'),
    ]
    if waf:
        steps += [
            ('stack', f'{names.waf} ({WAF_REGION})',
             f'CloudFront WAF {names.web_acl} (with MoU proposal upload exception)'),
            ('waf', names.frontend, f'associate {names.web_acl} with Amplify app'),
        ]
    steps += [
        ('website', names.frontend, site_mode),
        ('smoke', names.frontend, 'catalog, login/session/logout, 403 / 200 on Overview'),
        ('github', repo_label, 'ask before switching GitHub Actions auto-deploy variables'),
    ]
    return steps


def show_plan(steps, names, out):
    out(f'Region {names.region} · prefix {names.prefix} · account {names.account}')
    for number, (kind, target, detail) in enumerate(steps, 1):
        out(f'  {number}. [{kind}] {target}: {detail}')


# ---------------------------------------------------------------- CloudFormation

def stack(aws, names, name, region=None):
    """The stack's description, or None when it does not exist (deleted stacks count as absent)."""
    target_region = region or names.region
    try:
        found = aws('cloudformation', 'describe-stacks', '--stack-name', name, region=target_region)['Stacks'][0]
    except AwsError as error:
        if error.code == 'ValidationError':
            return None
        raise
    return None if found['StackStatus'] == 'DELETE_COMPLETE' else found


def outputs(found):
    return {row['OutputKey']: row['OutputValue'] for row in (found or {}).get('Outputs', [])}


def wait_stack(aws, names, name, region=None):
    target_region = region or names.region
    while True:
        found = stack(aws, names, name, region=target_region)
        status = found['StackStatus']
        if not status.endswith('_IN_PROGRESS'):
            if status in ('CREATE_COMPLETE', 'UPDATE_COMPLETE'):
                return found
            raise Stop(f'Stack {name} ({target_region}) ended in {status}. Open CloudFormation > {name} > Events '
                       'for the reason, fix it, then run the same command again.')
        sleep(10)


def apply_stack(aws, names, name, template, parameters, confirm_each, ask, out, previous_template=False, region=None):
    """Create or update one stack through a reviewed change set; return its outputs."""
    target_region = region or names.region
    current = stack(aws, names, name, region=target_region)
    if current and current['StackStatus'] == 'ROLLBACK_COMPLETE':
        raise Stop(f'Stack {name} ({target_region}) failed to create earlier (ROLLBACK_COMPLETE). '
                   'Delete it in CloudFormation, then run the same command again.')
    change_set = f'deploy-{int(time.time())}'
    body = ['--use-previous-template'] if previous_template else ['--template-body', f'file://{ROOT / template}']
    encoded_params = json.dumps([dict(ParameterKey=k, **({'UsePreviousValue': True} if v is None else
                                                         {'ParameterValue': v})) for k, v in parameters.items()])
    with_secret_file(encoded_params, lambda ref: aws(
        'cloudformation', 'create-change-set', '--stack-name', name, '--change-set-name', change_set,
        '--change-set-type', 'UPDATE' if current else 'CREATE', *body,
        '--parameters', ref, '--capabilities', 'CAPABILITY_NAMED_IAM', region=target_region))
    while True:
        described = aws('cloudformation', 'describe-change-set', '--stack-name', name,
                        '--change-set-name', change_set, region=target_region)
        if described['Status'] not in ('CREATE_PENDING', 'CREATE_IN_PROGRESS'):
            break
        sleep(3)
    if described['Status'] == 'FAILED':
        aws('cloudformation', 'delete-change-set', '--stack-name', name, '--change-set-name', change_set,
            region=target_region)
        if any(text in described.get('StatusReason', '') for text in NO_CHANGES):
            out(f'  {name}: no changes')
            return outputs(current)
        raise Stop(f'Change set for {name} failed: {described.get("StatusReason", "unknown reason")}')
    if confirm_each:
        out(f'  Changes to {name}:')
        changes = list(described.get('Changes', []))
        token = described.get('NextToken')
        while token:
            more = aws('cloudformation', 'describe-change-set', '--stack-name', name, '--change-set-name', change_set,
                       '--next-token', token, region=target_region)
            changes += more.get('Changes', [])
            token = more.get('NextToken')
        out(f'    {len(changes)} change(s)')
        for change in changes:
            row = change['ResourceChange']
            out(f'    {row["Action"]} {row["LogicalResourceId"]} ({row["ResourceType"]})'
                f' replacement={row.get("Replacement", "-")}')
        if ask(f'Apply these changes to {name}? [y/N] ').strip().lower() != 'y':
            aws('cloudformation', 'delete-change-set', '--stack-name', name, '--change-set-name', change_set,
                region=target_region)
            raise Stop(f'Stopped before changing {name}. Nothing else was changed after this point.')
    aws('cloudformation', 'execute-change-set', '--stack-name', name, '--change-set-name', change_set,
        region=target_region)
    out(f'  {name}: applying ...')
    return outputs(wait_stack(aws, names, name, region=target_region))


def has_github_oidc_provider(aws, names):
    """Return True if the account already has the GitHub Actions OIDC identity provider."""
    providers = aws('iam', 'list-open-id-connect-providers', region=names.region).get('OpenIDConnectProviderList', [])
    return any(p.get('Arn', '').endswith(':oidc-provider/token.actions.githubusercontent.com') for p in providers)


def associate_waf(aws, web_acl_arn, app_arn, out):
    """Attach the global CloudFront Web ACL in us-east-1 to the Amplify Hosting app."""
    for attempt in range(6):
        try:
            aws('wafv2', 'associate-web-acl', '--web-acl-arn', web_acl_arn, '--resource-arn', app_arn,
                region=WAF_REGION)
            out('  WAF: associated with Amplify app')
            return
        except AwsError as error:
            if error.code != 'WAFUnavailableEntityException' or attempt == 5:
                raise
            sleep(5)


# ---------------------------------------------------------------- secrets and course accounts

def password_digest(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ITERATIONS).hex()


def user_id(names, username):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f'cstuhub:{names.prefix}:{username}'))


def with_secret_file(value, action):
    """Pass secret values to the AWS CLI through a private temporary file, never on the command line."""
    with tempfile.TemporaryDirectory(prefix='cstuhub-secret-') as directory:
        path = Path(directory) / 'secret.json'
        path.touch(mode=0o600)
        path.write_text(value)
        return action(f'file://{path}')


def read_secret(aws, names, secret_id):
    try:
        return aws('secretsmanager', 'get-secret-value', '--secret-id', secret_id, region=names.region)
    except AwsError as error:
        if error.code == 'ResourceNotFoundException':
            return None
        raise


def write_secret(aws, names, secret_id, value):
    """Create the secret or add a new version; return the VersionId."""
    if read_secret(aws, names, secret_id) is None:
        result = with_secret_file(value, lambda ref: aws(
            'secretsmanager', 'create-secret', '--name', secret_id, '--secret-string', ref, region=names.region))
    else:
        result = with_secret_file(value, lambda ref: aws(
            'secretsmanager', 'put-secret-value', '--secret-id', secret_id, '--secret-string', ref,
            region=names.region))
    return result['VersionId']


def check_password(aws, names, password):
    """Before any change: an existing auth secret must match the password; return it (or None)."""
    existing = read_secret(aws, names, names.auth_secret)
    if existing:
        try:
            entries = json.loads(json.loads(existing['SecretString'])['courseAccounts'])
            staff = next((e for e in entries if e['username'] == 'staff'), None)
        except (KeyError, TypeError, ValueError):
            staff = None
        if staff is None:
            raise Stop(f'Secret {names.auth_secret} exists but has no course account "staff". '
                       'Use another --prefix, or delete that secret first.')
        if password_digest(password, staff['salt']) != staff['passwordHash']:
            raise Stop('This deployment already has course test accounts with a different password. '
                       'Enter the same password as last time. Nothing was changed.')
    return existing


def auth_secret(aws, names, password, existing):
    """Reuse the checked existing auth secret, or create it. Return its VersionId."""
    if existing:
        return existing['VersionId']
    accounts = []
    for username, _ in ACCOUNTS:
        salt = secrets.token_hex(16)
        accounts.append(dict(username=username, userId=user_id(names, username), salt=salt,
                             passwordHash=password_digest(password, salt)))
    value = json.dumps(dict(sessionCsrf=_b64(secrets.token_bytes(32)),
                            identityHmac=_b64(secrets.token_bytes(32)), courseAccounts=json.dumps(accounts)))
    return write_secret(aws, names, names.auth_secret, value)


def _b64(raw):
    return base64.b64encode(raw).decode()


def dynamo(value):
    if isinstance(value, bool):
        return {'BOOL': value}
    if isinstance(value, int):
        return {'N': str(value)}
    if isinstance(value, str):
        return {'S': value}
    if isinstance(value, list):
        return {'L': [dynamo(item) for item in value]}
    return {'M': {key: dynamo(item) for key, item in value.items()}}


def seed_accounts(aws, names, out):
    """Add the course test users once. Existing rows (and any roles changed since) are left alone."""
    now = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    added = 0
    for username, role in ACCOUNTS:
        grant = dict(id=user_id(names, f'{username}:grant'), role=role, scopeId=STUDENT_SCOPE, active=True,
                     grantedBy='system:deploy', grantedAt=now)
        capability = dict(name='manageRoles', scopeId=STUDENT_SCOPE, active=True, grantedBy='system:deploy',
                          grantedAt=now)
        item = dict(id=user_id(names, username), authProvider='course-test', displayName=username,
                    identityVerified=True, active=True, authzVersion=1,
                    grants=[grant] if role else [], capabilities=[capability] if role == 'executive' else [])
        try:
            aws('dynamodb', 'put-item', '--table-name', names.table('Users'), '--item',
                json.dumps({k: dynamo(v) for k, v in item.items()}),
                '--condition-expression', 'attribute_not_exists(id)', region=names.region)
            added += 1
        except AwsError as error:
            if error.code != 'ConditionalCheckFailedException':
                raise
    out(f'  course test accounts: {added} added, {len(ACCOUNTS) - added} already present')


# ---------------------------------------------------------------- Lambda artifacts, GitHub API and website

class Tools:
    """Local work that is not an AWS call: git, GitHub API, packaging, build and HTTPS. Replaced by a fake in tests."""

    def commit(self):
        dirty = subprocess.run(['git', '-C', str(ROOT), 'status', '--porcelain', '--', 'backend', 'public', 'scripts',
                                'package.json', 'package-lock.json', 'infra'], capture_output=True, text=True)
        if dirty.returncode or dirty.stdout.strip():
            raise Stop('Commit or stash local changes under backend/, public/, scripts/ or infra/ first; '
                       'the deploy uses the committed HEAD.')
        return subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()

    def repo(self):
        result = subprocess.run(['git', '-C', str(ROOT), 'remote', 'get-url', 'origin'],
                                capture_output=True, text=True)
        if result.returncode:
            return None
        return parse_github_repo(result.stdout)

    def package(self, function, output):
        script = 'package-auth-lambda.py' if function == 'CSTUHubAuth' else 'package-node-lambda.py'
        args = [] if function == 'CSTUHubAuth' else [function]
        self._run(['python3', str(ROOT / 'scripts' / script), *args, str(output)], f'packaging {function}')

    def build_site(self, output):
        self._run(['npm', 'run', 'build'], 'npm run build')
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
            for path in sorted((ROOT / 'public').rglob('*')):
                if path.is_file() and path.name != '.DS_Store':
                    archive.write(path, path.relative_to(ROOT / 'public').as_posix())

    def upload(self, url, path):
        request = Request(url, data=Path(path).read_bytes(), method='PUT')
        with build_opener(_NoRedirect()).open(request, timeout=120):
            pass

    def set_github_variable(self, repo, token, name, value):
        """Create or update one GitHub Actions repository variable using the GitHub REST API (no gh CLI)."""
        headers = {
            'Authorization': f'Bearer {token}',
            'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28',
            'Content-Type': 'application/json',
            'User-Agent': 'cstuhub-deploy',
        }
        payload = json.dumps({'name': name, 'value': value}).encode()
        base = f'https://api.github.com/repos/{repo}/actions/variables'
        opener = build_opener(_NoRedirect())
        try:
            with opener.open(Request(f'{base}/{name}', data=payload, headers=headers, method='PATCH'), timeout=30):
                return
        except HTTPError as error:
            if error.code != 404:
                raise RuntimeError(f'GitHub API HTTP {error.code}') from None
        try:
            with opener.open(Request(base, data=payload, headers=headers, method='POST'), timeout=30):
                return
        except HTTPError as error:
            raise RuntimeError(f'GitHub API HTTP {error.code}') from None

    def smoke(self, origin, password, out, tu_configured=False):
        smoke(origin, password, out, tu_configured)

    @staticmethod
    def _run(command, label):
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=900)
        if result.returncode:
            raise Stop(f'{label} failed:\n{(result.stderr or result.stdout)[-1500:]}')


def upload_artifact(aws, names, key, path):
    """Upload once per commit; on a re-run reuse the version already there."""
    try:
        return aws('s3api', 'head-object', '--bucket', names.artifacts, '--key', key,
                   region=names.region)['VersionId']
    except AwsError as error:
        if error.code not in ('404', 'NotFound', 'NoSuchKey'):
            raise
    return aws('s3api', 'put-object', '--bucket', names.artifacts, '--key', key, '--body', str(path),
               '--server-side-encryption', 'AES256', region=names.region)['VersionId']


def publish_site(aws, names, tools, app_id, out, github_connected=False):
    if github_connected:
        job_id = aws('amplify', 'start-job', '--app-id', app_id, '--branch-name', 'main', '--job-type', 'RELEASE',
                     region=names.region)['jobSummary']['jobId']
    else:
        with tempfile.TemporaryDirectory(prefix='cstuhub-site-') as directory:
            archive = Path(directory) / 'site.zip'
            tools.build_site(archive)
            job = aws('amplify', 'create-deployment', '--app-id', app_id, '--branch-name', 'main', region=names.region)
            tools.upload(job['zipUploadUrl'], archive)
        job_id = job['jobId']
        aws('amplify', 'start-deployment', '--app-id', app_id, '--branch-name', 'main', '--job-id', job_id,
            region=names.region)
    for _ in range(120):
        status = aws('amplify', 'get-job', '--app-id', app_id, '--branch-name', 'main', '--job-id', job_id,
                     region=names.region)['job']['summary']['status']
        if status == 'SUCCEED':
            out('  website: deployed' + (' (from GitHub main)' if github_connected else ' (ZIP)'))
            return
        if status in ('FAILED', 'CANCELLED'):
            raise Stop(f'Amplify deployment {job_id} {status}. See Amplify > Deployments.')
        sleep(5)
    raise Stop('Amplify deployment is still running after 10 minutes; check Amplify > Deployments.')


def switch_github_variables(tools, repo, github_token, names, deploy_role_name, ask, out):
    """Ask before switching GitHub Actions repository variables; print manual instructions on failure."""
    variables = {
        'AWS_DEPLOY_ACCOUNT_ID': names.account,
        'AWS_DEPLOY_ROLE_NAME': deploy_role_name,
        'AWS_REGION': names.region,
    }
    if not repo:
        return False
    answer = ask(f'Switch GitHub Actions auto-deploy on {repo} to account {names.account} ({names.region})? [y/N] ')
    if answer.strip().lower() != 'y':
        out('  GitHub auto-deploy: unchanged (this AWS account is ready to test on its own).')
        return False
    if github_token:
        try:
            for key, value in variables.items():
                tools.set_github_variable(repo, github_token, key, value)
            out(f'  GitHub auto-deploy: switched {repo} variables to account {names.account} ({names.region}).')
            return True
        except Exception as error:
            out(f'  Could not update GitHub variables automatically ({error}). Set them manually:')
    else:
        out('  No GitHub token was provided. Set these repository variables manually:')
    out(f'  GitHub > {repo} > Settings > Secrets and variables > Actions > Variables:')
    for key, value in variables.items():
        out(f'    {key} = {value}')
    return False


# ---------------------------------------------------------------- smoke test (real HTTPS)

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def smoke(origin, password, out, tu_configured=False):
    """Check the live site end to end with the course test accounts. Raises Stop on the first failure."""

    def client():
        opener = build_opener(_NoRedirect(), HTTPCookieProcessor(http.cookiejar.CookieJar()))

        def call(path, data=None, csrf=None):
            headers = {'Cache-Control': 'no-cache'}
            if data is not None:
                headers.update({'Content-Type': 'application/json', 'Origin': origin, 'X-CSRF-Token': csrf})
            request = Request(origin + path, data=None if data is None else json.dumps(data).encode(),
                              headers=headers)
            try:
                with opener.open(request, timeout=30) as response:
                    try:
                        return response.status, response.headers, json.load(response)
                    except ValueError:  # e.g. the HTML shell before the /api rewrite is live
                        return response.status, response.headers, None
            except HTTPError as error:
                return error.code, error.headers, None
            except (URLError, OSError):  # a new Amplify domain may not resolve yet
                return 0, {}, None
        return call

    def check(condition, message):
        if not condition:
            raise Stop(f'Smoke test failed: {message}')

    for attempt in range(12):  # a fresh Amplify domain can take a minute to answer
        status, _, catalog = client()('/api/public/records')
        if status == 200 and catalog is not None:
            break
        sleep(10)
    check(status == 200 and catalog is not None, f'/api/public/records returned HTTP {status} or no JSON')
    status, _, partners = client()('/fetchPartnersData')
    check(status == 200 and isinstance(partners, list), '/fetchPartnersData did not return a list')

    def sign_in(username):
        call = client()
        status, headers, anonymous = call('/api/auth/session')
        check(status == 200 and anonymous, f'/api/auth/session returned HTTP {status}')
        check('no-store' in (headers.get('Cache-Control') or ''), '/api/auth/session is missing Cache-Control: no-store')
        status, _, body = call('/api/auth/login', {'username': username, 'password': password}, anonymous['csrfToken'])
        check(status == 200 and (body or {}).get('user'), f'{username} could not sign in (HTTP {status})')
        return call

    def sign_out(call):
        _, _, current = call('/api/auth/session')
        check(current and current.get('csrfToken'), 'no session to sign out of')
        call('/api/auth/logout', {}, current['csrfToken'])
        _, _, after = call('/api/auth/session')
        check(after is not None and after.get('user') is None, 'sign out left a session')

    if not tu_configured:
        # A non-course username goes to TU; without a key the backend must refuse it, not hang or let it in.
        call = client()
        _, _, anonymous = call('/api/auth/session')
        status, _, body = call('/api/auth/login', {'username': 'tu.smoke.check', 'password': 'not-a-real-one'},
                               (anonymous or {}).get('csrfToken'))
        check(status >= 400 and not (body or {}).get('user'), f'TU sign-in without a key returned HTTP {status}')

    student = sign_in('studenta')
    sign_out(student)
    coordinator = sign_in('coordinatora')
    check(coordinator('/api/overview')[0] == 403, 'coordinatora was not refused /api/overview (expected 403)')
    sign_out(coordinator)
    staff = sign_in('staff')
    check(staff('/api/overview')[0] == 200, 'staff could not open /api/overview')
    sign_out(staff)
    out('  smoke test: passed (catalog, sign in/out, 403 coordinator / 200 staff on Overview)')


# ---------------------------------------------------------------- commands

def check_ready(aws, names, existing):
    """Tools and Amplify quota, before anything is asked or created."""
    missing = [tool for tool in ('git', 'node', 'npm') if not shutil.which(tool)]
    if missing:
        raise Stop(f'Missing {", ".join(missing)}. Use AWS CloudShell, or install them and try again.')
    if names.frontend in existing:
        return  # the Amplify app already exists
    apps = len(aws('amplify', 'list-apps', '--max-results', '100', region=names.region).get('apps', []))
    try:
        quotas = aws('service-quotas', 'list-service-quotas', '--service-code', 'amplify',
                     region=names.region).get('Quotas', [])
    except AwsError:
        quotas = []  # unreadable quota: let CloudFormation report it if it is really full
    limit = next((q['Value'] for q in quotas if 'apps' in q.get('QuotaName', '').lower()), None)
    if limit is not None and apps >= limit:
        raise Stop(f'This account already has {apps} of {int(limit)} Amplify apps allowed in {names.region}. '
                   'Ask for more in Service Quotas > AWS Amplify (apps per Region), or delete an unused app.')


def ask_password(ask):
    password = ask('Password for all course test accounts (12+ characters, hidden): ', secret=True)
    if not 12 <= len(password) <= 100:
        raise Stop('Use a password of 12 to 100 characters.')
    return password


def ask_alert_email(ask, has_existing):
    prompt = ('Alert email for alarms and AWS Budget (Enter to keep current): '
              if has_existing else 'Alert email for alarms and AWS Budget: ')
    email = ask(prompt).strip()
    if not email and has_existing:
        return None
    if not email or len(email) > 254 or not re.fullmatch(EMAIL_PATTERN, email):
        raise Stop('Enter a valid alert email address (for example team@example.com) for alarm and AWS Budget '
                   'notifications.')
    return email


def ask_github_token(ask, repo, out, has_existing=False):
    if not repo:
        return ''
    if has_existing:
        return ask(f'GitHub token for {repo} (hidden, Enter to keep current GitHub link): ', secret=True).strip()
    out(f'GitHub integration ({repo}) — optional Fine-grained personal access token:')
    out('  1. GitHub > Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token')
    out(f'  2. Repository access: Only select repositories -> {repo}')
    out('  3. Repository permissions: Contents (Read), Administration (Read and write, for Amplify), '
        'Variables (Read and write, for Actions)')
    return ask(f'GitHub token for {repo} (hidden, Enter to skip GitHub link and use ZIP): ', secret=True).strip()


def deploy(aws, names, args, ask, out, tools):
    existing_backend = None
    existing_frontend = None
    existing = []
    for name in names.stacks:
        found = stack(aws, names, name)
        if found:
            existing.append(name)
            if name == names.backend:
                existing_backend = found
            if name == names.frontend:
                existing_frontend = found
    if args.waf and stack(aws, names, names.waf, region=WAF_REGION):
        existing.append(f'{names.waf} ({WAF_REGION})')
    if existing and args.yes:
        raise Stop(f'{", ".join(existing)} already exist in this account, so --yes is refused. '
                   'Run without --yes to review each change.')
    check_ready(aws, names, existing)
    repo = tools.repo()
    has_existing_email = any(p.get('ParameterKey') == 'AlertEmail' and p.get('ParameterValue')
                             for p in (existing_backend or {}).get('Parameters', []))
    existing_github_repo = next(
        (p.get('ParameterValue', '') for p in (existing_frontend or {}).get('Parameters', [])
         if p.get('ParameterKey') == 'GitHubRepo' and p.get('ParameterValue')),
        '',
    )
    password = ask_password(ask)
    alert_email = ask_alert_email(ask, has_existing_email)
    github_token = ask_github_token(ask, repo, out, has_existing=bool(existing_github_repo))
    tu_key = ask('TU API key (hidden, Enter to keep the current one or skip): ', secret=True).strip()
    existing_auth = check_password(aws, names, password)
    if github_token and repo:
        frontend_gh = dict(GitHubRepo=repo, GitHubToken=github_token)
        github_connected = True
    elif existing_github_repo:
        frontend_gh = dict(GitHubRepo=None, GitHubToken=None)
        github_connected = True
    else:
        frontend_gh = dict(GitHubRepo='', GitHubToken='')
        github_connected = False
    show_plan(plan(names, waf=args.waf, repo=repo, has_github_token=github_connected), names, out)
    if existing:
        out('This account already has this deployment: each stack change will be shown and confirmed.')
    elif not args.yes and ask('Create everything above? [y/N] ').strip().lower() != 'y':
        raise Stop('Stopped. Nothing was changed.')
    confirm_each = bool(existing)
    run = lambda name, template, parameters, region=None: apply_stack(
        aws, names, name, template, parameters, confirm_each, ask, out, region=region)

    commit = tools.commit()
    deploy_role_name = names.deploy_role
    if repo:
        oidc_exists = has_github_oidc_provider(aws, names)
        bootstrap = run(names.bootstrap, 'infra/account/bootstrap.yaml', dict(
            Prefix=names.prefix, GitHubRepo=repo, CreateOidcProvider='false' if oidc_exists else 'true'))
        deploy_role_name = bootstrap.get('DeployRoleName', names.deploy_role)
    frontend = run(names.frontend, 'infra/account/frontend.yaml',
                   dict(Prefix=names.prefix, ConnectBackend='false', **frontend_gh))
    run(names.data, 'infra/account/data.yaml', dict(Prefix=names.prefix, DocumentOrigin=frontend['Origin']))
    auth_version = auth_secret(aws, names, password, existing_auth)
    if tu_key:
        tu_version = write_secret(aws, names, names.tu_secret, json.dumps({'appKey': tu_key}))
    else:  # keep a key set earlier (e.g. with --set-tu-key) instead of switching TU off
        tu_version = (read_secret(aws, names, names.tu_secret) or {}).get('VersionId', '')
    seed_accounts(aws, names, out)
    versions = {}
    with tempfile.TemporaryDirectory(prefix='cstuhub-lambda-') as directory:
        for function in FUNCTIONS:
            path = Path(directory) / f'{function}.zip'
            tools.package(function, path)
            versions[function] = upload_artifact(aws, names, f'releases/{commit}/{function}.zip', path)
    out(f'  Lambda packages: uploaded from {commit[:7]}')
    backend = run(names.backend, 'infra/account/backend.yaml', dict(
        Prefix=names.prefix, SessionOrigin=frontend['Origin'], ArtifactPrefix=f'releases/{commit}',
        AuthZipVersion=versions['CSTUHubAuth'], TuZipVersion=versions['tuAuthLogin'],
        FetchZipVersion=versions['fetchPartnersData'], PublicZipVersion=versions['getPublicPartners'],
        AuthSecretVersion=auth_version, TuSecretVersion=tu_version, CourseTestEnabled='true',
        StudentScopeId=STUDENT_SCOPE, AlertEmail=alert_email))
    frontend = run(names.frontend, 'infra/account/frontend.yaml',
                   dict(Prefix=names.prefix, ConnectBackend='true', **frontend_gh))
    if args.waf:
        waf = run(names.waf, 'infra/account/waf.yaml', dict(Prefix=names.prefix), region=WAF_REGION)
        associate_waf(aws, waf['WebAclArn'], frontend['AppArn'], out)
    publish_site(aws, names, tools, frontend['AppId'], out, github_connected=github_connected)
    tools.smoke(frontend['Origin'], password, out, bool(tu_version))
    switched = switch_github_variables(tools, repo, github_token, names, deploy_role_name, ask, out)
    out('')
    out('Done.')
    out(f'  Website: {frontend["Origin"]}')
    out(f'  API:     {backend["ApiEndpoint"]}')
    if args.waf:
        out(f'  WAF:     {names.web_acl} ({WAF_REGION}) attached to Amplify app')
    out('  Sign in with studenta, studentb, coordinatora, coordinatorb, staff, executive or employee '
        'and the password you entered.')
    manual = ['confirm the SNS subscription email sent to your alert address so alarm notifications arrive']
    if not tu_version:
        manual.append('add the TU key later with --set-tu-key')
    if repo and not switched:
        manual.append(f'switch GitHub Actions variables on {repo} when ready to cut over auto-deploy')
    manual.append('update the Live Demo link in README.md')
    out('  Still manual: ' + '; '.join(manual) + '.')
    return 0


def set_tu_key(aws, names, args, ask, out):
    if not stack(aws, names, names.backend):
        raise Stop(f'{names.backend} does not exist yet. Run the deploy first.')
    key = ask('TU API key (hidden): ', secret=True).strip()
    if not key:
        raise Stop('No key entered. Nothing was changed.')
    version = write_secret(aws, names, names.tu_secret, json.dumps({'appKey': key}))
    parameters = {row['ParameterKey']: None for row in stack(aws, names, names.backend).get('Parameters', [])}
    parameters['TuSecretVersion'] = version
    apply_stack(aws, names, names.backend, 'infra/account/backend.yaml', parameters, False, ask, out,
                previous_template=True)
    out('TU sign-in is now configured.')
    return 0


def empty_bucket(aws, names, bucket):
    while True:
        try:
            listing = aws('s3api', 'list-object-versions', '--bucket', bucket, '--max-items', '1000',
                          region=names.region)
        except AwsError as error:
            if error.code == 'NoSuchBucket':
                return False
            raise
        objects = [dict(Key=o['Key'], VersionId=o['VersionId'])
                   for o in listing.get('Versions', []) + listing.get('DeleteMarkers', [])]
        if not objects:
            return True
        aws('s3api', 'delete-objects', '--bucket', bucket, '--delete', json.dumps(dict(Objects=objects, Quiet=True)),
            region=names.region)


def disable_deletion_protection(aws, names):
    """Turn off DynamoDB deletion protection on all 6 tables of a test prefix before deleting them."""
    if names.production:
        raise Stop('Refusing to disable deletion protection on the production prefix.')
    for table in TABLES:
        try:
            aws('dynamodb', 'update-table', '--table-name', names.table(table),
                '--no-deletion-protection-enabled', region=names.region)
        except AwsError as error:
            if error.code != 'ResourceNotFoundException':
                raise


def cleanup_test(aws, names, args, ask, out):
    """Delete a test deployment, including what its stacks retain. Refuses the production names."""
    if names.production:
        raise Stop('--cleanup-test never deletes the default (production) prefix.')
    out(f'This permanently deletes the "{names.prefix}" test deployment in account {names.account}: stacks '
        f'{", ".join(names.stacks)} and {names.waf} ({WAF_REGION}), tables '
        f'{", ".join(names.table(t) for t in TABLES)}, buckets {names.documents}, {names.documents_backup} and '
        f'{names.artifacts}, secrets {names.auth_secret} and {names.tu_secret}.')
    if ask(f'Type the prefix "{names.prefix}" to confirm: ').strip() != names.prefix:
        raise Stop('Prefix did not match. Nothing was deleted.')
    # Delete frontend first (releases Amplify WAF association), then WAF (us-east-1), backend, unlock + data, bootstrap.
    targets = [
        (names.frontend, names.region),
        (names.waf, WAF_REGION),
        (names.backend, names.region),
        (names.data, names.region),
        (names.bootstrap, names.region),
    ]
    for name, target_region in targets:
        if name == names.data:
            disable_deletion_protection(aws, names)
        if stack(aws, names, name, region=target_region):
            aws('cloudformation', 'delete-stack', '--stack-name', name, region=target_region)
            while True:
                found = stack(aws, names, name, region=target_region)
                if not found:
                    break
                if found['StackStatus'] == 'DELETE_FAILED':
                    raise Stop(f'Deleting {name} ({target_region}) failed (DELETE_FAILED). '
                               f'See CloudFormation > {name} > Events, fix the cause, then run --cleanup-test again.')
                sleep(10)
            out(f'  deleted stack {name}')
    for table in RETAINED_TABLES:
        try:
            aws('dynamodb', 'delete-table', '--table-name', names.table(table), region=names.region)
            out(f'  deleted table {names.table(table)}')
        except AwsError as error:
            if error.code != 'ResourceNotFoundException':
                raise
    for bucket in (names.documents, names.documents_backup, names.artifacts):
        if empty_bucket(aws, names, bucket):
            aws('s3api', 'delete-bucket', '--bucket', bucket, region=names.region)
            out(f'  deleted bucket {bucket}')
    for secret_id in (names.auth_secret, names.tu_secret):
        try:
            aws('secretsmanager', 'delete-secret', '--secret-id', secret_id, '--force-delete-without-recovery',
                region=names.region)
            out(f'  deleted secret {secret_id}')
        except AwsError as error:
            if error.code != 'ResourceNotFoundException':
                raise
    out('Test deployment deleted.')
    return 0


def parser():
    result = argparse.ArgumentParser(prog='scripts/aws/deploy', description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    result.add_argument('--region', default=DEFAULT_REGION)
    result.add_argument('--prefix', default=DEFAULT_PREFIX,
                        help='Lowercase name prefix. The default gives the production resource names.')
    result.add_argument('--account', help='Expected 12-digit account; stop if signed in elsewhere.')
    result.add_argument('--waf', action='store_true',
                        help='Also deploy CloudFront WAF in us-east-1 and attach it to Amplify (outside Free tier).')
    result.add_argument('--yes', action='store_true',
                        help='Skip the one confirmation. Refused if this deployment already exists.')
    action = result.add_mutually_exclusive_group()
    action.add_argument('--dry-run', action='store_true', help='Print the plan; make no AWS calls.')
    action.add_argument('--set-tu-key', action='store_true', help='Add or replace the TU API key.')
    action.add_argument('--cleanup-test', action='store_true', help='Delete a test deployment (not production).')
    return result


def terminal_ask(question, secret=False):
    return getpass.getpass(question) if secret else input(question)


def main(argv=None, aws=None, ask=None, out=print, tools=None):
    args = parser().parse_args(argv)
    if not re.fullmatch(PREFIX_PATTERN, args.prefix):
        out('Prefix: 3-17 lowercase letters, digits or hyphens, starting with a letter.')
        return 2
    if args.cleanup_test and args.prefix == DEFAULT_PREFIX:
        out('--cleanup-test needs --prefix of a test deployment; it never deletes the production names.')
        return 2
    tools = tools or Tools()
    if args.dry_run:
        names = Names(args.prefix, args.account or '<account>', args.region)
        show_plan(plan(names, waf=args.waf, repo=tools.repo()), names, out)
        out('Dry run: no AWS calls were made.')
        return 0
    aws, ask = aws or cli, ask or terminal_ask
    try:
        account = preflight(aws, Names(args.prefix, region=args.region), args.account)
        names = Names(args.prefix, account, args.region)
        command = cleanup_test if args.cleanup_test else set_tu_key if args.set_tu_key else deploy
        return command(aws, names, args, ask, out, *([tools] if command is deploy else []))
    except Stop as stop:
        out(str(stop))
        return 1
    except AwsError as error:
        out(f'{error}. Fix the cause and run the same command again; finished steps are skipped.')
        return 1
    except (KeyboardInterrupt, EOFError):
        out('\nStopped. Run the same command again to continue.')
        return 130


if __name__ == '__main__':
    os.chdir(ROOT)
    raise SystemExit(main())
