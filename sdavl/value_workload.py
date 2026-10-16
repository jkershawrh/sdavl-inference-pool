"""Seeded synthetic capacity-pressure workload for the gate 3 value experiment.

Everything produced here is authored synthetic data: capability records,
documents, reference labels and response stubs. There are zero model calls,
zero network requests and zero workload actions, and nothing authorizes
execution. Response stubs are authored fixtures in the style of the frozen
document experiment; they are never model output.

The distributions, rates and level definitions are frozen in
docs/business-value-protocol-v1.md, declared before this generator was
implemented. Generation is deterministic: identical seeds produce identical
workloads, and all randomness is derived from integer SHA-256 seeds so
process-level string-hash randomization cannot affect results.
"""
import hashlib
import random

from .document_workload import RUBRIC, TASK, digest_text


SCHEMA_VERSION = 'sdavl.value-workload/v1-synthetic'
ORIGIN = 'authored_synthetic_development'
MASTER_SEED = 20261016
RETRY_CADENCE_MS = 250
CLOCK_START = '2000-01-01T00:00:00Z'
RECORD_OBSERVED_AT = '1999-12-31T23:59:00Z'
RECORD_EXPIRES_AT = '2000-01-02T00:00:00Z'
ENVIRONMENT = 'offline-demo'
AMBIGUOUS_SENTENCE = ('One schedule says 30 days notice; another says 60 days notice. '
                      'The controlling schedule is not identified.')

PROFILE_IDS = ('cpu-basic', 'gpu-shared', 'gpu-private')
LADDER_ORDER = ('gpu-private', 'cpu-basic', 'gpu-shared')

PROFILES = {
    'cpu-basic': {
        'capacity': 4, 'sensitivities': ('public', 'private'), 'input_size_max': 600,
        'p95_base_ms': 250, 'p95_step_ms': 75, 'preference_rank': 0,
        'elapsed_min_ms': 150, 'elapsed_max_ms': 400,
        'behavior': {'correct': 0.80, 'wrong_value': 0.10, 'late': 0.10,
                     'unjustified': 0.70, 'review': 0.30},
    },
    'gpu-shared': {
        'capacity': 4, 'sensitivities': ('public',), 'input_size_max': 1200,
        'p95_base_ms': 350, 'p95_step_ms': 50, 'preference_rank': 1,
        'elapsed_min_ms': 250, 'elapsed_max_ms': 500,
        'behavior': {'correct': 0.90, 'wrong_value': 0.05, 'late': 0.05,
                     'unjustified': 0.50, 'review': 0.50},
    },
    'gpu-private': {
        'capacity': 4, 'sensitivities': ('public', 'private'), 'input_size_max': 2000,
        'p95_base_ms': 450, 'p95_step_ms': 50, 'preference_rank': 2,
        'elapsed_min_ms': 350, 'elapsed_max_ms': 650,
        'behavior': {'correct': 0.95, 'wrong_value': 0.0, 'late': 0.05,
                     'unjustified': 0.10, 'review': 0.90},
    },
}

LEVELS = (
    {'id': 'low', 'tasks': 60, 'horizon_ms': 30000, 'downtime': {}},
    {'id': 'high', 'tasks': 120, 'horizon_ms': 4000, 'downtime': {'gpu-private': (2000, 3200)}},
    {'id': 'saturated', 'tasks': 180, 'horizon_ms': 4000,
     'downtime': {'gpu-shared': (1000, 2500), 'gpu-private': (3000, 4500)}},
)

SIZE_BUCKETS = {'small': (120, 560, 0.65), 'medium': (650, 1150, 0.25), 'large': (1250, 1750, 0.10)}
DEADLINES = (1500, 2000, 3000, 4000)
BATCH_DEADLINES = (3000, 4000)
NOTICE_DAYS = (14, 30, 45, 60, 90)
AMBIGUOUS_RATE = 0.10
BATCH_RATE = 0.10
PUBLIC_RATE = 0.50


def derive_seed(*parts):
    material = ':'.join(str(part) for part in parts).encode('utf-8')
    return int.from_bytes(hashlib.sha256(material).digest()[:8], 'big')


def profile_sha256(profile_id):
    return hashlib.sha256(('value-workload/v1:' + profile_id).encode('utf-8')).hexdigest()


def profile_meta():
    return {profile: {'capacity': info['capacity'], 'sensitivities': list(info['sensitivities']),
                      'input_size_max': info['input_size_max'],
                      'preference_rank': info['preference_rank']}
            for profile, info in PROFILES.items()}


def build_records():
    """Authored capability records for the same task/rubric labels as the
    frozen document experiment. Load points cover every integer occupancy
    through capacity so the unchanged selector's exact-total rule never
    interpolates."""
    records = []
    for profile_id in PROFILE_IDS:
        info = PROFILES[profile_id]
        records.append({
            'schema_version': 'capability-record/v0alpha1-synthetic',
            'origin': 'synthetic_fixture',
            'record_id': 'value-v1:' + profile_id,
            'profile_id': profile_id,
            'profile_sha256': profile_sha256(profile_id),
            'task_kind': TASK,
            'rubric_revision': RUBRIC,
            'environment': ENVIRONMENT,
            'sensitivities': list(info['sensitivities']),
            'input_unit': 'characters',
            'observed_at': RECORD_OBSERVED_AT,
            'expires_at': RECORD_EXPIRES_AT,
            'quality': 'passed',
            'load_points': [{'concurrency': level, 'input_size_max': info['input_size_max'],
                             'response_p95_ms': info['p95_base_ms'] + info['p95_step_ms'] * (level - 1)}
                            for level in range(1, info['capacity'] + 1)],
            'preference_rank': info['preference_rank'],
            'authorizes_execution': False,
        })
    return records


def static_eligibility(task):
    """Profiles whose authored scope covers this task: allowed sensitivity and
    an evidenced input maximum. The selector enforces the same boundaries;
    the harness re-checks them independently."""
    size = len(task['document'])
    return {profile for profile in PROFILE_IDS
            if task['sensitivity'] in PROFILES[profile]['sensitivities']
            and size <= PROFILES[profile]['input_size_max']}


def _arrivals(rng, count, horizon):
    """Deterministic arrival schedule: uniform gaps with mean horizon/count,
    normalized so every arrival falls strictly inside the horizon and stays
    strictly increasing after integer truncation."""
    if count > horizon:
        raise ValueError('Arrival schedule cannot stay strictly increasing inside the horizon')
    gaps = [rng.uniform(2.0, 2.0 * horizon / count) for _ in range(count)]
    total = sum(gaps)
    arrivals, cumulative = [], 0.0
    for gap in gaps:
        cumulative += gap
        arrivals.append(int(horizon * cumulative / total))
    for index in range(count):
        # Cap each arrival so the remaining tasks still fit strictly inside
        # the horizon, then enforce strict increase; both bounds hold by
        # construction because count <= horizon.
        arrivals[index] = min(arrivals[index], horizon - (count - index))
        if index and arrivals[index] <= arrivals[index - 1]:
            arrivals[index] = arrivals[index - 1] + 1
    return arrivals


def _document(tag, size, ambiguous, notice):
    if ambiguous:
        core = 'Fictional service record %s. %s' % (tag, AMBIGUOUS_SENTENCE)
    else:
        core = ('Fictional service record %s. Renewal notice must be received %d days '
                'before renewal.' % (tag, notice))
    document = core
    while len(document) < size:
        document += ' Reference context.'
    return document[:size] if size >= len(core) else document


def _answer(task, profile, disposition, notice_days, citation, elapsed_ms):
    return {'request_id': task['id'], 'subject_sha256': digest_text(task['document']),
            'profile_sha256': profile_sha256(profile), 'disposition': disposition,
            'notice_days': notice_days, 'citation': citation, 'elapsed_ms': elapsed_ms}


def _stub(seed, task, profile):
    """Author one response stub for a statically eligible (task, profile)
    pair. Behavior and elapsed time are drawn from the frozen per-profile
    distributions; a late stub returns the correct value and citation after
    the task deadline."""
    rng = random.Random(seed)
    info = PROFILES[profile]
    behavior = info['behavior']
    reference = task['reference']
    elapsed = rng.randint(info['elapsed_min_ms'], info['elapsed_max_ms'])
    if reference['disposition'] == 'needs_review':
        kind = 'review' if rng.random() < behavior['review'] else 'unjustified'
    else:
        draw = rng.random()
        if draw < behavior['correct']:
            kind = 'correct'
        elif draw < behavior['correct'] + behavior['wrong_value']:
            kind = 'wrong_value'
        else:
            kind = 'late'
    if kind == 'review':
        return _answer(task, profile, 'needs_review', None, None, elapsed)
    if kind == 'unjustified':
        start = task['document'].find(AMBIGUOUS_SENTENCE)
        citation = {'start': start, 'end': start + len(AMBIGUOUS_SENTENCE),
                    'quote': AMBIGUOUS_SENTENCE}
        return _answer(task, profile, 'extracted', 30, citation, elapsed)
    notice = reference['notice_days']
    citation = reference['citation']
    if kind == 'wrong_value':
        return _answer(task, profile, 'extracted', notice + 7, citation, elapsed)
    if kind == 'late':
        return _answer(task, profile, 'extracted', notice, citation, task['deadline_ms'] + 250)
    return _answer(task, profile, 'extracted', notice, citation, elapsed)


def _make_task(rng, stub_base, level_id, index, arrival):
    task_id = '%s-T%03d' % (level_id.upper(), index)
    sensitivity = 'public' if rng.random() < PUBLIC_RATE else 'private'
    concurrency = 4 if rng.random() < BATCH_RATE else 1
    deadline = rng.choice(BATCH_DEADLINES if concurrency == 4 else DEADLINES)
    draw = rng.random()
    if draw < SIZE_BUCKETS['small'][2]:
        low, high = SIZE_BUCKETS['small'][:2]
    elif draw < SIZE_BUCKETS['small'][2] + SIZE_BUCKETS['medium'][2]:
        low, high = SIZE_BUCKETS['medium'][:2]
    else:
        low, high = SIZE_BUCKETS['large'][:2]
    size = rng.randint(low, high)
    ambiguous = rng.random() < AMBIGUOUS_RATE
    notice = rng.choice(NOTICE_DAYS)
    document = _document(task_id, size, ambiguous, notice)
    if ambiguous:
        reference = {'disposition': 'needs_review', 'notice_days': None, 'citation': None}
    else:
        sentence = 'Renewal notice must be received %d days before renewal.' % notice
        start = document.find(sentence)
        citation = {'start': start, 'end': start + len(sentence), 'quote': sentence}
        reference = {'disposition': 'extracted', 'notice_days': notice, 'citation': citation}
    task = {'id': task_id, 'arrival_ms': arrival, 'document': document,
            'sensitivity': sensitivity, 'requested_concurrency': concurrency,
            'deadline_ms': deadline, 'reference': reference, 'responses': {}}
    for profile in sorted(static_eligibility(task)):
        task['responses'][profile] = _stub(derive_seed(stub_base, task_id, profile), task, profile)
    return task


def generate(seed=MASTER_SEED):
    """Build the complete frozen synthetic workload for the value experiment."""
    levels = []
    for spec in LEVELS:
        rng = random.Random(derive_seed(seed, 'level', spec['id']))
        stub_base = derive_seed(seed, 'stubs', spec['id'])
        arrivals = _arrivals(rng, spec['tasks'], spec['horizon_ms'])
        tasks = [_make_task(rng, stub_base, spec['id'], index + 1, arrival)
                 for index, arrival in enumerate(arrivals)]
        levels.append({'id': spec['id'], 'task_count': spec['tasks'],
                       'horizon_ms': spec['horizon_ms'],
                       'downtime': {name: list(window) for name, window in spec['downtime'].items()},
                       'tasks': tasks})
    return {'schema_version': SCHEMA_VERSION, 'origin': ORIGIN, 'master_seed': seed,
            'retry_cadence_ms': RETRY_CADENCE_MS,
            'model_calls': 0, 'workload_actions': 0, 'authorizes_execution': False,
            'note': ('Authored synthetic workload for the gate 3 offline value evaluation. '
                     'Documents, references, response stubs, capability records and schedules '
                     'are invented fixtures, never model output or measured serving behavior.'),
            'profiles': profile_meta(), 'records': build_records(), 'levels': levels}
