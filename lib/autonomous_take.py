"""One separately claimed, producer-reviewed OpenArt take for a future opted-in run.

The grant exists only during the original synchronous call. A retained claim is
a debit, never a dispatch token. Collection always uses the normal MCP journal.
"""
from contextvars import ContextVar
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import unicodedata

from lib import production_autonomy as policy, production_execution as execution
from lib import openart_mcp_jobs as jobs, production_request as request

_active = ContextVar('supplemental_take', default=None)
# Canonical JSON digest of the pinned December 17 standing record, independent
# of indentation in the retained project copy.
_STANDING = 'c2b6e6dcf04ff01518e31c94e4c43a32d21c298af8ba8eeedb7e20206574bba0'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _terms(root, sid):
    active, sha, _ = policy.require_active_policy(root, shot_id=sid)
    basis = active.get('activation_basis', {})
    require(
        active['policy_id'].startswith('autonomous-')
        and basis.get('kind') == 'standing_run'
        and basis.get('identity_id') == 'thisaccountisawarcrime',
        'Not an autonomous standing run',
    )
    setup = policy._bound_document(root, basis['standing_setup'], 'setup')
    auth = policy._bound_document(root, setup['authorization'], 'authorization')
    require(auth.get('supplemental_take_v1') is True, 'Run did not opt in to supplemental takes')
    record = policy._bound_document(root, auth['standing_record'], 'standing record')
    require(policy.digest(record) == _STANDING, 'Wrong standing authority')
    settings = policy._bound_document(root, auth['settings'], 'settings')
    limit = settings['fix_allowance']
    require(
        type(limit) is int and 0 < limit <= 100 and settings['included_only'] is True,
        'Invalid supplemental allowance',
    )
    return sha, limit


def _price(frozen, evidence, original_id):
    body = frozen['native']['body']
    params = {
        k: v for k, v in body['params'].items() if k not in ('prompt', 'startFrame', 'endFrame')
    }
    (quote,) = evidence['quotes']
    require(
        quote.get('shot') == evidence['shot'] == frozen['authority']['shot_id']
        and quote.get('original_attempt_id') == original_id,
        'Quote for another shot or original',
    )
    (item,) = quote['items']
    amount = item['totalCredits']
    age = (
        datetime.now(timezone.utc) - datetime.fromisoformat(evidence['observed_at'])
    ).total_seconds()
    require(
        0 <= age <= 300
        and evidence['included_only'] is True
        and evidence['uid_sha256'] == frozen['authority']['account_uid_sha256']
        and evidence['project_id'] == body['projectId']
        and quote['currency'] == 'credits'
        and item['affordable'] is True
        and item['mediaType'] == 'video'
        and type(item['quantity']) is int
        and item['quantity'] == 1
        and item['mode'] == body['mode'] == 'image2video'
        and item['model'] == body['model'] == 'minimax-h3-swift'
        and params['resolution'] == '768p'
        and params['generateAudio'] is True
        and params['videoCount'] == 1
        and policy.digest(params) == policy.digest(item['config'])
        and type(amount) is int
        and type(quote['balance']) is int
        and 0 < amount <= quote['balance'],
        'Need a fresh matching included account and exact affordable quote',
    )
    return amount


def _normalized(value):
    require(isinstance(value, str), 'Expected text')
    text = ' '.join(unicodedata.normalize('NFKC', value).split())
    visible = ''.join(
        c
        for c in text
        if unicodedata.category(c) not in ('Cc', 'Cf') and c not in ('\u034f', '\ufe0e', '\ufe0f')
    )
    return ' '.join(visible.casefold().split())


def failures(root, evidence, original):
    edit = evidence['edit_first']
    require(isinstance(edit, dict), 'Structured edit evidence required')
    if set(edit) == {'not_editable_reason'}:
        require(
            _normalized(edit['not_editable_reason']), 'Explain why editing cannot fix the break'
        )
    else:
        require(
            set(edit) == {'path', 'sha256', 'why_failed'} and _normalized(edit['why_failed']),
            'Record the staged edit and why it failed',
        )
        path = root / edit['path']
        require(
            path.resolve() == path
            and path.is_relative_to(root)
            and path.is_file()
            and execution.file_sha256(path) == edit['sha256']
            and edit['sha256'] != original['output']['sha256'],
            'Invalid staged edit',
        )
    reviewers, identifiers = set(), set()
    for review in evidence['reviews']:
        name = _normalized(review['reviewer'])
        identifier = _normalized(review.get('model_id') or review.get('agent_id', ''))
        timestamp = datetime.fromisoformat(review.get('timestamp', ''))
        require(
            name
            and identifier
            and timestamp.tzinfo is not None
            and review['status'] == 'fail'
            and review['attempt_id'] == original['attempt_id']
            and review['subject_sha256'] == original['output']['sha256']
            and _normalized(review['story_break']),
            'A failing story review must bind the collected original',
        )
        reviewers.add(name)
        identifiers.add(identifier)
    require(min(len(reviewers), len(identifiers)) >= 2, 'Two independent failing reviews required')


def _path(root, sid):
    path = root / 'autonomous_takes' / (policy.digest(sid) + '.json')
    require(path.resolve() == path, 'Unsafe supplemental path')
    return path


def permits(root, sid, provider, *, inputs=None, previous=None):
    grant = _active.get()
    if not grant or (Path(root).resolve(), sid, provider) != (
        grant['root'],
        grant['shot'],
        'openart_mcp',
    ):
        return False
    if previous is not None and [r['attempt_id'] for r in previous] != [grant['original']]:
        return False
    if (
        inputs is not None
        and execution.planned_request_digest(inputs, project_dir=root) != grant['request']
    ):
        return False
    return True


def _name(claim):
    # Refreshing live pricing must not create another prepared connector job.
    if 'claim_sha256' not in claim:
        return 'take-' + policy.digest(claim)[:32]
    value = dict(claim)
    checksum = value.pop('claim_sha256')
    require(checksum == policy.digest(value), 'Changed supplemental evidence')
    value.pop('credits')
    value['evidence'] = {
        k: v for k, v in value['evidence'].items() if k not in ('quotes', 'observed_at')
    }
    return 'take-' + policy.digest(value)[:32]


def _claimed(root, path):
    aid = execution._read(path)['attempt_id']
    if not jobs._path(root, aid).exists() or jobs._load(root, aid)['begin_envelope'] is None:
        return f'Supplemental take already claimed, no begin recorded for {aid}. Hold for human review. Never resubmit.'
    return f'Supplemental take already claimed. Reconcile {aid}, never resubmit.'


def require_unclaimed(root, sid):
    path = _path(root, sid)
    if path.exists():
        raise ValueError(_claimed(root, path))


def _reserve(root, sid, original_id, evidence, *, commit=False):
    with execution._lock(root):
        sha, limit = _terms(root, sid)
        path = _path(root, sid)
        require_unclaimed(root, sid)
        aid = 'mcp-' + policy.digest([sha, sid, original_id])[:32]
        rows = [r for r in execution._attempts(root) if r['media_kind'] == 'motion']
        own = [r for r in rows if r['shot_id'] == sid and r['attempt_id'] != aid]
        require(
            len(own) == 1
            and own[0]['provider'] == 'openart_mcp'
            and own[0]['attempt_id'] == original_id,
            'Expected one exact MCP original',
        )
        original = execution.load_attempt_result(root, original_id)
        require(original['status'] == 'generated', 'Reconcile the original, never resubmit')
        failures(root, evidence, original)
        frozen = jobs.frozen_request(root, original_id)
        require(frozen['authority']['billing']['policy_sha256'] == sha, 'Foreign original policy')
        path.parent.mkdir(exist_ok=True)
        spent = 0
        debits = {}
        for prior in path.parent.glob('*.json'):
            if prior.name.endswith('.review.json'):
                continue
            claim = execution._read(prior)
            require(
                prior == _path(root, claim['shot'])
                and claim['policy_sha256'] == sha
                and type(claim['credits']) is int
                and claim['credits'] > 0
                and claim['credits'] == claim['evidence']['quotes'][0]['items'][0]['totalCredits'],
                'Unverifiable supplemental debit',
            )
            debits[claim['attempt_id']] = _name(claim)
            spent += claim['credits']
        for row in rows:
            stem = Path(row['submitted_inputs']['output_path']).stem
            if row['status'] == 'prepared' and row['attempt_id'] not in debits:
                continue
            if stem.startswith('take-'):
                require(
                    debits.get(row['attempt_id']) == stem, 'Missing or changed supplemental debit'
                )
        prepared = next((row for row in rows if row['attempt_id'] == aid), None)
        if prepared:
            require(
                prepared['status'] == 'prepared'
                and prepared['shot_id'] == sid
                and jobs._load(root, aid)['begin_envelope'] is None,
                'Reconcile existing supplemental job',
            )
        amount = _price(frozen, evidence, original_id)
        require(spent + amount <= limit, 'Outside remaining fix allowance')
        claim = dict(
            shot=sid,
            policy_sha256=sha,
            original=original_id,
            original_sha256=original['output']['sha256'],
            credits=amount,
            evidence=evidence,
            attempt_id=aid,
        )
        claim['claim_sha256'] = policy.digest(claim)
        if prepared:
            require(
                Path(prepared['submitted_inputs']['output_path']).stem == _name(claim),
                'Refresh only the quote and observation time for the prepared take',
            )
        if commit:
            require(prepared, 'Missing prepared take')
            execution._write_new(path, claim)
        return claim, frozen, limit - spent - amount, prepared


def _prepare(root, sid, claim, frozen):
    inputs = deepcopy(frozen['generation_inputs'])
    compiled = execution._read(
        execution._artifact_path(
            root, 'compiled_request-' + inputs['compiled_request_id'] + '.json'
        )
    )
    name = _name(claim)
    inputs['governance'].pop('scope_id', None)
    inputs.update(
        output_path=str(root / 'assets/video' / (name + '.mp4')),
        compiled_request_id=name,
        preparation_review_id=name,
    )
    profile, native = policy._prepare_mcp_policy_native(
        root, policy.require_active_policy(root)[0], sid, inputs
    )
    require(
        policy.digest(native['body']) == policy.digest(frozen['native']['body']),
        'Original route or frames changed',
    )
    review = claim['evidence']['preparation_review']
    require(review['status'] == 'pass', 'Review the exact motion preparation')
    request.prepare_compiled_request(
        inputs,
        native,
        profile,
        coverage=compiled['coverage'],
        timing=compiled['timing'],
        review=review,
        persist=True,
        require_passing_review=True,
    )
    return inputs


def begin(project_dir, original_id, evidence):
    root = Path(project_dir).resolve()
    sid = evidence['shot']
    claim, frozen, _, prepared = _reserve(root, sid, original_id, deepcopy(evidence))
    inputs = _prepare(root, sid, claim, frozen)
    token = _active.set(
        dict(
            root=root,
            shot=sid,
            original=original_id,
            request=execution.planned_request_digest(inputs, project_dir=root),
        )
    )
    try:
        aid = claim['attempt_id']
        if not prepared:
            scope = policy.derive_scope(
                root, inputs, provider='openart_mcp', reuse_undispatched=True
            )
            inputs['governance']['scope_id'] = scope['id']
            jobs.prepare(
                root,
                attempt_id=aid,
                generation_inputs=inputs,
                authority_fn=execution.prepare_openart_mcp_handoff,
            )
        retained = jobs.frozen_request(root, aid)
        authority = execution.prepare_openart_mcp_handoff(
            retained['generation_inputs'], attempt_id=aid
        )
        require(
            policy.digest(authority) == policy.digest(retained['authority']),
            'Changed prepared authority',
        )
        _, _, left, _ = _reserve(root, sid, original_id, claim['evidence'], commit=True)
        try:
            envelope = jobs.begin(root, aid, authority_fn=execution.prepare_openart_mcp_handoff)
        except Exception as exc:
            raise ValueError(_claimed(root, _path(root, sid))) from exc
    finally:
        _active.reset(token)
    action = execution._recoverable_original_action(root, aid)
    require(
        action and envelope['arguments'] == frozen['native']['body'],
        'Reconcile retained supplemental original',
    )
    return dict(
        status='host_action', action=action, host_envelope=envelope, remaining_fix_allowance=left
    )


def review(project_dir, observation):
    root = Path(project_dir).resolve()
    sid = observation['shot']
    with execution._lock(root):
        sha, _ = _terms(root, sid)
        path = _path(root, sid)
        claim = execution._read(path)
        require(claim['policy_sha256'] == sha, 'Wrong supplemental policy')
        result = execution.load_attempt_result(root, claim['attempt_id'])
        require(
            result['status'] == 'generated'
            and observation['attempt_id'] == claim['attempt_id']
            and observation['subject_sha256'] == result['output']['sha256']
            and observation['reviewer'].strip()
            and observation['evidence'].strip()
            and observation['status'] in ('pass', 'fail'),
            'Review the exact collected take',
        )
        execution._write_new(path.with_suffix('.review.json'), observation)
    return dict(
        status='reviewed' if observation['status'] == 'pass' else 'hold',
        attempt_id=claim['attempt_id'],
        shot=sid,
    )


def selection(root, sid, attempts):
    """Keep the original until an exact passing supplemental review exists."""
    path = _path(root, sid)
    if not path.exists():
        for row in attempts:
            inputs = row.get('submitted_inputs', {})
            name = inputs.get('compiled_request_id', '')
            require(
                not (
                    isinstance(name, str)
                    and name.startswith('take-')
                    and row.get('status') != 'prepared'
                    and len(name) == 37
                    and inputs.get('preparation_review_id') == name
                    and Path(inputs['output_path']).stem == name
                ),
                'Missing supplemental claim',
            )
        return None
    claim = execution._read(path)
    aid = claim['attempt_id']
    by_id = {row['attempt_id']: row for row in attempts}
    require(claim['shot'] == sid and claim['original'] in by_id, 'Missing original')
    reviewed = path.with_suffix('.review.json')
    if not reviewed.exists():
        return claim['original'], None
    verdict = execution._read(reviewed)
    if verdict['status'] != 'pass':
        return claim['original'], None
    row = by_id[aid]
    require(
        row['scope_snapshot']['derived_from_policy']['policy_sha256'] == claim['policy_sha256']
        and Path(row['submitted_inputs']['output_path']).stem == _name(claim),
        'Changed supplemental evidence',
    )
    output = execution.load_attempt_result(root, aid)
    require(
        output['status'] == 'generated'
        and verdict['shot'] == sid
        and verdict['reviewer'].strip()
        and verdict['evidence'].strip()
        and verdict['attempt_id'] == aid
        and verdict['subject_sha256'] == output['output']['sha256'],
        'Stale supplemental review',
    )
    original = execution.load_attempt_result(root, claim['original'])
    require(
        original['status'] == 'generated'
        and original['output']['sha256'] == claim['original_sha256'],
        'Stale superseded original',
    )
    failures(root, claim['evidence'], original)
    return aid, dict(
        status='superseded',
        attempt_id=claim['original'],
        output=original['output'],
        reviews=claim['evidence']['reviews'],
        edit_first=claim['evidence']['edit_first'],
        supplemental_review=verdict,
        quoted_credits=claim['credits'],
    )
