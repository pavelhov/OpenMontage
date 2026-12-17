"""Offline connector journals, immutable scope proofs and composition."""
import pytest
from pathlib import Path
from lib import autonomous_take as take, production_execution as ex, production_autonomy as pa
from lib import production_draft as draft
from tests.lib.test_first_cut_historical_mcp import (
    mcp_two,
    lifecycle,
    media_path,
    real_av_clip,
    collect_fixture,
)


@pytest.fixture
def pair(monkeypatch, request):
    from tests.lib import test_production_autonomy as setup

    install = setup.install_existing

    def two(root, policy, **kwargs):
        policy['caps']['max_attempts_per_shot'] = 2
        return install(root, policy, **kwargs)

    monkeypatch.setattr(setup, 'install_existing', two)
    root, policy, _, _, jobs = request.getfixturevalue('mcp_two')
    return root, jobs


def evidence(root, sid):
    original = ex.load_attempt_result(root, 'original-' + sid)
    review = ex._read(root / ('artifacts/preparation_review-original-' + sid + '.json'))
    review.pop('review_id')
    review.pop('subject_sha256')
    return dict(
        shot=sid,
        edit_first=dict(not_editable_reason='The contact is missing from all frames.'),
        preparation_review=review,
        quotes=[dict(items=[dict(totalCredits=60)])],
        reviews=[
            dict(
                reviewer=r,
                model_id='model-' + r,
                timestamp='2026-12-17T12:00:00Z',
                status='fail',
                story_break='missing contact',
                attempt_id=original['attempt_id'],
                subject_sha256=original['output']['sha256'],
            )
            for r in ('one', 'two')
        ],
    )


def fixture_terms(root, monkeypatch):
    # Replace only the Studio identity binding and live H3 quote for the
    # engine's text-to-video fixture. All journal and dispatch gates run.
    monkeypatch.setattr(take, '_terms', lambda r, s: (pa.require_active_policy(r)[1], 100))
    monkeypatch.setattr(
        take, '_price', lambda f, e, aid: e['quotes'][0]['items'][0]['totalCredits']
    )


def test_supplemental_lifecycle(pair, monkeypatch, tmp_path):
    root, jobs = pair
    with pytest.raises(ValueError, match='Not an autonomous'):
        take.begin(root, 'original-entry', dict(shot='entry'))
    fixture_terms(root, monkeypatch)
    with pytest.raises(ValueError, match='Reconcile'):
        take.begin(root, 'original-entry', dict(shot='entry'))
    for sid in ['entry', 'other']:
        collect_fixture(
            root,
            jobs,
            'original-' + sid,
            real_av_clip(tmp_path / (sid + '.mp4'), seconds=2),
            monkeypatch,
        )
    original_cut = draft.compose_first_cut(root)
    assert original_cut['clips'][0]['attempt_id'] == 'original-entry'
    ev = evidence(root, 'entry')
    with pytest.raises(ValueError, match='Two independent'):
        take.begin(root, 'original-entry', dict(ev, reviews=ev['reviews'][:1]))
    with pytest.raises(ValueError, match='Review the exact motion'):
        take.begin(root, 'original-entry', dict(ev, preparation_review={'status': 'fail'}))
    result = take.begin(root, 'original-entry', ev)
    aid = result['action']['subject']
    assert result['remaining_fix_allowance'] == 40 and result['host_envelope']
    assert pa.root_attempt_counts(root, pa.require_active_policy(root)[0])['total'] == 3
    with pytest.raises(ValueError, match='already claimed'):
        take.begin(root, 'original-entry', ev)
    with pytest.raises(ValueError, match='remaining fix allowance'):
        take.begin(root, 'original-other', evidence(root, 'other'))
    ex.complete_action(
        root,
        result['action'],
        outcome={'result': {'historyId': 'unique-second', 'status': 'PENDING'}},
    )
    collect_fixture(
        root, jobs, aid, real_av_clip(tmp_path / 'retake.mp4', seconds=2, freq=660), monkeypatch
    )
    assert draft.first_cut_candidates(root)[0]['attempt_id'] == 'original-entry'
    verdict = dict(
        shot='entry',
        reviewer='editor',
        status='pass',
        evidence='Fitting visible.',
        attempt_id=aid,
        subject_sha256=ex.load_attempt_result(root, aid)['output']['sha256'],
    )
    with pytest.raises(ValueError, match='exact collected'):
        take.review(root, dict(verdict, subject_sha256='0' * 64))
    take.review(root, verdict)
    cut = draft.compose_first_cut(root)
    assert cut['sequence'] > original_cut['sequence']
    assert cut['clips'][0]['attempt_id'] == aid
    retired = draft.disclosure_clip_map(cut)[0]['superseded']
    assert retired['attempt_id'] == 'original-entry' and retired['reviews'] == ev['reviews']
    assert Path(retired['output']['path']).is_file()
    take._path(root, 'entry').unlink()
    with pytest.raises(ValueError, match='Missing supplemental claim'):
        draft.first_cut_candidates(root)
    with pytest.raises(ValueError, match='Missing or changed supplemental debit'):
        take.begin(root, 'original-other', evidence(root, 'other'))


def test_interrupted_claim_is_consumed(pair, monkeypatch, tmp_path):
    root, jobs = pair
    fixture_terms(root, monkeypatch)
    collect_fixture(
        root, jobs, 'original-entry', real_av_clip(tmp_path / 'a.mp4', seconds=2), monkeypatch
    )
    ev = evidence(root, 'entry')
    begin = jobs.begin
    monkeypatch.setattr(
        jobs, 'begin', lambda *a, **kw: (_ for _ in ()).throw(RuntimeError('interrupted'))
    )
    with pytest.raises(ValueError, match='no begin recorded'):
        take.begin(root, 'original-entry', ev)
    with pytest.raises(ValueError, match='already claimed'):
        take.begin(root, 'original-entry', ev)

    claim = ex._read(take._path(root, 'entry'))
    with pytest.raises(ex.ProductionGovernanceError, match='one original'):
        begin(root, claim['attempt_id'], authority_fn=ex.prepare_openart_mcp_handoff)


def test_stale_after_prepare_no_debit(pair, monkeypatch, tmp_path):
    root, jobs = pair
    fixture_terms(root, monkeypatch)
    collect_fixture(
        root, jobs, 'original-entry', real_av_clip(tmp_path / 'a.mp4', seconds=2), monkeypatch
    )
    ev = evidence(root, 'entry')

    def price(f, e, aid):
        if len(ex._attempts(root)) > 2 and not e.get('observed_at'):
            raise ValueError('stale quote')
        return 60

    monkeypatch.setattr(take, '_price', price)
    with pytest.raises(ValueError, match='stale quote'):
        take.begin(root, 'original-entry', ev)
    assert not take._path(root, 'entry').exists()
    result = take.begin(root, 'original-entry', dict(ev, observed_at='refreshed'))
    assert result['remaining_fix_allowance'] == 40 and len(ex._attempts(root)) == 3


def test_structured_edit_and_independence(tmp_path):
    original = dict(attempt_id='a', output=dict(sha256='a' * 64))
    row = dict(
        reviewer='One',
        model_id='m1',
        timestamp='2026-12-17T10:00:00Z',
        status='fail',
        story_break='wrong object',
        attempt_id='a',
        subject_sha256='a' * 64,
    )
    second = dict(row, reviewer='Two', model_id='m2')
    ev = dict(edit_first='bare', reviews=[row, second])
    with pytest.raises(ValueError, match='Structured'):
        take.failures(tmp_path, ev, original)
    path = tmp_path / 'edit'
    path.write_text('local fixture')
    ev['edit_first'] = dict(
        path='edit', sha256=ex.file_sha256(path), why_failed='wrong object remains'
    )
    take.failures(tmp_path, ev, original)
    for change in [
        dict(reviewer='Ｏn\u200be'),
        dict(model_id=' M1 '),
        dict(model_id=''),
        dict(timestamp=''),
    ]:
        with pytest.raises(ValueError):
            take.failures(tmp_path, dict(ev, reviews=[row, dict(second, **change)]), original)
    path.write_text('changed')
    with pytest.raises(ValueError, match='Invalid staged'):
        take.failures(tmp_path, ev, original)


@pytest.mark.parametrize('shot,aid', [('another', 'a'), ('entry', 'another')])
def test_foreign_quote(shot, aid):
    frozen = dict(native=dict(body=dict(params={})), authority=dict(shot_id='entry'))
    with pytest.raises(ValueError, match='another shot or original'):
        take._price(
            frozen, dict(shot='entry', quotes=[dict(shot=shot, original_attempt_id=aid)]), 'a'
        )
