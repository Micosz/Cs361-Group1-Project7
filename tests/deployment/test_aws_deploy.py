"""New-account deploy command (#339): plan, confirmation and safety rules, without AWS."""
import importlib.util
import json
from pathlib import Path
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
        self.calls.append((service, operation, args))
        answer = self.answers.get((service, operation), {})
        if isinstance(answer, Exception):
            raise answer
        return answer(args) if callable(answer) else answer


def run(argv, aws=None, answers=()):
    output, replies = [], list(answers)
    code = deploy.main(argv, aws=aws or FakeAws(), ask=lambda question, secret=False: replies.pop(0),
                       out=output.append)
    return code, '\n'.join(output)


class DryRunTests(unittest.TestCase):
    def test_default_dry_run_plans_production_names_without_calling_aws(self):
        aws = FakeAws()
        code, text = run(['--dry-run'], aws)
        self.assertEqual(code, 0)
        self.assertEqual(aws.calls, [])
        # Stacks in dependency order: hosting/artifacts first, data, backend, then rewrites.
        self.assertLess(text.index('cstuhub-frontend'), text.index('cstuhub-data'))
        self.assertLess(text.index('cstuhub-data'), text.index('cstuhub-backend'))
        self.assertIn('CSTUHub-Users', text)
        self.assertIn('CSTUHubAuth', text)
        self.assertIn('ap-southeast-1', text)


ACCOUNT = '123456789012'
PASSWORD = 'synthetic-only-password'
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
         'describe-secret', 'head-object', 'get-item', 'get-app', 'get-job', 'describe-change-set')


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
        code, text = run([], aws, answers=[PASSWORD, '', 'n'])
        self.assertNotEqual(code, 0)
        self.assertIn('CSTUHub-Users', text)  # the plan is shown before the question
        self.assertEqual(writes(aws), [])

    def test_skip_confirmation_is_refused_when_the_account_already_has_this_deployment(self):
        aws = FakeAws(EXISTING)
        code, text = run(['--yes'], aws)
        self.assertNotEqual(code, 0)
        self.assertIn('--yes', text)
        self.assertEqual(writes(aws), [])


class Account(FakeAws):
    """A small in-memory AWS account: stacks, change sets, secrets, Users rows and artifacts."""

    def __init__(self, stacks=(), no_changes=False):
        super().__init__(IDENTITY)
        self.stacks = {name: {'StackStatus': 'CREATE_COMPLETE', 'Outputs': self.outputs_for(name),
                              'Parameters': [{'ParameterKey': 'Prefix'}, {'ParameterKey': 'TuSecretVersion'}]}
                       for name in stacks}
        self.secrets, self.users, self.no_changes, self.pending = {}, {}, no_changes, {}

    @staticmethod
    def outputs_for(name):
        values = {'frontend': {'AppId': 'dabc123', 'Origin': 'https://main.dabc123.amplifyapp.com',
                               'ArtifactBucket': 'artifacts'},
                  'backend': {'ApiEndpoint': 'https://api.example.test/default'}}.get(name.rsplit('-', 1)[1], {})
        return [{'OutputKey': k, 'OutputValue': v} for k, v in values.items()]

    def __call__(self, service, operation, *args, region):
        self.calls.append((service, operation, args))
        option = lambda flag: args[args.index(flag) + 1]
        if (service, operation) == ('sts', 'get-caller-identity'):
            return {'Account': ACCOUNT}
        if operation == 'describe-stacks':
            if option('--stack-name') not in self.stacks:
                raise deploy.AwsError(service, operation, 'ValidationError')
            return {'Stacks': [self.stacks[option('--stack-name')]]}
        if operation == 'create-change-set':
            self.pending[option('--stack-name')] = json.loads(option('--parameters'))
            return {}
        if operation == 'describe-change-set':
            if self.no_changes:
                return {'Status': 'FAILED', 'StatusReason': "The submitted information didn't contain changes."}
            return {'Status': 'CREATE_COMPLETE', 'Changes': [{'ResourceChange': {
                'Action': 'Modify', 'LogicalResourceId': 'X', 'ResourceType': 'AWS::S3::Bucket'}}]}
        if operation == 'execute-change-set':
            name = option('--stack-name')
            self.stacks[name] = {'StackStatus': 'CREATE_COMPLETE', 'Outputs': self.outputs_for(name)}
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
        if operation == 'get-job':
            return {'job': {'summary': {'status': 'SUCCEED'}}}
        return {}


class FakeTools:
    def __init__(self):
        self.done = []

    def commit(self):
        return 'c' * 40

    def package(self, function, output):
        self.done.append(('package', function))

    def build_site(self, output):
        self.done.append(('build',))

    def upload(self, url, path):
        self.done.append(('upload', url))

    def smoke(self, origin, password, out, tu_configured=False):
        self.done.append(('smoke', origin))


def run_deploy(argv, account, answers):
    output, replies, tools = [], list(answers), FakeTools()
    deploy.sleep = lambda seconds: None
    code = deploy.main(argv, aws=account, ask=lambda question, secret=False: replies.pop(0),
                       out=output.append, tools=tools)
    return code, '\n'.join(output), tools


class DeployTests(unittest.TestCase):
    def test_empty_account_runs_end_to_end_after_one_confirmation(self):
        account = Account()
        code, text, tools = run_deploy([], account, [PASSWORD, '', 'y'])
        self.assertEqual(code, 0, text)
        changed = [c[2][1] for c in account.calls if c[1] == 'execute-change-set']
        self.assertEqual(changed, ['cstuhub-frontend', 'cstuhub-data', 'cstuhub-backend', 'cstuhub-frontend'])
        self.assertEqual(len(account.users), 7)
        self.assertIn(('smoke', 'https://main.dabc123.amplifyapp.com'), tools.done)
        self.assertIn('https://main.dabc123.amplifyapp.com', text)
        # Secrets travel in a private file, never as a command-line argument.
        self.assertFalse(any(PASSWORD in json.dumps(c) for c in account.calls))
        backend = {p['ParameterKey']: p.get('ParameterValue') for p in account.pending['cstuhub-backend']}
        self.assertEqual(backend['TuSecretVersion'], '')
        self.assertEqual(backend['AuthZipVersion'], 'zip-CSTUHubAuth.zip')
        self.assertEqual(backend['ArtifactPrefix'], 'releases/' + 'c' * 40)

    def test_course_accounts_get_their_role_and_only_executive_manages_roles(self):
        account = Account()
        run_deploy([], account, [PASSWORD, '', 'y'])
        roles = {u['displayName']['S']: ([g['M']['role']['S'] for g in u['grants']['L']],
                                         len(u['capabilities']['L'])) for u in account.users.values()}
        self.assertEqual(roles['studenta'], (['student'], 0))
        self.assertEqual(roles['coordinatora'], (['coordinator'], 0))
        self.assertEqual(roles['executive'], (['executive'], 1))
        self.assertEqual(roles['employee'], ([], 0))

    def test_tu_key_entered_at_start_is_stored_and_passed_to_the_backend(self):
        account = Account()
        code, text, _ = run_deploy([], account, [PASSWORD, 'tu-key-value', 'y'])
        self.assertEqual(code, 0, text)
        self.assertIn('cstuhub/tu', account.secrets)
        backend = {p['ParameterKey']: p.get('ParameterValue') for p in account.pending['cstuhub-backend']}
        self.assertEqual(backend['TuSecretVersion'], account.secrets['cstuhub/tu']['VersionId'])

    def test_existing_deployment_confirms_each_stack_and_declining_stops_there(self):
        account = Account(stacks=['cstuhub-frontend', 'cstuhub-data', 'cstuhub-backend'])
        code, text, _ = run_deploy([], account, [PASSWORD, '', 'n'])
        self.assertNotEqual(code, 0)
        self.assertIn('Changes to cstuhub-frontend', text)
        self.assertFalse(any(c[1] == 'execute-change-set' for c in account.calls))

    def test_rerun_with_nothing_to_change_skips_stacks_without_asking(self):
        account = Account(stacks=['cstuhub-frontend', 'cstuhub-data', 'cstuhub-backend'], no_changes=True)
        account.secrets['cstuhub/auth'] = None
        del account.secrets['cstuhub/auth']
        code, text, _ = run_deploy([], account, [PASSWORD, ''])
        self.assertEqual(code, 0, text)
        self.assertIn('cstuhub-data: no changes', text)

    def test_rerun_with_a_different_password_stops_before_any_stack_change(self):
        account = Account()
        run_deploy([], account, [PASSWORD, '', 'y'])
        before = len(account.calls)
        code, text, _ = run_deploy([], account, ['another-password-123', ''])
        self.assertNotEqual(code, 0)
        self.assertIn('same password', text)
        self.assertFalse(any(c[1] == 'create-change-set' for c in account.calls[before:]))

    def test_rerun_without_typing_a_tu_key_keeps_the_existing_one(self):
        account = Account()
        run_deploy([], account, [PASSWORD, 'tu-key-value', 'y'])
        kept = account.secrets['cstuhub/tu']['VersionId']
        code, text, _ = run_deploy([], account, [PASSWORD, ''] + ['y'] * 4)
        self.assertEqual(code, 0, text)
        backend = {p['ParameterKey']: p.get('ParameterValue') for p in account.pending['cstuhub-backend']}
        self.assertEqual(backend['TuSecretVersion'], kept)


    def test_full_amplify_quota_stops_before_any_write_and_says_where_to_ask(self):
        account = Account()
        base = account.__class__.__call__
        def answer(service, operation, *args, region):
            if operation == 'list-apps':
                account.calls.append((service, operation, args))
                return {'apps': [{}] * 25}
            if operation == 'list-service-quotas':
                account.calls.append((service, operation, args))
                return {'Quotas': [{'QuotaName': 'Maximum number of apps', 'Value': 25.0}]}
            return base(account, service, operation, *args, region=region)
        code, text, _ = run_deploy([], answer, [PASSWORD, '', 'y'])
        self.assertNotEqual(code, 0)
        self.assertIn('Service Quotas', text)
        self.assertEqual(writes(account), [])


class SetTuKeyTests(unittest.TestCase):
    def test_new_key_updates_only_the_tu_secret_version(self):
        account = Account(stacks=['cstuhub-backend'])
        code, text, _ = run_deploy(['--set-tu-key'], account, ['tu-key-value'])
        self.assertEqual(code, 0, text)
        parameters = {p['ParameterKey']: p for p in account.pending['cstuhub-backend']}
        self.assertTrue(parameters['Prefix']['UsePreviousValue'])
        self.assertEqual(parameters['TuSecretVersion']['ParameterValue'], account.secrets['cstuhub/tu']['VersionId'])
        self.assertNotIn('tu-key-value', json.dumps(account.calls))


class CleanupTests(unittest.TestCase):
    def test_failed_stack_deletion_stops_instead_of_waiting_forever(self):
        account = Account(stacks=['test1-frontend'])
        def delete(service, operation, *args, region):
            if operation == 'delete-stack':
                account.stacks[args[1]]['StackStatus'] = 'DELETE_FAILED'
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

    def test_cleanup_deletes_stacks_then_retained_tables_buckets_and_secrets(self):
        account = Account(stacks=['test1-frontend', 'test1-data', 'test1-backend'])
        def delete(service, operation, *args, region):
            if operation == 'delete-stack':
                account.stacks.pop(args[1])
            if operation == 'list-object-versions':
                return {}
            return Account.__call__(account, service, operation, *args, region=region)
        code, text, _ = run_deploy(['--prefix', 'test1', '--cleanup-test'], delete, ['test1'])
        self.assertEqual(code, 0, text)
        deleted = [(c[1], c[2][1]) for c in account.calls if c[1].startswith('delete-')]
        self.assertEqual([d[1] for d in deleted if d[0] == 'delete-stack'], ['test1-frontend', 'test1-backend', 'test1-data'])
        self.assertIn(('delete-table', 'test1-Users'), deleted)
        self.assertIn(('delete-bucket', f'test1-private-documents-{ACCOUNT}-ap-southeast-1'), deleted)
        self.assertIn(('delete-secret', 'test1/auth'), deleted)


if __name__ == '__main__':
    unittest.main()
