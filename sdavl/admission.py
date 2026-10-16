"""Single-host admission experiment. No model transport or execution authority."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import uuid

from .capability_selection import CapabilityRecord, TaskRequest, qualification_reasons, stamp


VERSION = 'sdavl.local-admission/v2-fairness'
LEGACY_VERSION = 'sdavl.local-admission/v1-synthetic'
FAIRNESS_POLICY = 'sdavl.admission-fairness/v2.1'
FAIRNESS_DEFERRED = 'fairness_wider_request_waiting'
FAIRNESS_PATIENCE = 10
HELD = ('reserved', 'dispatching', 'unknown')
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
TABLES = {'metadata', 'profiles', 'requests', 'events'}
LEGACY_PROFILE_COLUMNS = {'profile_id', 'profile_sha256', 'environment', 'capacity'}
PROFILE_COLUMNS = LEGACY_PROFILE_COLUMNS | {'fairness_policy'}


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def _micros(value):
    delta = value.astimezone(timezone.utc) - EPOCH
    return (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds


def _iso(value):
    return (EPOCH + timedelta(microseconds=value)).isoformat()


def _text(value):
    return isinstance(value, str) and bool(value.strip())


class AdmissionLedger:
    """Trusted callers share a dedicated local budget; no distributed guarantee.

    A successful dispatch claim may be acted on only once by its winning caller.
    Host authorization and provider-side terminal evidence are separate duties.
    """

    def __init__(self, path):
        self.path = str(Path(path))
        with self._transaction() as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if tables or version:
                if tables != TABLES or version not in (1, 2):
                    raise ValueError('Unknown admission database schema')
                # v1 databases keep exactly their v1 semantics; v2 adds only the
                # declared per-profile fairness policy. Unknown versions fail visibly.
                expected = LEGACY_VERSION if version == 1 else VERSION
                recorded = db.execute("SELECT value FROM metadata WHERE key='version'").fetchone()
                if recorded is None or recorded[0] != expected:
                    raise ValueError('Unknown admission database version')
                columns = {row[1] for row in db.execute('PRAGMA table_info(profiles)')}
                if columns != (LEGACY_PROFILE_COLUMNS if version == 1 else PROFILE_COLUMNS):
                    raise ValueError('Unknown admission database schema')
                self.contract = expected
            else:
                db.execute('CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
                db.execute('CREATE TABLE profiles (profile_id TEXT PRIMARY KEY, profile_sha256 TEXT NOT NULL, '
                           'environment TEXT NOT NULL, capacity INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 1024), '
                           'fairness_policy TEXT NOT NULL)')
                db.execute('CREATE TABLE requests (request_id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, '
                           'intent_sha256 TEXT NOT NULL, request_json TEXT NOT NULL, record_json TEXT NOT NULL, '
                           'slots TEXT NOT NULL, deadline_us INTEGER NOT NULL, '
                           "state TEXT NOT NULL CHECK(state IN ('reserved','deferred','dispatching','unknown',"
                           "'rejected','expired','cancelled','completed','failed')), reasons TEXT NOT NULL, "
                           'attempt_id TEXT, cancellation_requested INTEGER NOT NULL DEFAULT 0, '
                           'receipt_ref TEXT, finished_us INTEGER)')
                db.execute('CREATE INDEX requests_profile ON requests(profile_id, state)')
                db.execute('CREATE TABLE events (event_id INTEGER PRIMARY KEY, request_id TEXT NOT NULL, '
                           'at_us INTEGER NOT NULL, state TEXT NOT NULL, detail TEXT NOT NULL)')
                db.execute('INSERT INTO metadata VALUES (?, ?)', ('version', VERSION))
                db.execute('PRAGMA user_version=2')
                self.contract = VERSION

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            yield db
        finally:
            db.close()

    @contextmanager
    def _transaction(self, as_of=None, timed=False):
        with self._connection() as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                if timed:
                    now = _micros(stamp(as_of) if as_of is not None else datetime.now(timezone.utc))
                    previous = db.execute("SELECT value FROM metadata WHERE key='clock_us'").fetchone()
                    if previous is not None and now < int(previous[0]):
                        raise ValueError('Admission clock cannot move backwards')
                    db.execute("INSERT OR REPLACE INTO metadata VALUES ('clock_us', ?)", (str(now),))
                    self._expire(db, now)
                    yield db, now
                else:
                    yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    @staticmethod
    def _row(db, request_id):
        row = db.execute('SELECT * FROM requests WHERE request_id=?', (request_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown request ID')
        return row

    @staticmethod
    def _held(db, profile_id):
        return db.execute("SELECT COALESCE(SUM(slots), 0) FROM requests WHERE profile_id=? "
                          "AND state IN ('reserved','dispatching','unknown')", (profile_id,)).fetchone()[0]

    def _view(self, row):
        record = json.loads(row['record_json'])
        return dict(schema_version=self.contract, origin='synthetic_experiment', request_id=row['request_id'],
                    profile_id=row['profile_id'], profile_sha256=record['profile_sha256'],
                    record_id=record['record_id'], state=row['state'], slots=int(row['slots']),
                    deadline_at=_iso(row['deadline_us']), reasons=json.loads(row['reasons']),
                    attempt_id=row['attempt_id'], cancellation_requested=bool(row['cancellation_requested']),
                    terminal_receipt_ref=row['receipt_ref'], terminal_receipt_recorded=row['receipt_ref'] is not None,
                    finished_at=None if row['finished_us'] is None else _iso(row['finished_us']),
                    deadline_met=None if row['finished_us'] is None else row['finished_us'] < row['deadline_us'],
                    capacity_reserved=row['state'] in HELD, dispatch_intent_recorded=row['attempt_id'] is not None,
                    authorizes_execution=False, queued=False, task_verified=False)

    def _transition(self, db, request_id, state, now, reasons=(), **updates):
        fields = {'state': state, 'reasons': _json(list(reasons)), **updates}
        db.execute('UPDATE requests SET ' + ', '.join(key + '=?' for key in fields) + ' WHERE request_id=?',
                   (*fields.values(), request_id))
        db.execute('INSERT INTO events(request_id, at_us, state, detail) VALUES (?, ?, ?, ?)',
                   (request_id, now, state, _json({'reasons': list(reasons), **updates})))
        return self._view(self._row(db, request_id))

    def _expire(self, db, now):
        rows = db.execute("SELECT request_id, state FROM requests WHERE deadline_us<=? "
                          "AND state IN ('reserved','deferred','dispatching')", (now,)).fetchall()
        for row in rows:
            state = 'unknown' if row['state'] == 'dispatching' else 'expired'
            self._transition(db, row['request_id'], state, now, ['deadline_elapsed'])

    def configure(self, profile_id, profile_sha256, environment, capacity, *, fairness_policy=None,
                  as_of=None):
        if (not _text(profile_id) or not _text(environment) or not isinstance(profile_sha256, str)
                or not re.fullmatch(r'[0-9a-f]{64}', profile_sha256)
                or type(capacity) is not int or not 1 <= capacity <= 1024):
            raise ValueError('Invalid local budget configuration')
        if fairness_policy not in (None, 'none', FAIRNESS_POLICY):
            raise ValueError('Unknown fairness policy declaration')
        if fairness_policy not in (None, 'none') and self.contract == LEGACY_VERSION:
            raise ValueError('Fairness policy requires the v2 admission contract')
        with self._transaction(as_of, timed=True) as (db, now):
            old = db.execute('SELECT * FROM profiles WHERE profile_id=?', (profile_id,)).fetchone()
            if self.contract == LEGACY_VERSION:
                binding = (profile_id, profile_sha256, environment, capacity)
                if old is not None and tuple(old) == binding:
                    return {**dict(old), 'fairness_policy': 'none', 'authorizes_execution': False}
                if self._held(db, profile_id):
                    raise ValueError('Cannot reconfigure a profile with held capacity')
                db.execute('INSERT OR REPLACE INTO profiles VALUES (?, ?, ?, ?)', binding)
                return dict(profile_id=profile_id, profile_sha256=profile_sha256, environment=environment,
                            capacity=capacity, fairness_policy='none', authorizes_execution=False)
            policy = 'none' if fairness_policy is None else fairness_policy
            binding = (profile_id, profile_sha256, environment, capacity, policy)
            if old is not None and tuple(old) == binding:
                return {**dict(old), 'authorizes_execution': False}
            if self._held(db, profile_id):
                raise ValueError('Cannot reconfigure a profile with held capacity')
            db.execute('INSERT OR REPLACE INTO profiles VALUES (?, ?, ?, ?, ?)', binding)
            return dict(profile_id=profile_id, profile_sha256=profile_sha256, environment=environment,
                        capacity=capacity, fairness_policy=policy, authorizes_execution=False)

    @staticmethod
    def _proposal(request, record, proposal):
        binding = dict(request_id=request.request_id, subject_sha256=request.subject_sha256,
                       selected_profile=record.profile_id, selected_profile_sha256=record.profile_sha256,
                       record_id=record.record_id, status='selected', origin='synthetic_experiment')
        flags = ('authorizes_execution', 'profile_executed', 'capacity_reserved', 'queued')
        if (not isinstance(proposal, dict) or any(proposal.get(k) != v for k, v in binding.items())
                or any(proposal.get(k) is not False for k in flags)):
            raise ValueError('Invalid selected proposal binding or authority')
        return binding

    @staticmethod
    def _screen(db, request, record, deadline_us, now):
        profile = db.execute('SELECT * FROM profiles WHERE profile_id=?', (record.profile_id,)).fetchone()
        if profile is None:
            return ['profile_not_configured']
        if (profile['profile_sha256'] != record.profile_sha256 or profile['environment'] != record.environment):
            return ['profile_binding_mismatch']
        remaining_ms = (deadline_us - now) // 1000
        if remaining_ms <= 0:
            return ['deadline_not_evidenced']
        current = request.model_copy(update={'deadline_ms': remaining_ms})
        reasons = qualification_reasons(record, current, EPOCH + timedelta(microseconds=now))
        if _micros(stamp(record.expires_at)) < deadline_us:
            reasons.append('qualification_expires_before_deadline')
        if request.requested_concurrency > profile['capacity']:
            reasons.append('request_exceeds_budget')
        # The full dedicated budget envelope prevents arrivals/departures from
        # moving a held task into an unevidenced concurrency/input-size regime.
        points = {point.concurrency: point for point in record.load_points}
        for occupancy in range(1, profile['capacity'] + 1):
            point = points.get(occupancy)
            if point is None:
                reasons.append('load_not_evidenced')
            elif request.input_size > point.input_size_max:
                reasons.append('input_exceeds_evidence')
            elif point.response_p95_ms > remaining_ms:
                reasons.append('deadline_not_evidenced')
        return sorted(set(reasons))

    def reserve(self, request, record, proposal, *, as_of=None):
        request, record = TaskRequest.model_validate(request), CapabilityRecord.model_validate(record)
        binding = self._proposal(request, record, proposal)
        intent = hashlib.sha256(_json([request.model_dump(), record.model_dump(), binding]).encode()).hexdigest()
        with self._transaction(as_of, timed=True) as (db, now):
            old = db.execute('SELECT * FROM requests WHERE request_id=?', (request.request_id,)).fetchone()
            if old is not None:
                if old['intent_sha256'] != intent:
                    raise ValueError('Request ID already binds a different intent')
                if old['state'] != 'deferred':
                    return self._view(old)
                deadline = old['deadline_us']
            else:
                try:
                    deadline = _micros(EPOCH + timedelta(microseconds=now, milliseconds=request.deadline_ms))
                except (OverflowError, ValueError) as exc:
                    raise ValueError('Deadline outside supported clock range') from exc
                db.execute('INSERT INTO requests(request_id, profile_id, intent_sha256, request_json, '
                           'record_json, slots, deadline_us, state, reasons) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                           (request.request_id, record.profile_id, intent, _json(request.model_dump()),
                            _json(record.model_dump()), str(request.requested_concurrency), deadline, 'deferred', '[]'))
            reasons = self._screen(db, request, record, deadline, now)
            if reasons:
                return self._transition(db, request.request_id, 'rejected', now, reasons)
            profile = db.execute('SELECT * FROM profiles WHERE profile_id=?', (record.profile_id,)).fetchone()
            capacity = profile['capacity']
            held = self._held(db, record.profile_id)
            if held + request.requested_concurrency > capacity:
                return self._transition(db, request.request_id, 'deferred', now, ['local_budget_full'])
            if self.contract != LEGACY_VERSION and profile['fairness_policy'] == FAIRNESS_POLICY:
                # Declared wide-request floor with bounded yielding
                # (sdavl.admission-fairness/v2.1): while a request's own deferral count is
                # below the declared patience, a fitting request is admitted only if it
                # leaves enough free capacity for the widest other waiting request to still
                # fit. Aged requests no longer yield; the floor defers, never enqueues,
                # preempts or reorders equal-width requests.
                deferrals = db.execute(
                    "SELECT COUNT(*) FROM events WHERE request_id=? AND state='deferred'",
                    (request.request_id,)).fetchone()[0]
                if deferrals < FAIRNESS_PATIENCE:
                    widest = db.execute(
                        "SELECT MAX(CAST(slots AS INTEGER)) FROM requests "
                        "WHERE profile_id=? AND state='deferred' AND request_id!=?",
                        (record.profile_id, request.request_id)).fetchone()[0]
                    if (widest is not None and widest > request.requested_concurrency
                            and held + request.requested_concurrency + widest > capacity):
                        return self._transition(db, request.request_id, 'deferred', now,
                                                [FAIRNESS_DEFERRED])
            return self._transition(db, request.request_id, 'reserved', now)

    def begin_dispatch(self, request_id, *, as_of=None):
        with self._transaction(as_of, timed=True) as (db, now):
            row = self._row(db, request_id)
            if row['state'] != 'reserved':
                return {'claimed': False, 'attempt_id': None, 'admission': self._view(row), 'authorizes_execution': False}
            request = TaskRequest.model_validate(json.loads(row['request_json']))
            record = CapabilityRecord.model_validate(json.loads(row['record_json']))
            reasons = self._screen(db, request, record, row['deadline_us'], now)
            if reasons:
                admission = self._transition(db, request_id, 'rejected', now, reasons)
                return {'claimed': False, 'attempt_id': None, 'admission': admission, 'authorizes_execution': False}
            attempt_id = str(uuid.uuid4())
            admission = self._transition(db, request_id, 'dispatching', now, attempt_id=attempt_id)
            return {'claimed': True, 'attempt_id': attempt_id, 'admission': admission, 'authorizes_execution': False}

    def cancel(self, request_id, *, as_of=None):
        with self._transaction(as_of, timed=True) as (db, now):
            row = self._row(db, request_id)
            if row['state'] in ('reserved', 'deferred'):
                return self._transition(db, request_id, 'cancelled', now, cancellation_requested=1)
            if row['state'] in ('dispatching', 'unknown') and not row['cancellation_requested']:
                return self._transition(db, request_id, row['state'], now,
                                        json.loads(row['reasons']), cancellation_requested=1)
            return self._view(row)

    def recover(self, *, as_of=None):
        with self._transaction(as_of, timed=True) as (db, now):
            return {'requests': [self._view(row) for row in db.execute('SELECT * FROM requests ORDER BY request_id')],
                    'authorizes_execution': False}

    def finish(self, request_id, attempt_id, outcome, receipt_ref, *, as_of=None):
        if outcome not in ('completed', 'failed') or not _text(attempt_id) or not _text(receipt_ref):
            raise ValueError('Exact attempt and terminal receipt required')
        with self._transaction(as_of, timed=True) as (db, now):
            row = self._row(db, request_id)
            if row['attempt_id'] != attempt_id:
                raise ValueError('Terminal receipt attempt mismatch')
            if row['state'] in ('completed', 'failed'):
                if row['state'] == outcome and row['receipt_ref'] == receipt_ref:
                    return self._view(row)
                raise ValueError('Conflicting terminal receipt')
            if row['state'] not in ('dispatching', 'unknown'):
                raise ValueError('Terminal receipt requires a dispatch intent')
            return self._transition(db, request_id, outcome, now, receipt_ref=receipt_ref, finished_us=now)

    def get(self, request_id):
        with self._connection() as db:
            return self._view(self._row(db, request_id))

    def snapshot(self, profile_id):
        with self._connection() as db:
            db.execute('BEGIN')
            profile = db.execute('SELECT * FROM profiles WHERE profile_id=?', (profile_id,)).fetchone()
            if profile is None:
                raise ValueError('Unknown profile')
            held = self._held(db, profile_id)
            policy = ('none' if self.contract == LEGACY_VERSION
                      else profile['fairness_policy'])
            return dict(profile_id=profile_id, capacity=profile['capacity'], held_slots=held,
                        available_slots=profile['capacity'] - held, fairness_policy=policy,
                        authorizes_execution=False,
                        requests=[self._view(row) for row in db.execute(
                            'SELECT * FROM requests WHERE profile_id=? ORDER BY request_id', (profile_id,))])

    def events(self, request_id):
        with self._connection() as db:
            self._row(db, request_id)
            return [dict(event_id=row['event_id'], request_id=request_id, at=_iso(row['at_us']),
                         state=row['state'], detail=json.loads(row['detail']), authorizes_execution=False)
                    for row in db.execute('SELECT * FROM events WHERE request_id=? ORDER BY event_id', (request_id,))]
