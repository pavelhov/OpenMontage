"""Real local retiming, pitch preservation and independent provenance replay."""
import copy
import json
import shutil
import subprocess
from array import array
from dataclasses import asdict
from pathlib import Path

import pytest

from lib.production_provenance import _aac_sha256
from lib.production_trim_validation import _validate_retimed_cut
from lib.shot_contract import file_sha256
from tools.video.video_trimmer import VideoTrimmer
from tests.lib.test_production_provenance import production  # noqa: F401
from tests.lib.test_trimmed_derivative import trimmed, reseal, sample_record, save  # noqa: F401

pytestmark = pytest.mark.skipif(not (shutil.which('ffmpeg') and shutil.which('ffprobe')),
                                reason='ffmpeg/ffprobe unavailable')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def binding(path):
    return {'path': str(path), 'sha256': file_sha256(path)}


@pytest.fixture(params=[True, False], ids=['native-audio', 'silent-source'])
def retimed(tmp_path, request):
    source, output = tmp_path / 'source.mp4', tmp_path / 'retimed.mp4'
    command = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=30:d=3']
    if request.param:
        command += ['-f', 'lavfi', '-i', 'aevalsrc=sin(2*PI*if(lt(t\\,2)\\,440\\,880)*t):s=48000:d=3']
    subprocess.run([*command, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(source)],
                   capture_output=True, check=True)
    inputs = {'operation': 'retime', 'input_path': str(source), 'output_path': str(output),
              'codec': 'libx264', 'reason': 'Synthetic editor-selected retained intervals',
              'intervals': [{'start_seconds': 0, 'end_seconds': 1, 'content': 'dialogue'},
                            {'start_seconds': 2, 'end_seconds': 3, 'content': 'nonspeaking'}]}
    if "lapse" in request.fixturenames:
        speed, hold = request.getfixturevalue("lapse")
        inputs["intervals"] = [dict(start_seconds=0, end_seconds=3, content="nonspeaking",
                                    speed=speed, hold_seconds=hold)]
    result = VideoTrimmer().execute(inputs)
    assert result.success, result.error
    recipe = {'version': '1.0', 'operation': 'canonical_video_trimmer_retime', 'input': binding(source),
              'output_path': str(output), 'submitted_inputs': inputs, 'reason': inputs['reason']}
    recipe_path = tmp_path / 'recipe.json'
    recipe_path.write_text(json.dumps(recipe))
    value = {'parent_output': binding(source), 'output': binding(output), 'recipe': binding(recipe_path)}
    intervals = result.data['intervals']
    audio = {'mode': 'retimed_intervals_pitch_preserved_aac', 'input_sha256': _aac_sha256(source),
             'output_sha256': _aac_sha256(output), 'intervals': intervals} if request.param else {
                 'mode': 'no_audio', 'input_has_audio': False, 'output_has_audio': False, 'intervals': intervals}
    receipt = {'tool': 'video_trimmer', 'provider': 'ffmpeg', 'canonical_registry_used': True,
               'success': True, 'generation': False, 'input': value['parent_output'], 'recipe': value['recipe'],
               'output': value['output'], 'audio': audio, 'tool_result': asdict(result)}
    return value, recipe, receipt, request.param


def validate(parts):
    value, recipe, receipt, _ = parts

    def bound(item, label):
        path = Path(item['path'])
        require(file_sha256(path) == item['sha256'], label + ' changed')
        return path

    return _validate_retimed_cut(value, recipe, receipt, bound, require, _aac_sha256)


def test_multi_interval_exact_replay_time_map_and_pitch(retimed):
    value, recipe, receipt, has_audio = retimed
    timing = validate(retimed)
    expected = [
        {'source_start_seconds': 0, 'source_end_seconds': 1, 'content': 'dialogue', 'speed': 1.25,
         'output_start_seconds': 0.0, 'output_end_seconds': 0.8},
        {'source_start_seconds': 2, 'source_end_seconds': 3, 'content': 'nonspeaking', 'speed': 1.5,
         'output_start_seconds': 0.8, 'output_end_seconds': 1.466667}]
    assert timing['time_map'] == expected
    assert timing['duration_seconds'] == pytest.approx(1.466667, abs=0.08)
    assert 0 < timing['final_frame_timestamp_seconds'] < timing['duration_seconds']
    if has_audio:
        for start, hz in [(0.15, 440), (1.0, 880)]:
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(start), '-i', value['output']['path'],
                '-t', '0.25', '-f', 's16le', '-ac', '1', '-ar', '48000', '-'], capture_output=True, check=True).stdout
            samples = array('h', raw)
            crossings = sum(a <= 0 < b for a, b in zip(samples, samples[1:]))
            assert crossings / (len(samples) / 48000) == pytest.approx(hz, abs=15)


@pytest.mark.parametrize('target', ['interval', 'command', 'audio', 'submitted'])
def test_retime_rejects_resealed_receipt_claims(retimed, target):
    value, recipe, receipt, has_audio = copy.deepcopy(retimed)
    if target == 'interval':
        receipt['tool_result']['data']['retime_receipt']['intervals'][0]['speed'] = 2
    elif target == 'command':
        receipt['tool_result']['data']['retime_receipt']['command_argv'][2] = 'another.mp4'
    elif target == 'audio':
        receipt['audio']['mode'] = 'whole_clip_unchanged'
    else:
        recipe['submitted_inputs']['intervals'][0]['speed'] = 2
    with pytest.raises(ValueError):
        validate((value, recipe, receipt, has_audio))


@pytest.mark.parametrize('intervals', [[],
    [{'start_seconds': -1, 'end_seconds': 1, 'content': 'dialogue'}],
    [{'start_seconds': 0, 'end_seconds': 4, 'content': 'dialogue'}],
    [{'start_seconds': 1, 'end_seconds': 2, 'content': 'dialogue'},
     {'start_seconds': 0, 'end_seconds': 1, 'content': 'nonspeaking'}],
    [{'start_seconds': 0, 'end_seconds': 1, 'content': 'dialogue', 'speed': True}],
    [{'start_seconds': 0, 'end_seconds': 1, 'content': 'dialogue', 'speed': 4.1}],
    [{'start_seconds': 0, 'end_seconds': 1, 'content': 'unknown'}],
    [{'start_seconds': 0, 'end_seconds': float('nan'), 'content': 'dialogue'}]])
def test_retime_rejects_invalid_intervals(intervals):
    with pytest.raises(ValueError):
        VideoTrimmer.retime_plan({'input_path': 'input.mp4', 'intervals': intervals},
                                 has_audio=True, source_duration=3)


def test_explicit_speed_overrides_content_default_and_copy_is_refused():
    inputs = {'input_path': 'input.mp4', 'intervals': [
        {'start_seconds': 0, 'end_seconds': 1, 'content': 'dialogue', 'speed': 2}]}
    resolved, command = VideoTrimmer.retime_plan(inputs, has_audio=True, source_duration=3)
    assert resolved[0]['speed'] == 2 and resolved[0]['output_end_seconds'] == 0.5
    assert 'atempo=2' in command[command.index('-filter_complex') + 1]
    with pytest.raises(ValueError, match='re-encoding'):
        VideoTrimmer.retime_plan(dict(inputs, codec='copy'), has_audio=False, source_duration=3)


@pytest.fixture
def registered_retime(trimmed):
    from lib.production_execution import record_derived_edit
    from lib.production_trim_validation import trimmed_outgoing_timestamp
    value, _, _, record, _ = trimmed
    output = Path(record['output']['path'])
    inputs = {'operation': 'retime', 'input_path': record['parent_output']['path'],
              'output_path': str(output), 'codec': 'libx264', 'reason': 'Synthetic retained dialogue and reaction',
              'project_dir': str(value.root), 'intervals': [
                  {'start_seconds': 0, 'end_seconds': 2.5, 'content': 'dialogue'},
                  {'start_seconds': 5, 'end_seconds': 6.5, 'content': 'nonspeaking'}]}
    result = VideoTrimmer().execute(inputs)
    assert result.success, result.error
    recipe_path = Path(record['recipe']['path'])
    save(recipe_path, {'version': '1.0', 'operation': 'canonical_video_trimmer_retime',
                      'input': record['parent_output'], 'output_path': str(output),
                      'submitted_inputs': inputs, 'reason': inputs['reason']})
    record['recipe'], record['output'] = binding(recipe_path), binding(output)
    record['preserved_output'] = {'path': str(value.root / 'production_derived_edits' / file_sha256(output) / 'output.mp4'),
                                  'sha256': file_sha256(output)}
    receipt_path = Path(record['execution_receipt']['path'])
    save(receipt_path, {'tool': 'video_trimmer', 'provider': 'ffmpeg', 'canonical_registry_used': True,
         'success': True, 'generation': False, 'input': record['parent_output'], 'recipe': record['recipe'],
         'output': record['output'], 'tool_result': asdict(result), 'audio': {
             'mode': 'retimed_intervals_pitch_preserved_aac',
             'input_sha256': _aac_sha256(record['parent_output']['path']), 'output_sha256': _aac_sha256(output),
             'intervals': result.data['intervals']}})
    record['execution_receipt'] = binding(receipt_path)
    sample_record(record, trimmed_outgoing_timestamp(output))
    reseal(record)
    checked = record_derived_edit(value.root, record)
    return value, record, result, checked


def test_retime_registers_through_existing_derived_edit_boundary(registered_retime):
    value, record, result, checked = registered_retime
    assert checked['derived_timing']['duration_seconds'] == pytest.approx(3, abs=0.1)
    assert checked['derived_timing']['time_map'] == result.data['intervals']
    assert checked['selected_output'] == record['output']
    assert checked['selected_outgoing_frame'] == record['outgoing_frame']


def test_retime_self_consistent_output_hash_cannot_bypass_replay(retimed):
    value, recipe, receipt, has_audio = copy.deepcopy(retimed)
    output = Path(value['output']['path'])
    output.write_bytes(output.read_bytes() + b'self-consistent altered container')
    changed = binding(output)
    value['output'] = changed
    receipt['output'] = changed
    receipt['tool_result']['data']['retime_receipt']['output'] = changed
    with pytest.raises(ValueError, match='canonical retimed interval edit'):
        validate((value, recipe, receipt, has_audio))


def test_registered_retime_replay_reused_only_in_one_read_scope_and_not_writers(registered_retime, monkeypatch):
    from lib import production_autonomy as autonomy
    from lib.production_execution import record_derived_edit
    from tests.lib.test_trimmed_derivative import check
    value, record, _, _ = registered_retime
    run = subprocess.run
    calls = []
    def observed(argv, **kwargs):
        calls.append(list(argv))
        return run(argv, **kwargs)
    monkeypatch.setattr(subprocess, 'run', observed)
    def replays():
        return [argv for argv in calls if '-filter_complex' in argv]
    with autonomy.status_reuse():
        first = check(value, record)
        first['derived_timing']['time_map'][0]['speed'] = 99
        assert check(value, record)['derived_timing']['time_map'][0]['speed'] == 1.25
        assert len(replays()) == 1
        assert len([argv for argv in calls if '-show_frames' in argv]) == 1
        # The real idempotent registration boundary must still replay freshly
        # under its existing project lock/no_status_reuse, twice.
        record_derived_edit(value.root, record)
        record_derived_edit(value.root, record)
        assert len(replays()) == 3
    with autonomy.status_reuse():
        check(value, record)
    assert len(replays()) == 4  # A later public read gets a fresh proof.


def test_serialized_delivery_reuses_retime_facts_but_not_validation_verdicts(registered_retime, monkeypatch):
    from lib import production_autonomy as autonomy, production_draft as draft
    from tests.lib.test_trimmed_derivative import check
    value, record, _, _ = registered_retime
    run, calls, verdicts = subprocess.run, [], []
    def observed(argv, **kwargs):
        calls.append(list(argv))
        return run(argv, **kwargs)
    monkeypatch.setattr(subprocess, 'run', observed)

    @draft._write
    @draft._delivery_serialized
    def delivery(root):
        for _ in range(4):
            autonomy.status_reused(('SYNTHETIC eligibility',), [root], lambda: verdicts.append(1))
            check(value, record)
    delivery(value.root)
    assert len(verdicts) == 4
    assert len([argv for argv in calls if '-filter_complex' in argv]) == 1
    assert len([argv for argv in calls if '-show_frames' in argv]) == 1
    delivery(value.root)  # A separate request must recompute all facts.
    assert len(verdicts) == 8
    assert len([argv for argv in calls if '-filter_complex' in argv]) == 2


@pytest.mark.parametrize('reuse_scope', ['status', 'delivery'])
@pytest.mark.parametrize('target', ['parent_output', 'output', 'preserved_output', 'recipe',
    'execution_receipt', 'outgoing_frame', 'outgoing_receipt', 'approval', 'parent_request'])
def test_registered_retime_same_read_changed_input_never_reuses_a_pass(registered_retime, target, reuse_scope):
    import os
    import contextlib
    from lib import production_autonomy as autonomy
    from lib.production_trim_validation import _delivery_media_facts
    from tests.lib.test_trimmed_derivative import check
    value, record, _, _ = registered_retime
    if target == 'approval': path = Path(record['approval']['evidence']['path'])
    elif target == 'parent_request': path = value.root / 'production_attempts' / record['parent_attempt_id'] / 'request.json'
    else: path = Path(record[target]['path'])
    scope = autonomy.status_reuse if reuse_scope == 'status' else _delivery_media_facts
    with (autonomy.no_status_reuse() if reuse_scope == 'delivery' else contextlib.nullcontext()), scope():
        check(value, record)
        stamp = path.stat()
        data = path.read_bytes()
        # Adversarial mutation is confined to this disposable synthetic fixture.
        # Same-size bytes and restored mtime cannot hide changed ctime.
        path.chmod(0o644)
        path.write_bytes(bytes([data[0] ^ 1]) + data[1:])
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        with pytest.raises(ValueError): check(value, record)


@pytest.mark.parametrize('reuse_scope', ['status', 'delivery'])
def test_registered_retime_changed_inline_recipe_or_receipt_cannot_reuse_facts(registered_retime, reuse_scope):
    import contextlib
    from lib import production_autonomy as autonomy
    from lib.production_trim_validation import _validate_retimed_cut, _delivery_media_facts
    value, record, _, _ = registered_retime
    recipe = json.loads(Path(record['recipe']['path']).read_text())
    receipt = json.loads(Path(record['execution_receipt']['path']).read_text())
    def bound(item, label):
        path = Path(item['path'])
        require(file_sha256(path) == item['sha256'], label + ' changed')
        return path
    scope = autonomy.status_reuse if reuse_scope == 'status' else _delivery_media_facts
    with (autonomy.no_status_reuse() if reuse_scope == 'delivery' else contextlib.nullcontext()), scope():
        _validate_retimed_cut(record, recipe, receipt, bound, require, _aac_sha256, value.root)
        def changed_bound(*args): raise ValueError('SYNTHETIC current bound check')
        with pytest.raises(ValueError, match='current bound check'):
            _validate_retimed_cut(record, recipe, receipt, changed_bound, require, _aac_sha256, value.root)
        def changed_require(*args): raise ValueError('SYNTHETIC current require check')
        with pytest.raises(ValueError, match='current require check'):
            _validate_retimed_cut(record, recipe, receipt, bound, changed_require, _aac_sha256, value.root)
        wrong_receipt = copy.deepcopy(receipt)
        wrong_receipt['tool_result']['data']['retime_receipt']['command_exit_code'] = 1
        with pytest.raises(ValueError):
            _validate_retimed_cut(record, recipe, wrong_receipt, bound, require, _aac_sha256, value.root)
        wrong_recipe = copy.deepcopy(recipe)
        wrong_recipe['submitted_inputs']['intervals'][0]['speed'] = 2
        with pytest.raises(ValueError):
            _validate_retimed_cut(record, wrong_recipe, receipt, bound, require, _aac_sha256, value.root)


def test_registered_retime_current_helpers_and_treatment_defaults_stay_fresh(registered_retime, monkeypatch):
    from lib import production_autonomy as autonomy, production_trim_validation as trim
    from tools.video import video_trimmer
    from tests.lib.test_trimmed_derivative import check
    value, record, _, _ = registered_retime
    with autonomy.status_reuse():
        check(value, record)
        with monkeypatch.context() as changed:
            changed.setattr(trim, 'trimmed_outgoing_timestamp', lambda _: .01)
            with pytest.raises(ValueError): check(value, record)
        with monkeypatch.context() as changed:
            changed.setitem(video_trimmer.RETIME_DEFAULT_SPEEDS, 'dialogue', 2)
            with pytest.raises(ValueError): check(value, record)
        with monkeypatch.context() as changed:
            changed.setattr(trim, '_canonical_inputs', lambda *args: False)
            with pytest.raises(ValueError): check(value, record)


def test_registered_retime_new_subprocess_failure_cannot_reuse_prior_sample(registered_retime, monkeypatch):
    from lib import production_autonomy as autonomy
    from tests.lib.test_trimmed_derivative import check
    value, record, _, _ = registered_retime
    run = subprocess.run
    with autonomy.status_reuse():
        check(value, record)
        def failed_sample(argv, **kwargs):
            if '-frames:v' in argv:
                raise subprocess.CalledProcessError(1, argv, stderr=b'SYNTHETIC decode error')
            return run(argv, **kwargs)
        monkeypatch.setattr(subprocess, 'run', failed_sample)
        with pytest.raises(ValueError, match='cannot verify retained outgoing frame'):
            check(value, record)


@pytest.mark.parametrize('lapse', [(3, 0), (3, 1), (5, 1)])
def test_time_lapse_replay_and_silent_freeze(lapse, retimed):
    speed, hold = lapse
    value, _, _, has_audio = retimed
    timing = validate(retimed)
    assert timing['duration_seconds'] == pytest.approx(3 / speed + hold, abs=0.07)
    assert timing['time_map'][0]['hold_seconds'] == hold
    if not hold:
        return
    path = value['output']['path']
    if has_audio:
        samples = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(3/speed + 0.25), '-i', path,
            '-t', '0.3', '-f', 's16le', '-ac', '1', '-'], capture_output=True, check=True).stdout
        assert samples and not any(samples)
    # Lossy encoding can introduce tiny differences between repeated frames.
    def pixels(at):
        return subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(at), '-i', path,
            '-frames:v', '1', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    a, b = pixels(3/speed + 0.15), pixels(3/speed + 0.8)
    assert a and len(a) == len(b) and sum(abs(x-y) for x,y in zip(a,b)) / len(a) < 2
