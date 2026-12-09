"""Collect fresh, local engineering checks; never authorize execution."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SELECTOR_HISTORY_PATH = ROOT / 'evidence/selector-history-v1/audit.json'
SELECTOR_HISTORY_SHA256 = 'd8adcd7e13fb5f5a2ddc5814879c4069c7fef36c8304544a31905fb0d6e0e219'
LEGACY_EXCEPTION_PATH = ROOT / 'evidence/legacy-exception-v1/decision.json'
LEGACY_EXCEPTION_SHA256 = 'a433d8012c15d9fe8960bbd8730cef7870f31a404a7b343fc1712ff6251f37c2'
LEGACY_EXCEPTION_ID = 'original-selector-before-tdd-request'


def selector_tdd_observation(path=SELECTOR_HISTORY_PATH):
    """Recognize the retained contrary history; never invent a historical pass."""
    try:
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != SELECTOR_HISTORY_SHA256:
            return None
        record = json.loads(raw)
    except (OSError, ValueError):
        return None
    if (isinstance(record, dict) and record.get('conclusion') == 'implementation_preceded_tests'
            and record.get('prior_selector_red_green_retained') is False):
        return False
    return None


def grade_checks(required, observations):
    values = [observations.get(name) for name in required]
    if any(value is False for value in values):
        return 'RED'
    return 'GREEN' if values and all(value is True for value in values) else 'AMBER'


def selector_legacy_exception_observation(path=LEGACY_EXCEPTION_PATH):
    """Validate this retained owner decision, never a historical TDD pass."""
    try:
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != LEGACY_EXCEPTION_SHA256:
            return None
        record = json.loads(raw)
    except (OSError, ValueError):
        return None
    if (record.get('id') == LEGACY_EXCEPTION_ID
            and record.get('owner_decision') == 'approved'
            and record.get('excepted_gate') == 'prior-tdd-provenance'
            and record.get('history_sha256') == SELECTOR_HISTORY_SHA256
            and record.get('historical_observation') is False
            and record.get('product_requirements_unchanged') is True
            and record.get('authorizes_execution') is False
            and selector_tdd_observation() is False):
        return True
    return None


def aggregate(colors):
    colors = list(colors)
    if 'RED' in colors:
        return 'RED'
    return 'GREEN' if colors and all(color == 'GREEN' for color in colors) else 'AMBER'


def build_matrix(rubric, observations):
    rows, ids = [], set()
    if not rubric.get('gates'):
        raise ValueError('At least one scoped gate is required')
    for gate in rubric['gates']:
        required = gate.get('required_checks')
        if (not isinstance(gate.get('id'), str) or not gate['id'] or gate['id'] in ids
                or gate.get('category') not in {'engineering', 'process', 'product'}
                or not isinstance(required, list) or not required
                or any(not isinstance(name, str) or not name for name in required)
                or len(set(required)) != len(required)
                or not gate.get('scope')):
            raise ValueError('Invalid or duplicate rubric gate')
        ids.add(gate['id'])
        exception = gate.get('legacy_exception')
        if exception is not None and not (
                exception == LEGACY_EXCEPTION_ID and gate['id'] == 'prior-tdd-provenance'
                and gate['category'] == 'process'
                and required == ['prior_selector_red_green_retained']):
            raise ValueError('Legacy exception is limited to the original selector history')
        excepted = (exception == LEGACY_EXCEPTION_ID
                    and observations.get('selector_legacy_exception_valid') is True)
        rows.append({**gate, 'color': grade_checks(required, observations),
                     'required_for_overall': not excepted,
                     'disposition': 'approved_legacy_exception' if excepted else 'required',
                     'observations': {name: observations.get(name) for name in required}})
    categories = {category: aggregate(row['color'] for row in rows
                                      if row['category'] == category and row['required_for_overall'])
                  for category in sorted({row['category'] for row in rows})}
    return {'schema_version': 'sdavl.engineering-matrix/v2', 'rows': rows,
            'categories': categories,
            'overall': aggregate(row['color'] for row in rows if row['required_for_overall']),
            'overall_including_excepted_history': aggregate(row['color'] for row in rows),
            'authorizes_execution': False,
            'boundary': 'Local source-bound observations, not independent attestation or product qualification.'}


def check_tests(ids, outcomes, minimum):
    values = [outcomes.get(name) for name in ids]
    if any(value is False for value in values):
        return False
    if not ids or len(ids) < minimum or any(value is not True for value in values):
        return None
    return True


def new_run_directory(path):
    Path(path).mkdir(parents=True, exist_ok=False)


def schema_matches(published, model_schema):
    return published == {'$schema': 'https://json-schema.org/draft/2020-12/schema', **model_schema}


def snapshot():
    paths = [ROOT / 'requirements.txt', ROOT / 'requirements-support-routing.txt',
             ROOT / 'CONTRIBUTING.md', ROOT / 'docs/engineering-validation.md',
             ROOT / 'docs/document-experiment-protocol.md', ROOT / 'docs/admission-protocol-v1.md',
             ROOT / 'docs/clause-adapter-protocol-v1.md']
    if SELECTOR_HISTORY_PATH.is_file():
        paths.append(SELECTOR_HISTORY_PATH)
    if LEGACY_EXCEPTION_PATH.is_file():
        paths.append(LEGACY_EXCEPTION_PATH)
    for folder in ('sdavl', 'tests', 'contracts', 'fixtures', 'vendor', '.github'):
        paths.extend(p for p in (ROOT / folder).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)}


def test_ids(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_ids(item)
        else:
            yield item.id()


class ObservedTestResult(unittest.TextTestResult):
    """Record parent outcomes only from events; unrun/partial tests are unknown.

    Every observed outcome event is retained in `events`. Class and module
    fixture failures arrive as `unittest.suite._ErrorHolder` pseudo-tests;
    they are recorded in `error_holders` for ancestor attribution by the
    collector and never enter the discovered-parent outcome denominator.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.outcomes = {}
        self.started_ids = []
        self.completed_ids = []
        self.events = []
        self.error_holders = []

    @staticmethod
    def _holder(test):
        return isinstance(test, unittest.suite._ErrorHolder)

    def startTest(self, test):
        self.started_ids.append(test.id())
        super().startTest(test)

    def stopTest(self, test):
        self.completed_ids.append(test.id())
        super().stopTest(test)

    def observe(self, test, value):
        parent = getattr(test, 'test_case', test)
        name = parent.id()
        if self.outcomes.get(name) is not False:
            self.outcomes[name] = value

    def _record(self, kind, test, value):
        identity = test.id()
        parent = None if self._holder(test) else getattr(test, 'test_case', test).id()
        self.events.append({'kind': kind, 'id': identity,
                            'parent': parent, 'observation': value})

    def addSuccess(self, test):
        self._record('success', test, True)
        self.observe(test, True)
        super().addSuccess(test)

    def addFailure(self, test, err):
        self._record('failure', test, False)
        self.observe(test, False)
        super().addFailure(test, err)

    def addError(self, test, err):
        self._record('error', test, False)
        # A fixture pseudo-test has no parent-test outcome of its own; the
        # collector attributes it to the discovered descendants of the
        # failing class or module scope.
        if self._holder(test):
            self.error_holders.append(test.id())
        else:
            self.observe(test, False)
        super().addError(test, err)

    def addSubTest(self, test, subtest, err):
        if subtest is not None:
            self.events.append({
                'kind': 'subtest', 'id': subtest.id(), 'parent': test.id(),
                'observation': False if err is not None else None})
        if err is not None:
            self.observe(test, False)
        super().addSubTest(test, subtest, err)

    def addSkip(self, test, reason):
        # A skipped fixture pseudo-test is not an unsuccessful event; the
        # tests it prevented from starting keep their own unknown outcomes.
        self._record('skip', test, None)
        if not self._holder(test):
            self.observe(test, None)
        super().addSkip(test, reason)

    def addExpectedFailure(self, test, err):
        self._record('expected_failure', test, None)
        self.observe(test, None)
        super().addExpectedFailure(test, err)

    def addUnexpectedSuccess(self, test):
        self._record('unexpected_success', test, False)
        self.observe(test, False)
        super().addUnexpectedSuccess(test)


def collect(output):
    from .capability_selection import Availability, CapabilityRecord, TaskRequest
    from .document_experiment import run

    output = Path(output)
    new_run_directory(output)
    started = datetime.now(timezone.utc).isoformat()
    before = snapshot()
    rubric = json.loads((ROOT / 'contracts/engineering-rubric.json').read_text())
    observations = {'prior_selector_red_green_retained': selector_tdd_observation(),
                    'selector_legacy_exception_valid': selector_legacy_exception_observation()}
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    planned = list(test_ids(suite))
    with (output / 'tests.txt').open('x') as stream:
        result = unittest.TextTestRunner(stream=stream, verbosity=2,
                                        resultclass=ObservedTestResult).run(suite)
    outcomes = dict.fromkeys(planned, None)
    outcomes.update(result.outcomes)
    # Class and module fixture failures are attributed to every discovered
    # descendant, including tests a setup error prevented from starting.
    # unittest reports the failing scope as 'setUpClass (module.Class)' or
    # 'setUpModule (module)'; a nesting-unfriendly identity simply fails to
    # match and falls through to the conservative veto below.
    unattributed_failures = []
    for holder in result.error_holders:
        match = re.fullmatch(
            r'(setUpClass|tearDownClass|setUpModule|tearDownModule) \((.+)\)', holder)
        target = match.group(2) if match else holder
        descendants = [test for test in planned
                       if test == target or test.startswith(target + '.')]
        if descendants:
            for test in descendants:
                # A later fixture error overrides an earlier passing callback.
                outcomes[test] = False
        else:
            unattributed_failures.append(holder)
    planned_set = set(planned)
    # An unsuccessful event with no attributable parent or fixture ancestor
    # leaves the affected scope unknown.
    unattributed_failures.extend(
        name for name, value in result.outcomes.items()
        if value is False and name not in planned_set)
    # Inventory completeness requires a nonempty unique discovered plan whose
    # exact parent identities start and stop with an agreeing runner count;
    # equal counts with substituted identities cannot satisfy it.
    inventory = bool(planned) and (len(planned) == len(set(planned)) == result.testsRun
                                   == len(result.started_ids) == len(result.completed_ids)
                                   and set(planned) == set(result.started_ids)
                                   == set(result.completed_ids))
    # An unsuccessful runner or an incomplete inventory vetoes all_tests; an
    # incomplete inventory can never produce a passing observation.
    observations['all_tests'] = (check_tests(planned_set, outcomes, 1)
                                 if result.wasSuccessful() and inventory else False)
    observations['test_inventory_complete'] = inventory
    component_counts = {}
    for name, spec in rubric['test_groups'].items():
        ids = {test for test in planned if test.startswith(spec['prefix'])}
        observations[name] = check_tests(ids, outcomes, spec['minimum'])
        component_counts[name] = len(ids)
    if unattributed_failures:
        # The affected scope is unknown, so every component conservatively
        # loses any passing verdict.
        for name in rubric['test_groups']:
            observations[name] = False

    schema_models = {'availability': Availability, 'capability-record': CapabilityRecord, 'task-request': TaskRequest}
    observations['published_schemas_match'] = all(
        schema_matches(json.loads((ROOT / ('contracts/' + name + '.schema.json')).read_text()), model.model_json_schema())
        for name, model in schema_models.items())
    try:
        experiment = run()
        observations['frozen_evaluation'] = (
            not experiment['expectation_mismatches'] and len(experiment['rows']) == 60
            and set(experiment['summaries']) == {'adaptive', 'fixed_cpu', 'fixed_gpu'}
            and all(summary['planned_cases'] == 20 for summary in experiment['summaries'].values())
            and experiment['model_calls'] == 0 and experiment['workload_actions'] == 0
            and experiment['authorizes_execution'] is False)
    except Exception as exc:
        observations['frozen_evaluation'] = False
        experiment = {'error': type(exc).__name__, 'message': str(exc), 'authorizes_execution': False}
    (output / 'document-experiment.json').write_text(json.dumps(experiment, indent=2) + '\n')
    observations['source_unchanged_during_run'] = before == snapshot()
    report = build_matrix(rubric, observations)
    revision = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    report.update(generated_at=datetime.now(timezone.utc).isoformat(), started_at=started,
                  source_revision=revision.stdout.strip() if revision.returncode == 0 else None,
                  source_revision_note='HEAD at collection; source_sha256 binds exact working files, including uncommitted edits.',
                  source_sha256=before, python=platform.python_version(),
                  test_count=result.testsRun, component_test_counts=component_counts,
                  test_inventory={'planned': planned, 'started': result.started_ids,
                                  'stopped': result.completed_ids,
                                  'runner_successful': result.wasSuccessful()},
                  test_events=result.events,
                  test_outcomes={test: outcomes.get(test) for test in planned},
                  artifact_sha256={name: hashlib.sha256((output / name).read_bytes()).hexdigest()
                                   for name in ('tests.txt', 'document-experiment.json')})
    (output / 'matrix.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path, help='New directory for retained evidence.')
    parser.add_argument('--require', choices=('all', 'engineering'), default='all',
                        help='Exit-code scope; all rows remain visible in either mode.')
    args = parser.parse_args()
    report = collect(args.output_dir)
    print(json.dumps({key: report[key] for key in ('overall', 'categories', 'test_count', 'rows')}, indent=2))
    color = report['overall'] if args.require == 'all' else report['categories']['engineering']
    return {'GREEN': 0, 'RED': 2, 'AMBER': 3}[color]


if __name__ == '__main__':
    raise SystemExit(main())
