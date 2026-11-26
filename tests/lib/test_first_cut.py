"""U3 first cut: truthful candidates, real-AV preview, creator acceptance.

Candidate/status logic uses the offline integration Production fixture (fake
native bytes, probe seam patched). Composition behavior uses tiny real lavfi
clips through the actual VideoCompose FFmpeg path.
"""
from __future__ import annotations

import copy
import shutil
import subprocess
from pathlib import Path

import pytest

from lib import production_draft as draft
from lib.production_execution import ProductionGovernanceError, record_rejection, record_selection, reconcile_attempt
from lib.shot_contract import file_sha256
from tests.integration.test_first_pass_workflow import attestation, production, read  # noqa: F401
from tools.base_tool import ToolResult
from tools.video.video_compose import VideoCompose

REAL_RUN = subprocess.run  # captured before the offline fixture patches the module
REAL_WHICH = shutil.which

needs_ff = pytest.mark.skipif(not (shutil.which('ffmpeg') and shutil.which('ffprobe')),
                              reason='ffmpeg/ffprobe unavailable')


@pytest.fixture
def p(production, monkeypatch):
    real = draft._probe

    def probe(path):
        if Path(path).read_bytes().startswith(b'SYNTHETIC'):
            return {'duration_seconds': 8.0, 'video_codec': 'h264', 'audio_codec': 'aac',
                    'has_audio': True, 'width': 1280, 'height': 720}
        return real(path)
    monkeypatch.setattr(draft, '_probe', probe)
    return production


def rows(p):
    return {row['shot_id']: row for row in draft.first_cut_candidates(p.root)}


def lavfi(path, color, freq, seconds=1.0, *, filters=()):
    path.parent.mkdir(parents=True, exist_ok=True)
    picture = ','.join((f'color=c={color}:s=160x90:r=30:d={seconds}', *filters))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', picture,
                    '-f', 'lavfi', '-i', f'sine=frequency={freq}:sample_rate=48000:duration={seconds}',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(path)], check=True)
    return path


def fake_compose(inputs):
    return ToolResult(success=False, error='synthetic render failure')


@needs_ff
def test_opening_excerpt_replays_exact_later_source_through_delivery(p, monkeypatch):
    p.generate('entry')
    entry = draft.first_cut_candidates(p.root)[0]
    monkeypatch.setattr(subprocess, 'run', REAL_RUN)
    monkeypatch.setattr(shutil, 'which', REAL_WHICH)
    sources = [lavfi(p.root / f'assets/video/{name}.mp4', color, frequency)
               for name, color, frequency in [('entry', 'red', 440), ('reveal', 'blue', 660)]]
    candidates = [{**entry, 'shot_id': path.stem, 'duration_seconds': 1.0,
                   'output': {'path': str(path.relative_to(p.root)), 'sha256': file_sha256(path)}}
                  for path in sources]
    monkeypatch.setattr(draft, 'first_cut_candidates', lambda _: copy.deepcopy(candidates))
    spec = {'shot_id': 'reveal', 'end_seconds': 0.4}
    result = draft.deliver_standalone(p.root, opening_excerpt=spec)
    assert result['cut_status'] == 'complete'
    assert result['currency'] == {'status': 'current', 'reasons': []}
    assert result['technical']['duration_seconds'] == pytest.approx(2.4, abs=0.04)
    prefix, middle, reveal = result['clips']
    assert [item['shot_id'] for item in result['clips']] == ['reveal', 'entry', 'reveal']
    assert prefix['output'] == reveal['output'] != middle['output']
    assert prefix['source_end_seconds'] == prefix['master_end'] == 0.4
    assert reveal['master_start'] == 1.4 and not draft._source_span(reveal)
    assert draft.latest_first_cut(p.root)['opening_excerpt'] == spec
    assert draft.deliver_standalone(p.root, opening_excerpt=spec)['first_cut'] == result['first_cut']
    for end in (1, 0, True, float('nan'), 0.9999):
        with pytest.raises(ValueError, match='shorter prefix'):
            draft.deliver_standalone(p.root, opening_excerpt={**spec, 'end_seconds': end})
    candidates[1]['duration_seconds'] = 0.3
    assert 'candidate_bindings_changed' in draft.first_cut_media_status(p.root, result['first_cut'])['reasons']
    candidates[1]['duration_seconds'] = 1.0
    plain = draft.deliver_standalone(p.root)
    assert plain['first_cut'] != result['first_cut'] and len(plain['clips']) == 2


@needs_ff
def test_later_reveal_uses_only_the_remainder_and_keeps_its_title_card(p, monkeypatch):
    p.generate('entry')
    entry = draft.first_cut_candidates(p.root)[0]
    monkeypatch.setattr(subprocess, 'run', REAL_RUN)
    monkeypatch.setattr(shutil, 'which', REAL_WHICH)
    middle = lavfi(p.root / 'assets/video/entry.mp4', 'red', 440)
    source = lavfi(p.root / 'assets/video/interior.mp4', 'blue', 660, filters=(
        "drawbox=c=lime:t=fill:enable='gte(t,0.4)'",
        "drawbox=c=yellow:t=fill:enable='gte(t,0.7)'",
    ))
    candidates = [{**entry, 'shot_id': path.stem, 'duration_seconds': 1.0,
                   'output': {'path': str(path.relative_to(p.root)), 'sha256': file_sha256(path)}}
                  for path in (middle, source)]
    monkeypatch.setattr(draft, 'first_cut_candidates', lambda _: copy.deepcopy(candidates))
    captured = []

    def compose(inputs):
        captured.append(inputs['edit_decisions'])
        return VideoCompose().execute(inputs)

    spec = {'shot_id': 'interior', 'end_seconds': 0.4004, 'reveal_start_seconds': 0.7004}
    cards = [{'before_shot_id': 'interior', 'text': 'The reveal', 'duration_seconds': 0.2}]
    result = draft.deliver_standalone(p.root, opening_excerpt=spec, title_cards=cards, compose=compose)
    assert result['cut_status'] == 'complete'
    assert result['currency'] == result['annotation_currency'] == {'status': 'current', 'reasons': []}
    assert result['technical']['duration_seconds'] == pytest.approx(1.9, abs=0.04)
    assert result['audio'] == 'native_source' and result['technical']['has_audio']
    assert captured[0]['metadata']['preserve_source_audio'] is True
    assert [(cut['id'], cut['in_seconds'], round(cut['out_seconds'], 3)) for cut in captured[0]['cuts']] == [
        ('placement-1', 0, 0.4), ('entry', 0, 1), ('title-interior', 0, 0.2), ('interior', 0.7, 1)]
    assert captured[0]['cuts'][0]['source'] == captured[0]['cuts'][3]['source'] == str(source)
    prefix, intermediate, reveal = result['clips']
    assert prefix['output'] == reveal['output'] == candidates[1]['output']
    assert prefix['output']['sha256'] == file_sha256(source)
    assert draft._source_span(prefix) == {'source_end_seconds': 0.4}
    assert draft._source_span(reveal) == {'source_start_seconds': 0.7, 'source_end_seconds': 1.0}
    card, = result['title_cards']
    assert prefix['master_start'] == 0
    assert prefix['master_end'] == intermediate['master_start'] == 0.4
    assert intermediate['master_end'] == card['master_start'] == 1.4
    assert card['master_end'] == reveal['master_start'] == 1.6
    assert reveal['master_end'] == 1.9
    assert draft.latest_first_cut(p.root)['opening_excerpt'] == {**spec, 'end_seconds': 0.4,
                                                                 'reveal_start_seconds': 0.7}
    intent = read(Path(result['export_path']).with_name('compose-intent.json'))
    assert intent['clips'][0]['output'] == intent['clips'][2]['output'] == candidates[1]['output']
    assert draft._source_span(intent['clips'][0]) == draft._source_span(prefix)
    assert draft._source_span(intent['clips'][2]) == draft._source_span(reveal)

    def pixel(at):
        frame = REAL_RUN(['ffmpeg', '-v', 'error', '-ss', str(at), '-i', result['export_path'],
                          '-frames:v', '1', '-vf', 'crop=2:2:0:0', '-pix_fmt', 'rgb24',
                          '-f', 'rawvideo', 'pipe:1'], capture_output=True, check=True).stdout
        return tuple(1 if channel > 128 else 0 for channel in frame[:3])

    assert [pixel(at) for at in (0.15, 0.85, 1.5, 1.75)] == [
        (0, 0, 1), (1, 0, 0), (0, 0, 0), (1, 1, 0)]
    replay = draft.deliver_standalone(p.root, opening_excerpt=spec, compose=compose)
    assert replay['first_cut'] == result['first_cut'] and replay['operation_id'] == result['operation_id']
    assert replay['export'] == result['export']
    with pytest.raises(ValueError, match='different clips'):
        draft.deliver_standalone(p.root, opening_excerpt={**spec, 'reveal_start_seconds': 0.8},
                                 operation_id=result['operation_id'], compose=compose)
    for start in (None, True, '0.7', float('nan'), float('inf'), -float('inf'), 0.39, 1, 0.9999):
        with pytest.raises(ValueError, match='reveal_start_seconds'):
            draft.deliver_standalone(p.root, opening_excerpt={**spec, 'reveal_start_seconds': start}, compose=compose)
    with pytest.raises(ValueError, match='retain visible footage'):
        draft.deliver_standalone(p.root, opening_excerpt={**spec, 'reveal_start_seconds': 0.99}, compose=compose)
    with pytest.raises(ValueError, match='requires shot_id and end_seconds'):
        draft.deliver_standalone(p.root, opening_excerpt={'shot_id': 'interior', 'reveal_start_seconds': 0.7},
                                 compose=compose)
    with pytest.raises(ValueError, match='shorter prefix'):
        draft.deliver_standalone(p.root, opening_excerpt={**spec, 'shot_id': 'missing'}, compose=compose)
    assert len(captured) == len(draft._cut_records(p.root)) == 1


@needs_ff
def test_cutaway_splits_one_source_without_extra_source_time(p, monkeypatch):
    p.generate('entry')
    entry = draft.first_cut_candidates(p.root)[0]
    monkeypatch.setattr(subprocess, 'run', REAL_RUN)
    monkeypatch.setattr(shutil, 'which', REAL_WHICH)
    sources = [lavfi(p.root / f'assets/video/{name}.mp4', color, freq)
               for name, color, freq in [('curb', 'red', 440), ('insert', 'blue', 660), ('table', 'green', 880)]]
    candidates = [{**entry, 'shot_id': path.stem, 'duration_seconds': 1.0,
                   'output': {'path': str(path.relative_to(p.root)), 'sha256': file_sha256(path)}}
                  for path in sources]
    monkeypatch.setattr(draft, 'first_cut_candidates', lambda _: copy.deepcopy(candidates))
    compose = VideoCompose().execute
    captured = []

    def observe(inputs):
        captured.extend(inputs['edit_decisions']['cuts'])
        return compose(inputs)

    edits = {'opening_excerpt': {'shot_id': 'curb', 'end_seconds': 0.3},
             'cutaway': {'shot_id': 'table', 'insert_shot_id': 'insert', 'at_seconds': 0.4}}
    cut = draft.deliver_standalone(p.root, compose=observe, **edits)
    assert cut['cut_status'] == 'complete'
    assert cut['currency'] == {'status': 'current', 'reasons': []}
    assert cut['technical']['duration_seconds'] == pytest.approx(3.3, abs=0.05)
    clips = cut['clips']
    assert [c['shot_id'] for c in clips] == ['curb', 'curb', 'table', 'insert', 'table']
    assert clips[2]['output'] == clips[4]['output']
    assert clips[2]['source_end_seconds'] == clips[4]['source_start_seconds'] == 0.4
    assert [(c['in_seconds'], round(c['out_seconds'], 3)) for c in captured] == [
        (0, 0.3), (0, 1), (0, 0.4), (0, 1), (0.4, 1)]
    assert draft.deliver_standalone(p.root, compose=observe, **edits)['first_cut'] == cut['first_cut']
    with pytest.raises(ValueError, match='split inside'):
        draft.deliver_standalone(p.root, cutaway={**edits['cutaway'], 'at_seconds': 1})
    for at in (0.001, 0.990):
        with pytest.raises(ValueError, match='visible footage'):
            draft.deliver_standalone(p.root, cutaway={**edits['cutaway'], 'at_seconds': at})


def test_parallel_standalone_delivery_reuses_one_retained_operation(p, monkeypatch):
    import contextlib
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from lib import production_execution as execution
    p.generate('entry')  # Existing offline original receipt fixture.
    entered, waiting, release = (threading.Event() for _ in range(3))
    calls = []
    real_lock = execution._lock

    @contextlib.contextmanager
    def observed_lock(root):
        if threading.current_thread().name.endswith('_1'):
            waiting.set()
        with real_lock(root):
            yield

    def compose(inputs):
        calls.append(inputs)
        entered.set()
        assert release.wait(10), 'test did not release composition'
        Path(inputs['output_path']).write_bytes(b'SYNTHETIC composed original')
        return ToolResult(success=True)

    monkeypatch.setattr(execution, '_lock', observed_lock)
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix='standalone-race') as pool:
        first = pool.submit(draft.deliver_standalone, p.root, compose=compose)
        try:
            assert entered.wait(10)
            second = pool.submit(draft.deliver_standalone, p.root, compose=compose)
            assert waiting.wait(10)
            assert not second.done()
        finally:
            release.set()
        results = [future.result(timeout=10) for future in (first, second)]
    assert results[0]['first_cut'] == results[1]['first_cut']
    assert results[0]['operation_id'] == results[1]['operation_id']
    assert len(calls) == len(draft._cut_records(p.root)) == 1


def test_reselect_matching_export_copies_bytes_into_new_current_cut(p, monkeypatch):
    p.generate('entry')
    original_rows = draft.first_cut_candidates(p.root)
    monkeypatch.setattr(subprocess, 'run', REAL_RUN)
    monkeypatch.setattr(shutil, 'which', REAL_WHICH)
    source = lavfi(p.root / 'assets/video/reuse-source.mp4', 'red', 440)
    original_rows[0].update(output={'path': str(source.relative_to(p.root)), 'sha256': file_sha256(source)},
                            duration_seconds=1.0)
    current = copy.deepcopy(original_rows)
    calls = []
    original_compose = VideoCompose._compose

    def compose(self, inputs):
        calls.append(inputs)
        return original_compose(self, inputs)

    monkeypatch.setattr(VideoCompose, '_compose', compose)
    monkeypatch.setattr(draft, 'first_cut_candidates', lambda _: copy.deepcopy(current))
    first = draft.deliver_standalone(p.root)
    record_path = p.root / first['first_cut']['path']
    frozen_record = record_path.read_bytes()
    alternate = lavfi(p.root / 'assets/video/alternate.mp4', 'blue', 660)
    current[0]['output'] = {'path': str(alternate.relative_to(p.root)), 'sha256': file_sha256(alternate)}
    second = draft.deliver_standalone(p.root, reuse_matching_export=True)
    assert len(calls) == 2 and first['export'] != second['export']
    current[:] = copy.deepcopy(original_rows)
    third = draft.deliver_standalone(p.root, reuse_matching_export=True)
    assert len(calls) == 2  # B → C → B needs no second B encode.
    assert third['export']['sha256'] == first['export']['sha256']
    assert third['export']['path'] != first['export']['path']
    assert third['currency'] == {'status': 'current', 'reasons': []}
    assert draft.latest_first_cut(p.root)['sequence'] == 3
    assert record_path.read_bytes() == frozen_record
    assert draft.deliver_standalone(p.root, reuse_matching_export=True)['first_cut'] == third['first_cut']
    assert len(calls) == 2
    def changed_compose(self, inputs):
        calls.append(inputs)
        return original_compose(self, {**inputs, 'crf': 28})
    monkeypatch.setattr(VideoCompose, '_compose', changed_compose)
    changed = draft.deliver_standalone(p.root, reuse_matching_export=True)
    assert len(calls) == 3 and changed['export'] != third['export']
    # Current source hashing remains mandatory even after a matching old export.
    (p.root / original_rows[0]['output']['path']).write_bytes(b'SYNTHETIC changed source')
    with pytest.raises(ValueError, match='candidate bytes changed'):
        draft.deliver_standalone(p.root, reuse_matching_export=True)


def test_matching_export_never_reuses_changed_export_or_current_provenance(p, monkeypatch):
    p.generate('entry')
    calls = []

    def compose(inputs):
        calls.append(inputs)
        Path(inputs['output_path']).write_bytes(b'SYNTHETIC render ' + str(len(calls)).encode())
        return ToolResult(success=True)

    first = draft.deliver_standalone(p.root, compose=compose)
    (p.root / first['export']['path']).write_bytes(b'SYNTHETIC tampered export')
    second = draft.deliver_standalone(p.root, compose=compose, reuse_matching_export=True)
    assert len(calls) == 2 and second['export']['sha256'] != first['export']['sha256']
    def revoked(*args, **kwargs):
        raise ValueError('SYNTHETIC current authority changed')
    monkeypatch.setattr(draft, '_candidate_provenance', revoked)
    third = draft.deliver_standalone(p.root, compose=compose, reuse_matching_export=True)
    assert third['export'] is None and third['missing']
    assert len(calls) == 2


def test_matching_export_declines_same_name_changed_profile_and_injected_composer(p, monkeypatch):
    from dataclasses import replace
    from lib import media_profiles
    p.generate('entry')
    candidates = draft.first_cut_candidates(p.root)
    monkeypatch.setattr(subprocess, 'run', REAL_RUN)
    monkeypatch.setattr(shutil, 'which', REAL_WHICH)
    source = lavfi(p.root / 'assets/video/profile-source.mp4', 'red', 440)
    candidates[0].update(output={'path': str(source.relative_to(p.root)), 'sha256': file_sha256(source)},
                         duration_seconds=1.0)
    monkeypatch.setattr(draft, 'first_cut_candidates', lambda _: copy.deepcopy(candidates))
    calls, original = [], VideoCompose._compose
    def observed(self, inputs):
        calls.append(inputs)
        return original(self, inputs)
    monkeypatch.setattr(VideoCompose, '_compose', observed)
    first = draft.deliver_standalone(p.root, export_profile='tiktok_720p')
    assert first['export'] is not None
    profile = media_profiles.get_profile('tiktok_720p')
    monkeypatch.setitem(media_profiles.ALL_PROFILES, profile.name, replace(profile, crf=profile.crf + 1))
    second = draft.deliver_standalone(p.root, export_profile='tiktok_720p', reuse_matching_export=True)
    assert second['export'] is not None and len(calls) == 2
    injected = []
    def compose(inputs):
        injected.append(inputs)
        return VideoCompose().execute(inputs)
    third = draft.deliver_standalone(p.root, export_profile='tiktok_720p',
                                     reuse_matching_export=True, compose=compose)
    assert third['export'] is not None and len(injected) == 1 and len(calls) == 3
    cards = [{'before_shot_id': 'entry', 'text': 'SYNTHETIC title', 'duration_seconds': 0.2}]
    with_card = draft.deliver_standalone(p.root, export_profile='tiktok_720p', title_cards=cards)
    assert with_card['export'] is not None
    draft.deliver_standalone(p.root, export_profile='tiktok_720p', title_cards=[], reuse_matching_export=True)
    before = len(calls)
    reselected = draft.deliver_standalone(p.root, export_profile='tiktok_720p',
                                         title_cards=cards, reuse_matching_export=True)
    assert reselected['export'] is not None and len(calls) == before + 1


def test_failed_predicate_candidate_is_disclosed_never_strict(p):
    result = p.generate('entry')
    aid = result.data['production_attempt_id']
    output = {'path': result.artifacts[0], 'sha256': file_sha256(result.artifacts[0])}
    review = attestation(output['sha256'], ['possession'])
    review.update(status='fail', predicates=[{'name': 'possession', 'status': 'fail', 'evidence': 'duplicate bill'}])
    record_rejection(p.root, aid, review)
    entry = rows(p)['entry']
    assert entry['status'] == 'candidate' and entry['attempt_id'] == aid and entry['review'] == 'fail'
    assert entry['strict_selected'] is False and entry['findings'][0]['name'] == 'possession'
    assert rows(p)['interior'] == {'shot_id': 'interior', 'status': 'missing', 'reason': 'upstream_blocked',
                                   'detail': {'upstream_shot_id': 'entry', 'why': 'failed'}}
    frame = p.root / 'assets/images/x.png'
    frame.write_bytes(b'x')
    with pytest.raises(ProductionGovernanceError):
        record_selection(p.root, 'entry', {'attempt_id': aid, 'output': output,
            'outgoing_frame': {'path': str(frame), 'sha256': file_sha256(frame)}, 'review': review})
    cut = draft.compose_first_cut(p.root, compose=fake_compose)
    assert cut['status'] == 'render_failed' and cut['render_error'] == 'synthetic render failure'
    assert cut['clips'][0]['findings'][0]['name'] == 'possession' and cut['export'] is None
    assert (p.root / cut['render_log']['path']).is_file()
    assert not (p.root / 'selected_attempts.json').exists()


def test_unreviewed_candidate_stays_unknown_and_later_pending_keeps_candidate(p):
    p.generate('entry')
    assert rows(p)['entry']['review'] == 'unknown'
    assert rows(p)['interior']['detail']['why'] == 'unreviewed'
    assert rows(p)['payoff']['detail'] == {'upstream_shot_id': 'interior', 'why': 'missing'}


def test_pending_and_failed_originals_report_exact_reasons_without_repair(p):
    p.transport.timeout_next = True
    p.transport.fail_next = True  # The retained original actually failed, without native media.
    original = p.generate('entry')
    aid = original.data['production_attempt_id']
    assert rows(p)['entry'] == {'shot_id': 'entry', 'status': 'missing', 'reason': 'original_pending',
                                'detail': {'status': 'uncertain'}}
    request = read(p.root / 'production_attempts' / aid / 'request.json')
    failed = copy.deepcopy(original)
    failed.error = 'Synthetic authoritative original native failure'
    failed.data['conditioning_receipt'].update(submission_evidence='verified_native_call', dispatch_status='failed')
    failed.data['dispatch_status'] = 'failed'
    reconcile_attempt(p.root, aid, failed, request_sha256=request['request_sha256'])
    assert rows(p)['entry']['reason'] == 'attempt_failed'
    cut = draft.compose_first_cut(p.root, compose=fake_compose)
    assert cut['status'] == 'incomplete' and cut['export'] is None and cut['clips'] == []
    assert [m['reason'] for m in cut['missing']] == ['attempt_failed', 'upstream_blocked', 'upstream_blocked']
    assert len(p.transport.native_requests) == 1
    assert not list(p.root.glob('checkpoint_assets*')) and not list(p.root.glob('checkpoint_compose*'))


def test_missing_disposition_refresh_preserves_current_media_and_immutable_cut(p):
    from lib import production_execution as execution
    p.select('entry', p.generate('entry'))
    p.bind_upstream('interior')
    p.transport.timeout_next = True
    p.transport.fail_next = True
    failed = p.generate('interior')

    def compose(inputs):
        Path(inputs['output_path']).write_bytes(b'SYNTHETIC retained partial export')
        return ToolResult(success=True)

    cut = draft.compose_first_cut(p.root, compose=compose)
    before = {path: path.read_bytes() for path in p.root.rglob('*') if path.is_file()}
    assert draft.first_cut_missing_status(p.root, cut) == {
        'status': 'current', 'reasons': [], 'missing': cut['missing']}
    aid = failed.data['production_attempt_id']
    request = read(p.root / 'production_attempts' / aid / 'request.json')
    execution.resume_original_attempt(p.root, aid, request_sha256=request['request_sha256'])
    current = draft.first_cut_missing_status(p.root, cut)
    assert current['status'] == 'stale' and current['reasons'] == ['missing_disposition_changed']
    assert current['missing'][0]['reason'] == 'attempt_failed'
    assert draft.first_cut_status(p.root, cut)['reasons'] == ['missing_disposition_changed']
    assert draft.first_cut_media_status(p.root, cut) == {'status': 'current', 'reasons': []}
    for path, data in before.items():
        assert path.read_bytes() == data
    assert len(draft._cut_records(p.root)) == 1


def test_first_cut_api_has_no_external_audio_writer(p):
    p.generate('entry')
    before = {path: path.read_bytes() for path in p.root.rglob('*') if path.is_file()}
    with pytest.raises(TypeError, match='audio_path'):
        draft.compose_first_cut(p.root, audio_path=p.root / 'music.wav', compose=fake_compose)
    assert not (p.root / 'production_first_cuts').exists()
    assert {path: path.read_bytes() for path in p.root.rglob('*') if path.is_file()} == before
    assert len(p.transport.native_requests) == 1


@needs_ff
def test_real_av_preview_intervals_order_native_audio_and_guard(tmp_path):
    a = lavfi(tmp_path / 'a.mp4', 'red', 440, 1.0)
    b = lavfi(tmp_path / 'b.mp4', 'blue', 880, 1.5)
    music = tmp_path / 'music.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                    '-t', '3', str(music)], check=True)
    edit = {'version': '1.0', 'render_runtime': 'ffmpeg', 'metadata': {'preserve_source_audio': True,
            'compose_target': {'width': 160, 'height': 90, 'fit': 'pad'}},
            'cuts': [{'id': 'a', 'source': str(a), 'in_seconds': 0, 'out_seconds': 1.0},
                     {'id': 'b', 'source': str(b), 'in_seconds': 0, 'out_seconds': 1.5}]}
    out = tmp_path / 'out.mp4'
    for operation in ('compose', 'render'):
        guarded = VideoCompose().execute({'operation': operation, 'edit_decisions': edit,
                                          'output_path': str(out), 'audio_path': str(music)})
        assert not guarded.success and 'preserve_source_audio' in guarded.error and not out.exists()
    assert VideoCompose().execute({'operation': 'compose', 'edit_decisions': edit, 'output_path': str(out)}).success
    tech = draft._probe(out)
    assert tech['has_audio'] and abs(tech['duration_seconds'] - 2.5) < 0.1
    assert (tech['width'], tech['height']) == (160, 90)

    def sample(t):
        pixel = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', str(out), '-frames:v', '1',
                                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1x1', '-'],
                               capture_output=True, check=True).stdout
        level = subprocess.run(['ffmpeg', '-ss', str(t), '-t', '0.3', '-i', str(out), '-af', 'volumedetect',
                                '-f', 'null', '-'], capture_output=True, text=True).stderr
        return pixel, float(level.split('mean_volume:')[1].split('dB')[0])
    (red, red_db), (blue, blue_db) = sample(0.4), sample(1.8)
    assert red[0] > 150 and red[2] < 100 and blue[2] > 150 and blue[0] < 100
    assert red_db > -40 and blue_db > -40  # native sine survives, not silence


@needs_ff
def test_compose_first_cut_versions_acceptance_and_staleness(p, monkeypatch):
    # No generation here: restore real local FFmpeg for tiny lavfi fixtures.
    monkeypatch.setattr(subprocess, 'run', REAL_RUN)
    clips = {sid: lavfi(p.root / f'assets/video/{sid}-real.mp4', color, freq, 1.0)
             for sid, color, freq in [('entry', 'red', 440), ('interior', 'green', 660)]}

    def fake_rows(root):
        out = [{'shot_id': sid, 'status': 'candidate', 'attempt_id': 'att-' + sid,
                'output': {'path': str(path.relative_to(p.root)), 'sha256': file_sha256(path)},
                'duration_seconds': 1.0, 'strict_selected': False, 'review': 'unknown', 'findings': []}
               for sid, path in clips.items()]
        return out + [{'shot_id': 'payoff', 'status': 'missing', 'reason': 'no_attempt', 'detail': {}}]
    monkeypatch.setattr(draft, 'first_cut_candidates', fake_rows)
    first = draft.compose_first_cut(p.root)
    assert first['status'] == 'partial' and first['missing'][0]['reason'] == 'no_attempt'
    assert first['export']['path'] == 'renders/first_cut/v001/first_cut.mp4' and first['technical']['has_audio']
    assert [(c['master_start'], c['master_end']) for c in first['clips']] == [(0.0, 1.0), (1.0, 2.0)]
    assert first['audio'] == 'native_source'
    evidence = p.root / 'artifacts/creator-ok.txt'
    evidence.write_text('creator watched v001')
    cut = {'path': first['path'], 'sha256': first['sha256']}
    acceptance = draft.record_first_cut_acceptance(p.root, cut, accepted_by='creator',
        evidence={'path': str(evidence), 'sha256': file_sha256(evidence)})
    stored = read(Path(acceptance['path']))
    assert stored['not_certification'] is True and stored['export'] == first['export']
    assert stored['status_at_acceptance'] == 'partial'
    assert draft.first_cut_acceptance_status(p.root, acceptance) == {'status': 'current', 'reasons': []}
    original = clips['entry'].read_bytes()
    clips['entry'].write_bytes(original + b'\0')
    assert 'source_changed:entry' in draft.first_cut_acceptance_status(p.root, acceptance)['reasons']
    clips['entry'].write_bytes(original)
    second = draft.compose_first_cut(p.root)
    assert second['export']['path'] == 'renders/first_cut/v002/first_cut.mp4'
    assert file_sha256(p.root / first['export']['path']) == first['export']['sha256']
    assert draft.first_cut_acceptance_status(p.root, acceptance)['reasons'] == ['superseded']
    assert draft.latest_first_cut(p.root)['sequence'] == 2
    exported = p.root / second['export']['path']
    exported.write_bytes(b'tampered')
    later = {'path': second['path'], 'sha256': second['sha256']}
    assert 'export_changed' in draft.first_cut_status(p.root, later)['reasons']
    with pytest.raises(ValueError, match='current first-cut'):
        draft.record_first_cut_acceptance(p.root, later, accepted_by='creator',
            evidence={'path': str(evidence), 'sha256': file_sha256(evidence)})


def silent(path, color, seconds=1.0):
    path.parent.mkdir(parents=True, exist_ok=True)
    REAL_RUN(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c={color}:s=160x90:r=30:d={seconds}',
              '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(path)], check=True)
    return path


@needs_ff
@pytest.mark.parametrize('with_dialogue', [False, True])
def test_silent_coverage_completes_with_or_without_contract_dialogue(p, monkeypatch, with_dialogue):
    """Dialogue coverage does not add an audio stream completion gate."""
    from lib import production_execution as execution
    monkeypatch.setattr(subprocess, 'run', REAL_RUN)
    contract = copy.deepcopy(execution.load_shot_contract(p.root))
    for shot in contract['shots']:
        if not with_dialogue:
            shot['dialogue'] = []
    if with_dialogue:
        assert any(shot.get('dialogue') for shot in contract['shots'])
    monkeypatch.setattr(execution, 'load_shot_contract', lambda root: contract)
    clips = {shot['id']: silent(p.root / f"assets/video/{shot['id']}-silent.mp4", 'gray')
             for shot in contract['shots']}
    monkeypatch.setattr(draft, 'first_cut_candidates', lambda root: [
        {'shot_id': sid, 'status': 'candidate', 'attempt_id': 'att-' + sid,
         'output': {'path': str(path.relative_to(p.root)), 'sha256': file_sha256(path)},
         'duration_seconds': 1.0, 'strict_selected': False, 'review': 'unknown', 'findings': []}
        for sid, path in clips.items()])
    cut = draft.compose_first_cut(p.root)
    assert cut['export'] is not None
    assert 'audio_required' not in cut and 'audio_missing' not in cut
    assert cut['status'] == 'complete' and cut['audio'] == 'native_source'
    assert isinstance(cut['technical']['has_audio'], bool)
    reference = {'path': cut['path'], 'sha256': cut['sha256']}
    assert draft.first_cut_status(p.root, reference) == {'status': 'current', 'reasons': []}


@pytest.mark.parametrize('status', ['prepared', 'submitted', 'consumed_awaiting_original_receipt', 'completed'])
def test_nonterminal_mcp_states_are_pending_not_failed(p, monkeypatch, status):
    from lib import production_execution as execution
    monkeypatch.setattr(execution, '_attempts', lambda root: [
        {'attempt_id': 'mcp-1', 'provider': 'openart_mcp', 'shot_id': 'entry',
         'story_revision': 'courier-story-1', 'scope_attempt_index': 0}])
    monkeypatch.setattr(execution, 'load_attempt_result', lambda root, aid: {'status': status})
    assert rows(p)['entry']['reason'] == 'original_pending'
    assert rows(p)['entry']['detail'] == {'status': status}


def test_terminal_mcp_failure_is_attempt_failed(p, monkeypatch):
    from lib import production_execution as execution
    monkeypatch.setattr(execution, '_attempts', lambda root: [
        {'attempt_id': 'mcp-1', 'provider': 'openart_mcp', 'shot_id': 'entry', 'story_revision': 'courier-story-1'}])
    monkeypatch.setattr(execution, 'load_attempt_result', lambda root, aid: {'status': 'failed'})
    assert rows(p)['entry']['reason'] == 'attempt_failed'


def test_mcp_attempts_order_by_retained_creation_chronology(tmp_path):
    import os
    for aid, when in [('zzz-old', 1_000), ('aaa-new', 2_000)]:
        path = tmp_path / 'openart_mcp' / 'attempts' / aid / 'evidence.json'
        path.parent.mkdir(parents=True)
        path.write_text('{}')
        os.utime(path, ns=(when * 10**9, when * 10**9))
    own = [{'attempt_id': a, 'provider': 'openart_mcp'} for a in ('zzz-old', 'aaa-new')]
    newest = sorted(own, key=lambda a: draft._attempt_order(tmp_path, a), reverse=True)
    assert [a['attempt_id'] for a in newest] == ['aaa-new', 'zzz-old']


def test_selected_pass_discloses_current_cosmetic_findings_once(p):
    _select_entry_with_cosmetic(p)
    entry = rows(p)['entry']
    assert entry['strict_selected'] is True and entry['review'] == 'pass'
    assert [f['name'] for f in entry['findings']] == ['lighting_polish']
    assert entry['findings'][0]['severity'] == 'cosmetic'


def _select_entry_with_cosmetic(p, *, prior_rejection=True):
    from lib.shot_contract import UPSTREAM_PREDICATES, selection_digest
    result = p.generate('entry')
    aid = result.data['production_attempt_id']
    output = {'path': result.artifacts[0], 'sha256': file_sha256(result.artifacts[0])}
    if prior_rejection:
        old = attestation(output['sha256'], ['possession'])
        old.update(status='fail', predicates=[{'name': 'possession', 'status': 'fail', 'evidence': 'old defect'}])
        record_rejection(p.root, aid, old)
    frame = p.root / 'assets/images/entry-frame.png'
    frame.write_bytes(b'frame')
    selection = {'attempt_id': aid, 'output': output,
                 'outgoing_frame': {'path': str(frame), 'sha256': file_sha256(frame)}}
    review = attestation(selection_digest(selection), UPSTREAM_PREDICATES)
    review['predicates'].append({'name': 'lighting_polish', 'status': 'fail', 'severity': 'cosmetic',
                                 'evidence': 'slightly warm grade'})
    selection['review'] = review
    record_selection(p.root, 'entry', selection)
    return selection


def test_accepted_cut_with_selected_cosmetic_findings_stays_current(p, monkeypatch):
    _select_entry_with_cosmetic(p)
    monkeypatch.setattr(subprocess, 'run', REAL_RUN)

    def compose(inputs):  # real playable bytes at the requested export path
        lavfi(Path(inputs['output_path']), 'blue', 440, 1.0)
        return ToolResult(success=True)
    cut = draft.compose_first_cut(p.root, compose=compose)
    assert [f['name'] for f in cut['clips'][0]['findings']] == ['lighting_polish']
    binding = {'path': cut['path'], 'sha256': cut['sha256']}
    assert draft.first_cut_status(p.root, binding) == {'status': 'current', 'reasons': []}
    evidence = p.root / 'artifacts/creator-ok.txt'
    evidence.write_text('creator watched')
    acceptance = draft.record_first_cut_acceptance(p.root, binding, accepted_by='creator',
        evidence={'path': str(evidence), 'sha256': file_sha256(evidence)})
    assert draft.first_cut_acceptance_status(p.root, acceptance) == {'status': 'current', 'reasons': []}


def _patch_selected_review(p, monkeypatch, mutate):
    from lib import production_execution as execution
    real = execution.load_selected_attempts

    def load(root):
        selected = copy.deepcopy(real(root))
        mutate(selected['entry']['review'])
        return selected
    monkeypatch.setattr(execution, 'load_selected_attempts', load)


@pytest.mark.parametrize('field,value', [('story_revision', 'courier-story-0'), ('subject_sha256', '0' * 64)])
def test_stale_selected_review_is_not_strict_and_blocks_downstream(p, monkeypatch, field, value):
    _select_entry_with_cosmetic(p, prior_rejection=False)
    assert rows(p)['interior']['reason'] == 'no_attempt'
    _patch_selected_review(p, monkeypatch, lambda review: review.update({field: value}))
    entry, interior = rows(p)['entry'], rows(p)['interior']
    assert entry['status'] == 'candidate' and entry['strict_selected'] is False and entry['review'] == 'unknown'
    assert entry['findings'] == []
    assert interior['reason'] == 'upstream_blocked' and interior['detail']['upstream_shot_id'] == 'entry'


@pytest.mark.parametrize('bound', [True, False])
def test_provisional_unknown_audio_review_stays_honest(p, monkeypatch, bound):
    _select_entry_with_cosmetic(p, prior_rejection=False)

    def provisional(review):
        review.update(status='provisional', draft_policy_sha256='0' * 64)  # schema-required binding
        for item in review['predicates']:
            if item['name'] == 'speaker_source':
                item['status'] = 'unknown'
    _patch_selected_review(p, monkeypatch, provisional)
    monkeypatch.setattr(draft, 'provisional_audio_review', lambda review, root: bound)
    entry, interior = rows(p)['entry'], rows(p)['interior']
    assert entry['strict_selected'] is False and entry['review'] == 'provisional'
    assert {f['name']: f['status'] for f in entry['findings']}['speaker_source'] == 'unknown'
    if bound:
        assert interior['reason'] == 'no_attempt'
    else:
        assert interior['detail'] == {'upstream_shot_id': 'entry', 'why': 'unreviewed'}


def test_changed_selected_output_is_unplayable_and_blocks_downstream(p):
    selection = _select_entry_with_cosmetic(p, prior_rejection=False)
    assert rows(p)['interior']['reason'] == 'no_attempt'
    source = Path(selection['output']['path'])
    source = source if source.is_absolute() else p.root / source
    source.write_bytes(source.read_bytes() + b'changed')
    entry, interior = rows(p)['entry'], rows(p)['interior']
    assert entry['status'] == 'missing' and entry['reason'] == 'unplayable'
    assert interior['reason'] == 'upstream_blocked'
    assert interior['detail'] == {'upstream_shot_id': 'entry', 'why': 'missing'}
