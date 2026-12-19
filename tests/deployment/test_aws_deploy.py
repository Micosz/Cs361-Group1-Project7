"""New-account deploy command (#339, #340): plan, confirmation, safety rules and production parity, without AWS."""
import importlib.util
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('cstuhub_deploy', ROOT / 'scripts/aws/cstuhub_deploy.py')
deploy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)


class FakeAws:
    """Records every AWS CLI call; answers from a table keyed by (service, operation)."""

    def __init__(self, answers=None):
        self.calls, self.answers = [], dict(answers or {})

    def __call__(self, service, operation, *args, region):
        self.calls.append((service, operation, args, region))
        answer = self.answers.get((service, operation), {})
        if isinstance(answer, Exception):
            raise answer
        return answer(args, region) if callable(answer) and answer.__code__.co_argcount >= 2 else (
            answer(args) if callable(answer) else answer)


def run(argv, aws=None, answers=(), tools=None):
    output, replies = [], list(answers)
    code = deploy.main(argv, aws=aws or FakeAws(), ask=lambda question, secret=False: replies.pop(0),
                       out=output.append, tools=tools)
    return code, '\n'.join(output)


class DryRunTests(unittest.TestCase):
    def test_default_dry_run_plans_production_parity_without_waf_and_without_calling_aws(self):
        aws = FakeAws()
        code, text = run(['--dry-run'], aws)
        self.assertEqual(code, 0)
        self.assertEqual(aws.calls, [])
        # Stacks in dependency order: bootstrap, hosting/artifacts, data, backend, then rewrites.
        self.assertIn('cstuhub-bootstrap', text)
        self.assertLess(text.index('cstuhub-frontend'), text.index('cstuhub-data'))
        self.assertLess(text.index('cstuhub-data'), text.index('cstuhub-backend'))
        self.assertIn('CSTUHub-Users', text)
        self.assertIn('cstuhub-documents-backup-<account>-ap-southeast-1', text)
        self.assertIn('CSTUHubAuth', text)
        self.assertIn('10 alarms', text)
        self.assertIn('Budget', text)
        self.assertIn('ap-southeast-1', text)
        self.assertNotIn('cstuhub-waf', text)
        self.assertNotIn('us-east-1', text)

    def test_dry_run_with_waf_includes_us_east_1_waf_stack_and_association(self):
        aws = FakeAws()
        code, text = run(['--dry-run', '--waf'], aws)
        self.assertEqual(code, 0)
        self.assertEqual(aws.calls, [])
        self.assertIn('cstuhub-waf', text)
        self.assertIn('us-east-1', text)
        self.assertIn('CSTUHub-Singapore-Firewall', text)
        self.assertIn('associate', text.lower())

    def test_dry_run_with_custom_prefix_and_waf_uses_prefixed_firewall_name(self):
        aws = FakeAws()
        code, text = run(['--prefix', 'trial1', '--region', 'ap-northeast-1', '--dry-run', '--waf'], aws)
        self.assertEqual(code, 0)
        self.assertEqual(aws.calls, [])
        self.assertIn('trial1-waf', text)
        self.assertIn('us-east-1', text)
        self.assertIn('trial1-Firewall', text)
        self.assertIn('ap-northeast-1', text)

    def test_parse_github_repo_supports_https_and_ssh_remotes_for_forks(self):
        self.assertEqual(deploy.parse_github_repo('https://github.com/Micosz/Cs361-Group1-Project7.git'),
                         'Micosz/Cs361-Group1-Project7')
        self.assertEqual(deploy.parse_github_repo('https://github.com/friend-user/my-fork'),
                         'friend-user/my-fork')
        self.assertEqual(deploy.parse_github_repo('git@github.com:friend-user/my-fork.git'),
                         'friend-user/my-fork')
        self.assertIsNone(deploy.parse_github_repo('https://example.com/not-github/repo.git'))


ACCOUNT = '123456789012'
PASSWORD = 'synthetic-only-password'
EMAIL = 'alerts@example.test'
IDENTITY = {('sts', 'get-caller-identity'): {'Account': ACCOUNT}}


class PreflightTests(unittest.TestCase):
    def test_wrong_account_stops_before_any_write(self):
        aws = FakeAws(IDENTITY)
        code, text = run(['--account', '999999999999'], aws)
        self.assertNotEqual(code, 0)
        self.assertIn('999999999999', text)
        self.assertEqual([c[:2] for c in aws.calls], [('sts', 'get-caller-identity')])

    def test_expired_credentials_explain_how_to_sign_in(self):
        aws = FakeAws({('sts', 'get-caller-identity'): deploy.AwsError('sts', 'get-caller-identity', 'ExpiredToken')})
        code, text = run([], aws)
        self.assertNotEqual(code, 0)
        self.assertIn('aws login', text)
        self.assertEqual(len(aws.calls), 1)


READS = ('get-caller-identity', 'describe-stacks', 'list-apps', 'list-service-quotas', 'get-secret-value',
         'describe-secret', 'head-object', 'get-item', 'get-app', 'get-job', 'describe-change-set',
         'list-open-id-connect-providers')


def writes(aws):
    return [c for c in aws.calls if c[1] not in READS]


def no_stack(args):
    raise deploy.AwsError('cloudformation', 'describe-stacks', 'ValidationError')


EMPTY = {**IDENTITY, ('cloudformation', 'describe-stacks'): no_stack}
EXISTING = {**IDENTITY, ('cloudformation', 'describe-stacks'):
            {'Stacks': [{'StackStatus': 'CREATE_COMPLETE', 'Outputs': []}]}}


class ConfirmationTests(unittest.TestCase):
    def test_empty_account_asks_once_and_declining_changes_nothing(self):
        aws = FakeAws(EMPTY)
        code, text = run([], aws, answers=[PASSWORD, EMAIL, '', '', 'n'])
        self.assertNotEqual(code, 0)
        self.assertIn('CSTUHub-Users', text)  # the plan is shown before the question
        self.assertEqual(writes(aws), [])

    def test_invalid_alert_email_stops_before_any_write(self):
        aws = FakeAws(EMPTY)
        code, text = run([], aws, answers=[PASSWORD, 'not-an-email', '', '', 'y'])
        self.assertNotEqual(code, 0)
        self.assertIn('email', text.lower())
        self.assertEqual(writes(aws), [])

    def test_skip_confirmation_is_refused_when_the_account_already_has_this_deployment(self):
        aws = FakeAws(EXISTING)
        code, text = run(['--yes'], aws)
        self.assertNotEqual(code, 0)
        self.assertIn('--yes', text)
        self.assertEqual(writes(aws), [])


class Account(FakeAws):
    """A small in-memory AWS account: stacks (by region), change sets, secrets, Users rows and artifacts."""

    def __init__(self, stacks=(), waf_stacks=(), no_changes=False, oidc_exists=False):
        super().__init__(IDENTITY)
        self.stacks = {}
        for name in stacks:
            self.stacks[('ap-southeast-1', name)] = {
                'StackStatus': 'CREATE_COMPLETE',
                'Outputs': self.outputs_for(name),
                'Parameters': [{'ParameterKey': 'Prefix'}, {'ParameterKey': 'TuSecretVersion'},
                               {'ParameterKey': 'AlertEmail', 'ParameterValue': '****'}],
            }
        for name in waf_stacks:
            self.stacks[('us-east-1', name)] = {
                'StackStatus': 'CREATE_COMPLETE',
                'Outputs': self.outputs_for(name),
                'Parameters': [{'ParameterKey': 'Prefix'}],
            }
        self.secrets, self.users, self.no_changes, self.pending = {}, {}, no_changes, {}
        self.waf_associations = []
        self.oidc_exists = oidc_exists

    @staticmethod
    def outputs_for(name):
        kind = name.rsplit('-', 1)[1]
        prefix = name.rsplit('-', 1)[0]
        values = {
            'bootstrap': {
                'DeployRoleName': 'CSTUHubGitHubAuthDeployRole' if prefix == 'cstuhub' else f'{prefix}-GitHubAuthDeployRole',
                'DeployRoleArn': f'arn:aws:iam::{ACCOUNT}:role/CSTUHubGitHubAuthDeployRole',
            },
            'frontend': {
                'AppId': 'dabc123',
                'AppArn': f'arn:aws:amplify:ap-southeast-1:{ACCOUNT}:apps/dabc123',
                'Origin': 'https://main.dabc123.amplifyapp.com',
                'ArtifactBucket': 'artifacts',
            },
            'backend': {'ApiEndpoint': 'https://api.example.test/default'},
            'waf': {'WebAclArn': f'arn:aws:wafv2:us-east-1:{ACCOUNT}:global/webacl/CSTUHub-Singapore-Firewall/id1'},
        }.get(kind, {})
        return [{'OutputKey': k, 'OutputValue': v} for k, v in values.items()]

    def __call__(self, service, operation, *args, region):
        self.calls.append((service, operation, args, region))
        option = lambda flag: args[args.index(flag) + 1]
        if (service, operation) == ('sts', 'get-caller-identity'):
            return {'Account': ACCOUNT}
        if (service, operation) == ('iam', 'list-open-id-connect-providers'):
            providers = ([{'Arn': f'arn:aws:iam::{ACCOUNT}:oidc-provider/token.actions.githubusercontent.com'}]
                         if self.oidc_exists else [])
            return {'OpenIDConnectProviderList': providers}
        if operation == 'describe-stacks':
            key = (region, option('--stack-name'))
            if key not in self.stacks:
                raise deploy.AwsError(service, operation, 'ValidationError')
            return {'Stacks': [self.stacks[key]]}
        if operation == 'create-change-set':
            raw = option('--parameters')
            params = json.loads(Path(raw.removeprefix('file://')).read_text() if raw.startswith('file://') else raw)
            self.pending[(region, option('--stack-name'))] = params
            return {}
        if operation == 'describe-change-set':
            if self.no_changes:
                return {'Status': 'FAILED', 'StatusReason': "The submitted information didn't contain changes."}
            return {'Status': 'CREATE_COMPLETE', 'Changes': [{'ResourceChange': {
                'Action': 'Modify', 'LogicalResourceId': 'X', 'ResourceType': 'AWS::S3::Bucket'}}]}
        if operation == 'execute-change-set':
            name = option('--stack-name')
            prev_params = {p['ParameterKey']: p for p in self.stacks.get((region, name), {}).get('Parameters', [
                {'ParameterKey': 'Prefix'}, {'ParameterKey': 'TuSecretVersion'},
                {'ParameterKey': 'AlertEmail', 'ParameterValue': '****'}])}
            for p in self.pending.get((region, name), []):
                if p.get('UsePreviousValue'):
                    continue
                prev_params[p['ParameterKey']] = {'ParameterKey': p['ParameterKey'],
                                                  'ParameterValue': p.get('ParameterValue', '')}
            self.stacks[(region, name)] = {
                'StackStatus': 'CREATE_COMPLETE',
                'Outputs': self.outputs_for(name),
                'Parameters': list(prev_params.values()),
            }
            return {}
        if operation == 'associate-web-acl':
            self.waf_associations.append((region, option('--web-acl-arn'), option('--resource-arn')))
            return {}
        if operation == 'get-secret-value':
            if option('--secret-id') not in self.secrets:
                raise deploy.AwsError(service, operation, 'ResourceNotFoundException')
            return self.secrets[option('--secret-id')]
        if operation in ('create-secret', 'put-secret-value'):
            name = option('--name' if operation == 'create-secret' else '--secret-id')
            path = option('--secret-string').removeprefix('file://')
            version = f'v{len(self.secrets) + 1}' + 'a' * 31
            self.secrets[name] = {'SecretString': Path(path).read_text(), 'VersionId': version}
            return {'VersionId': version}
        if operation == 'put-item':
            item = json.loads(option('--item'))
            if item['id']['S'] in self.users:
                raise deploy.AwsError(service, operation, 'ConditionalCheckFailedException')
            self.users[item['id']['S']] = item
            return {}
        if operation == 'head-object':
            raise deploy.AwsError(service, operation, '404')
        if operation == 'put-object':
            return {'VersionId': 'zip-' + option('--key').rsplit('/', 1)[1]}
        if operation == 'create-deployment':
            return {'jobId': '1', 'zipUploadUrl': 'https://upload.example.test'}
        if operation == 'start-job':
            return {'jobSummary': {'jobId': 'gh-1'}}
        if operation == 'get-job':
            return {'job': {'summary': {'status': 'SUCCEED'}}}
        return {}


class FakeTools:
    def __init__(self, repo='Micosz/Cs361-Group1-Project7', fail_github_vars=False):
        self.done = []
        self._repo = repo
        self.fail_github_vars = fail_github_vars
        self.github_vars = {}

    def commit(self):
        return 'c' * 40

    def repo(self):
        return self._repo

    def package(self, function, output):
        self.done.append(('package', function))

    def build_site(self, output):
        self.done.append(('build',))

    def upload(self, url, path):
        self.done.append(('upload', url))

    def set_github_variable(self, repo, token, name, value):
        if self.fail_github_vars:
            raise RuntimeError('GitHub API HTTP 403')
        self.github_vars[name] = (repo, value)

    def smoke(self, origin, password, out, tu_configured=False):
        self.done.append(('smoke', origin))


def run_deploy(argv, account, answers, tools=None):
    output, replies, tools = [], list(answers), tools or FakeTools()
    deploy.sleep = lambda seconds: None
    code = deploy.main(argv, aws=account, ask=lambda question, secret=False: replies.pop(0),
                       out=output.append, tools=tools)
    return code, '\n'.join(output), tools


class DeployTests(unittest.TestCase):
    def test_empty_account_runs_end_to_end_without_waf_and_reminds_to_confirm_sns_email(self):
        account = Account()
        # Answers: password, alert email, github token (skip -> ZIP), tu key (skip), confirm create, switch GH vars (no)
        code, text, tools = run_deploy([], account, [PASSWORD, EMAIL, '', '', 'y', 'n'])
        self.assertEqual(code, 0, text)
        changed = [(c[3], c[2][1]) for c in account.calls if c[1] == 'execute-change-set']
        self.assertEqual(changed, [
            ('ap-southeast-1', 'cstuhub-bootstrap'),
            ('ap-southeast-1', 'cstuhub-frontend'),
            ('ap-southeast-1', 'cstuhub-data'),
            ('ap-southeast-1', 'cstuhub-backend'),
            ('ap-southeast-1', 'cstuhub-frontend'),
        ])
        self.assertEqual(account.waf_associations, [])
        self.assertEqual(len(account.users), 7)
        self.assertIn(('build',), tools.done)  # ZIP fallback when no GitHub token
        self.assertEqual(tools.github_vars, {})  # declined switching auto-deploy
        self.assertIn(('smoke', 'https://main.dabc123.amplifyapp.com'), tools.done)
        self.assertIn('https://main.dabc123.amplifyapp.com', text)
        self.assertIn('confirm', text.lower())
        self.assertIn('subscription', text.lower())
        # Secrets travel in a private file, never as a command-line argument.
        self.assertFalse(any(PASSWORD in json.dumps(c) for c in account.calls))
        backend = {p['ParameterKey']: p.get('ParameterValue')
                   for p in account.pending[('ap-southeast-1', 'cstuhub-backend')]}
        self.assertEqual(backend['AlertEmail'], EMAIL)
        self.assertEqual(backend['TuSecretVersion'], '')
        self.assertEqual(backend['AuthZipVersion'], 'zip-CSTUHubAuth.zip')
        self.assertEqual(backend['ArtifactPrefix'], 'releases/' + 'c' * 40)

    def test_github_token_connects_amplify_sets_oidc_and_switches_repo_variables_when_confirmed(self):
        account = Account(oidc_exists=True)
        tools = FakeTools(repo='friend-user/cstu-fork')
        code, text, tools = run_deploy([], account, [PASSWORD, EMAIL, 'ghp_synthetic_token', '', 'y', 'y'], tools=tools)
        self.assertEqual(code, 0, text)
        # Fine-grained token instructions printed and token never stored in AWS Secrets Manager or passed in argv.
        self.assertIn('Fine-grained', text)
        self.assertNotIn('ghp_synthetic_token', json.dumps(account.secrets))
        self.assertFalse(any('ghp_synthetic_token' in json.dumps(c) for c in account.calls))
        # Bootstrap reuses existing OIDC provider and scopes role to the fork repo.
        bootstrap = {p['ParameterKey']: p.get('ParameterValue')
                     for p in account.pending[('ap-southeast-1', 'cstuhub-bootstrap')]}
        self.assertEqual(bootstrap['GitHubRepo'], 'friend-user/cstu-fork')
        self.assertEqual(bootstrap['CreateOidcProvider'], 'false')
        # Amplify connects directly to GitHub main branch (start-job RELEASE, no local ZIP build).
        frontend = {p['ParameterKey']: p.get('ParameterValue')
                    for p in account.pending[('ap-southeast-1', 'cstuhub-frontend')]}
        self.assertEqual(frontend['GitHubRepo'], 'friend-user/cstu-fork')
        self.assertNotIn(('build',), tools.done)
        self.assertTrue(any(c[1] == 'start-job' for c in account.calls))
        # Repository variables updated via GitHub API when user confirmed 'y'.
        self.assertEqual(tools.github_vars, {
            'AWS_DEPLOY_ACCOUNT_ID': ('friend-user/cstu-fork', ACCOUNT),
            'AWS_DEPLOY_ROLE_NAME': ('friend-user/cstu-fork', 'CSTUHubGitHubAuthDeployRole'),
            'AWS_REGION': ('friend-user/cstu-fork', 'ap-southeast-1'),
        })

    def test_rerun_without_typing_a_github_token_keeps_existing_github_connection(self):
        account = Account()
        first_tools = FakeTools(repo='friend-user/cstu-fork')
        code, text, _ = run_deploy([], account, [PASSWORD, EMAIL, 'ghp_synthetic_token', '', 'y', 'n'],
                                   tools=first_tools)
        self.assertEqual(code, 0, text)
        second_tools = FakeTools(repo='friend-user/cstu-fork')
        before = len(account.calls)
        code, text, second_tools = run_deploy([], account, [PASSWORD, '', '', ''] + ['y'] * 5 + ['n'],
                                              tools=second_tools)
        self.assertEqual(code, 0, text)
        frontend = {p['ParameterKey']: p for p in account.pending[('ap-southeast-1', 'cstuhub-frontend')]}
        self.assertTrue(frontend['GitHubRepo'].get('UsePreviousValue'))
        self.assertTrue(frontend['GitHubToken'].get('UsePreviousValue'))
        self.assertNotIn(('build',), second_tools.done)
        self.assertTrue(any(c[1] == 'start-job' for c in account.calls[before:]))

    def test_github_variable_api_failure_prints_manual_values_without_failing_deploy(self):
        account = Account()
        tools = FakeTools(fail_github_vars=True)
        code, text, _ = run_deploy([], account, [PASSWORD, EMAIL, 'ghp_synthetic_token', '', 'y', 'y'], tools=tools)
        self.assertEqual(code, 0, text)
        self.assertIn('AWS_DEPLOY_ACCOUNT_ID', text)
        self.assertIn('AWS_DEPLOY_ROLE_NAME', text)
        self.assertIn('AWS_REGION', text)
        self.assertIn(ACCOUNT, text)
        self.assertIn('CSTUHubGitHubAuthDeployRole', text)

    def test_waf_option_creates_us_east_1_stack_and_associates_with_amplify_app(self):
        account = Account()
        attempts = {'count': 0}
        base = account.__class__.__call__

        def flaky_waf(service, operation, *args, region):
            if operation == 'associate-web-acl' and attempts['count'] == 0:
                attempts['count'] += 1
                account.calls.append((service, operation, args, region))
                raise deploy.AwsError('wafv2', 'associate-web-acl', 'WAFUnavailableEntityException')
            return base(account, service, operation, *args, region=region)

        code, text, _ = run_deploy(['--waf'], flaky_waf, [PASSWORD, EMAIL, '', '', 'y', 'n'])
        self.assertEqual(code, 0, text)
        changed = [(c[3], c[2][1]) for c in account.calls if c[1] == 'execute-change-set']
        self.assertIn(('us-east-1', 'cstuhub-waf'), changed)
        self.assertEqual(account.waf_associations, [(
            'us-east-1',
            f'arn:aws:wafv2:us-east-1:{ACCOUNT}:global/webacl/CSTUHub-Singapore-Firewall/id1',
            f'arn:aws:amplify:ap-southeast-1:{ACCOUNT}:apps/dabc123',
        )])

    def test_existing_waf_stack_refuses_skip_confirmation(self):
        account = Account(waf_stacks=['cstuhub-waf'])
        code, text, _ = run_deploy(['--waf', '--yes'], account, [])
        self.assertNotEqual(code, 0)
        self.assertIn('--yes', text)
        self.assertEqual(writes(account), [])

    def test_course_accounts_get_their_role_and_only_executive_manages_roles(self):
        account = Account()
        run_deploy([], account, [PASSWORD, EMAIL, '', '', 'y', 'n'])
        roles = {u['displayName']['S']: ([g['M']['role']['S'] for g in u['grants']['L']],
                                         len(u['capabilities']['L'])) for u in account.users.values()}
        self.assertEqual(roles['studenta'], (['student'], 0))
        self.assertEqual(roles['coordinatora'], (['coordinator'], 0))
        self.assertEqual(roles['executive'], (['executive'], 1))
        self.assertEqual(roles['employee'], ([], 0))

    def test_tu_key_entered_at_start_is_stored_and_passed_to_the_backend(self):
        account = Account()
        code, text, _ = run_deploy([], account, [PASSWORD, EMAIL, '', 'tu-key-value', 'y', 'n'])
        self.assertEqual(code, 0, text)
        self.assertIn('cstuhub/tu', account.secrets)
        backend = {p['ParameterKey']: p.get('ParameterValue')
                   for p in account.pending[('ap-southeast-1', 'cstuhub-backend')]}
        self.assertEqual(backend['TuSecretVersion'], account.secrets['cstuhub/tu']['VersionId'])

    def test_existing_deployment_confirms_each_stack_and_declining_stops_there(self):
        account = Account(stacks=['cstuhub-bootstrap', 'cstuhub-frontend', 'cstuhub-data', 'cstuhub-backend'])
        code, text, _ = run_deploy([], account, [PASSWORD, '', '', '', 'n'])
        self.assertNotEqual(code, 0)
        self.assertIn('Changes to cstuhub-bootstrap', text)
        self.assertFalse(any(c[1] == 'execute-change-set' for c in account.calls))

    def test_rerun_with_nothing_to_change_skips_stacks_without_asking_and_keeps_existing_email(self):
        account = Account(stacks=['cstuhub-bootstrap', 'cstuhub-frontend', 'cstuhub-data', 'cstuhub-backend'],
                          no_changes=True)
        code, text, _ = run_deploy([], account, [PASSWORD, '', '', '', 'n'])
        self.assertEqual(code, 0, text)
        self.assertIn('cstuhub-data: no changes', text)
        backend_params = {p['ParameterKey']: p for p in account.pending[('ap-southeast-1', 'cstuhub-backend')]}
        self.assertTrue(backend_params['AlertEmail'].get('UsePreviousValue'))

    def test_rerun_with_a_different_password_stops_before_any_stack_change(self):
        account = Account()
        run_deploy([], account, [PASSWORD, EMAIL, '', '', 'y', 'n'])
        before = len(account.calls)
        code, text, _ = run_deploy([], account, ['another-password-123', '', '', ''])
        self.assertNotEqual(code, 0)
        self.assertIn('same password', text)
        self.assertFalse(any(c[1] == 'create-change-set' for c in account.calls[before:]))

    def test_rerun_without_typing_a_tu_key_keeps_the_existing_one(self):
        account = Account()
        run_deploy([], account, [PASSWORD, EMAIL, '', 'tu-key-value', 'y', 'n'])
        kept = account.secrets['cstuhub/tu']['VersionId']
        code, text, _ = run_deploy([], account, [PASSWORD, '', '', ''] + ['y'] * 5 + ['n'])
        self.assertEqual(code, 0, text)
        backend = {p['ParameterKey']: p.get('ParameterValue')
                   for p in account.pending[('ap-southeast-1', 'cstuhub-backend')]}
        self.assertEqual(backend['TuSecretVersion'], kept)

    def test_full_amplify_quota_stops_before_any_write_and_says_where_to_ask(self):
        account = Account()
        base = account.__class__.__call__

        def answer(service, operation, *args, region):
            if operation == 'list-apps':
                account.calls.append((service, operation, args, region))
                return {'apps': [{}] * 25}
            if operation == 'list-service-quotas':
                account.calls.append((service, operation, args, region))
                return {'Quotas': [{'QuotaName': 'Maximum number of apps', 'Value': 25.0}]}
            return base(account, service, operation, *args, region=region)

        code, text, _ = run_deploy([], answer, [PASSWORD, EMAIL, '', '', 'y', 'n'])
        self.assertNotEqual(code, 0)
        self.assertIn('Service Quotas', text)
        self.assertEqual(writes(account), [])


class SetTuKeyTests(unittest.TestCase):
    def test_new_key_updates_only_the_tu_secret_version(self):
        account = Account(stacks=['cstuhub-backend'])
        code, text, _ = run_deploy(['--set-tu-key'], account, ['tu-key-value'])
        self.assertEqual(code, 0, text)
        parameters = {p['ParameterKey']: p for p in account.pending[('ap-southeast-1', 'cstuhub-backend')]}
        self.assertTrue(parameters['Prefix']['UsePreviousValue'])
        self.assertEqual(parameters['TuSecretVersion']['ParameterValue'], account.secrets['cstuhub/tu']['VersionId'])
        self.assertNotIn('tu-key-value', json.dumps(account.calls))


class CleanupTests(unittest.TestCase):
    def test_failed_stack_deletion_stops_instead_of_waiting_forever(self):
        account = Account(stacks=['test1-frontend'])

        def delete(service, operation, *args, region):
            if operation == 'delete-stack':
                account.stacks[(region, args[1])]['StackStatus'] = 'DELETE_FAILED'
            return Account.__call__(account, service, operation, *args, region=region)

        code, text, _ = run_deploy(['--prefix', 'test1', '--cleanup-test'], delete, ['test1'])
        self.assertNotEqual(code, 0)
        self.assertIn('DELETE_FAILED', text)

    def test_production_prefix_is_never_cleaned_up(self):
        account = Account()
        code, text, _ = run_deploy(['--cleanup-test'], account, [])
        self.assertNotEqual(code, 0)
        self.assertEqual(account.calls, [])

    def test_wrong_confirmation_deletes_nothing(self):
        account = Account(stacks=['test1-frontend'])
        code, text, _ = run_deploy(['--prefix', 'test1', '--cleanup-test'], account, ['test2'])
        self.assertNotEqual(code, 0)
        self.assertEqual(writes(account), [])

    def test_cleanup_deletes_waf_disables_deletion_protection_and_removes_backup_bucket(self):
        account = Account(stacks=['test1-frontend', 'test1-data', 'test1-backend'], waf_stacks=['test1-waf'])

        def delete(service, operation, *args, region):
            if operation == 'delete-stack':
                account.stacks.pop((region, args[1]))
            if operation == 'list-object-versions':
                return {}
            return Account.__call__(account, service, operation, *args, region=region)

        code, text, _ = run_deploy(['--prefix', 'test1', '--cleanup-test'], delete, ['test1'])
        self.assertEqual(code, 0, text)
        deleted_stacks = [(c[3], c[2][1]) for c in account.calls if c[1] == 'delete-stack']
        self.assertEqual(deleted_stacks, [
            ('ap-southeast-1', 'test1-frontend'),
            ('us-east-1', 'test1-waf'),
            ('ap-southeast-1', 'test1-backend'),
            ('ap-southeast-1', 'test1-data'),
        ])
        unlocked = [c[2][1] for c in account.calls
                    if c[1] == 'update-table' and '--no-deletion-protection-enabled' in c[2]]
        self.assertEqual(set(unlocked), {f'test1-{t}' for t in deploy.TABLES})
        # Deletion protection must be disabled before test1-data stack deletion deletes Sessions/LoginRate.
        first_data_delete = next(i for i, c in enumerate(account.calls)
                                 if c[1] == 'delete-stack' and c[2][1] == 'test1-data')
        last_unlock = max(i for i, c in enumerate(account.calls) if c[1] == 'update-table')
        self.assertLess(last_unlock, first_data_delete)
        deleted = [(c[1], c[2][1]) for c in account.calls if c[1].startswith('delete-')]
        self.assertIn(('delete-table', 'test1-Users'), deleted)
        self.assertIn(('delete-bucket', f'test1-private-documents-{ACCOUNT}-ap-southeast-1'), deleted)
        self.assertIn(('delete-bucket', f'test1-documents-backup-{ACCOUNT}-ap-southeast-1'), deleted)
        self.assertIn(('delete-bucket', f'test1-artifacts-{ACCOUNT}-ap-southeast-1'), deleted)
        self.assertIn(('delete-secret', 'test1/auth'), deleted)


def parse_cfn_sections(rel_path):
    """Extract top-level CloudFormation sections and 2-space blocks without requiring PyYAML."""
    text = (ROOT / rel_path).read_text()
    sections, section, item = {}, None, None
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith('#'):
            continue
        indent = len(raw) - len(raw.lstrip(' '))
        if indent == 0 and raw.endswith(':'):
            section = raw[:-1]
            sections.setdefault(section, {})
            item = None
        elif section and indent == 2 and re.match(r'^  [A-Za-z0-9]+:\s*$', raw):
            item = raw.strip()[:-1]
            sections[section][item] = []
        elif section and item:
            sections[section][item].append(raw)
    return text, {sec: {k: '\n'.join(v) for k, v in items.items()} for sec, items in sections.items()}


class TemplateParityTests(unittest.TestCase):
    def test_data_template_enables_pitr_and_deletion_protection_on_all_six_tables(self):
        _, sections = parse_cfn_sections('infra/account/data.yaml')
        tables = {name: body for name, body in sections['Resources'].items()
                  if 'Type: AWS::DynamoDB::Table' in body}
        self.assertEqual(set(tables), {'Users', 'IdentityLinks', 'Sessions', 'LoginRate', 'Partners', 'Business'})
        for name, body in tables.items():
            self.assertIn('PointInTimeRecoveryEnabled: true', body, f'{name} missing PITR')
            self.assertIn('DeletionProtectionEnabled: true', body, f'{name} missing DeletionProtection')

    def test_data_template_replicates_ready_documents_to_versioned_backup_bucket(self):
        _, sections = parse_cfn_sections('infra/account/data.yaml')
        resources = sections['Resources']
        self.assertIn('DocumentsBackup', resources)
        backup = resources['DocumentsBackup']
        self.assertIn('Type: AWS::S3::Bucket', backup)
        self.assertIn('${Prefix}-documents-backup-${AWS::AccountId}-${AWS::Region}', backup)
        self.assertIn('Status: Enabled', backup)
        self.assertIn('BlockPublicPolicy: true', backup)
        self.assertIn('ObjectOwnership: BucketOwnerEnforced', backup)
        docs = resources['Documents']
        self.assertIn('ReplicationConfiguration:', docs)
        self.assertIn('Id: CSTUHubReadyDocumentsBackup', docs)
        self.assertIn('Prefix: documents/ready/', docs)
        self.assertIn('DeleteMarkerReplication:', docs)

    def test_backend_template_matches_production_retention_throttling_alarms_sns_dashboard_and_budget(self):
        _, sections = parse_cfn_sections('infra/account/backend.yaml')
        params = sections['Parameters']
        resources = sections['Resources']
        self.assertIn('Default: 50', params['ApiRateLimit'])
        self.assertIn('ThrottlingBurstLimit: 100', resources['DefaultStage'])
        log_groups = {n: b for n, b in resources.items() if 'Type: AWS::Logs::LogGroup' in b}
        self.assertEqual(len(log_groups), 4)
        for name, body in log_groups.items():
            self.assertIn('RetentionInDays: 90', body, f'{name} retention != 90')
        topics = {n: b for n, b in resources.items() if 'Type: AWS::SNS::Topic' in b}
        self.assertEqual(len(topics), 1)
        self.assertIn('CSTUHub-System-Alerts', next(iter(topics.values())))
        subs = {n: b for n, b in resources.items() if 'Type: AWS::SNS::Subscription' in b}
        self.assertEqual(len(subs), 1)
        sub_body = next(iter(subs.values()))
        self.assertIn('Condition: HasAlertEmail', sub_body)
        self.assertIn('Protocol: email', sub_body)
        alarms = {n: b for n, b in resources.items() if 'Type: AWS::CloudWatch::Alarm' in b}
        self.assertEqual(len(alarms), 10)
        all_alarms = '\n'.join(alarms.values())
        self.assertIn('CSTUHub-API-5xx', all_alarms)
        self.assertIn('CSTUHub-API-SlowResponses', all_alarms)
        for fn in ('CSTUHubAuth', 'tuAuthLogin', 'fetchPartnersData', 'getPublicPartners'):
            self.assertIn(f'{fn}-Errors', all_alarms)
            self.assertIn(f'{fn}-Throttles', all_alarms)
        dashboards = {n: b for n, b in resources.items() if 'Type: AWS::CloudWatch::Dashboard' in b}
        self.assertEqual(len(dashboards), 1)
        self.assertIn('CSTUHub-System-Monitoring-Singapore', next(iter(dashboards.values())))
        budgets = {n: b for n, b in resources.items() if 'Type: AWS::Budgets::Budget' in b}
        self.assertEqual(len(budgets), 1)
        budget_body = next(iter(budgets.values()))
        self.assertIn('Condition: HasAlertEmail', budget_body)
        self.assertIn('NotificationType: ACTUAL', budget_body)
        self.assertIn('NotificationType: FORECASTED', budget_body)

    def test_waf_template_lives_separately_with_production_rules_and_proposal_upload_exception(self):
        self.assertTrue((ROOT / 'infra/account/waf.yaml').is_file(), 'infra/account/waf.yaml missing')
        text, sections = parse_cfn_sections('infra/account/waf.yaml')
        resources = sections['Resources']
        self.assertEqual(len(resources), 1)
        web_acl = next(iter(resources.values()))
        self.assertIn('Type: AWS::WAFv2::WebACL', web_acl)
        self.assertIn('Scope: CLOUDFRONT', web_acl)
        self.assertIn('CSTUHub-Singapore-Firewall', web_acl)
        for managed in ('AWSManagedRulesAmazonIpReputationList',
                        'AWSManagedRulesCommonRuleSet',
                        'AWSManagedRulesKnownBadInputsRuleSet'):
            self.assertIn(managed, web_acl)
        self.assertIn('SizeRestrictions_BODY', web_acl)
        self.assertIn('Block-Large-Body-Except-Proposal-Files', web_acl)
        self.assertIn('^/api/proposals/proposal-[a-f0-9]{64}/files/(draft|support|evidence)$', text)
        self.assertIn('WebAclArn', sections['Outputs'])
        _, frontend_sections = parse_cfn_sections('infra/account/frontend.yaml')
        self.assertIn('AppArn', frontend_sections['Outputs'])

    def test_bootstrap_template_creates_repo_scoped_github_oidc_role_and_workflow_uses_variables(self):
        self.assertTrue((ROOT / 'infra/account/bootstrap.yaml').is_file(), 'infra/account/bootstrap.yaml missing')
        text, sections = parse_cfn_sections('infra/account/bootstrap.yaml')
        self.assertIn('GitHubOidcProvider', sections['Resources'])
        self.assertIn('GitHubDeployRole', sections['Resources'])
        role = sections['Resources']['GitHubDeployRole']
        self.assertIn('repo:${GitHubRepo}:ref:refs/heads/main', role)
        self.assertIn('CSTUHubGitHubAuthDeployRole', role)
        self.assertIn('lambda:UpdateFunctionCode', role)
        self.assertNotIn('lambda:UpdateFunctionConfiguration', role)
        workflow = (ROOT / '.github/workflows/lambda-deploy.yml').read_text()
        self.assertIn("vars.AWS_DEPLOY_ACCOUNT_ID || '781485979426'", workflow)
        self.assertIn("vars.AWS_DEPLOY_ROLE_NAME || 'CSTUHubGitHubAuthDeployRole'", workflow)
        self.assertIn("vars.AWS_REGION || 'ap-southeast-1'", workflow)
        self.assertIn('env.AWS_DEPLOY_ACCOUNT_ID', workflow)
        self.assertIn('env.AWS_DEPLOY_ROLE_NAME', workflow)
        self.assertIn('env.AWS_REGION', workflow)
        self.assertNotIn('arn:aws:iam::${{ vars.', workflow)
        _, frontend_sections = parse_cfn_sections('infra/account/frontend.yaml')
        self.assertIn('GitHubRepo', frontend_sections['Parameters'])
        self.assertIn('GitHubToken', frontend_sections['Parameters'])
        self.assertIn('NoEcho: true', frontend_sections['Parameters']['GitHubToken'])


if __name__ == '__main__':
    unittest.main()
