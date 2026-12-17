"""The coordinator can inspect progress but receives no dispatch material."""
import pytest

from lib import production_execution as execution
from tests.lib.test_production_images import board_package, reserve  # noqa: F401


def test_offline_preview_never_consumes_a_prepared_native_image(board_package):
    root, *_ = board_package
    reserve(board_package, call_id='offline-start')
    def contents():
        return {path: path.read_bytes() for path in root.rglob('*') if path.is_file()}
    before = contents()
    first = execution.preview_offline_step(root)
    assert first == execution.preview_offline_step(root)
    assert first == {'status': 'offline_only', 'kind': 'begin_native_image',
                     'category': 'generation_boundary', 'provider_calls': 0,
                     'action_sha256': execution.next_production_action(root)['action_id']}
    with pytest.raises(execution.ProductionGovernanceError):
        execution.complete_action(root, first, outcome={})
    assert contents() == before


@pytest.mark.parametrize('kind', sorted(execution.ACTION_KINDS | {'unknown_future_action'}))
def test_offline_handoff_removes_all_payloads(kind, monkeypatch, tmp_path):
    action = {'kind': kind, 'action_id': 'f'*64, 'inputs': {'secret': 1}, 'subject': 'private', 'binding': {}}
    monkeypatch.setattr(execution, 'next_production_action', lambda root: action)
    summary = execution.preview_offline_step(tmp_path)
    assert set(summary) == {'status', 'category', 'kind', 'action_sha256', 'provider_calls'}
    assert summary['provider_calls'] == 0 and summary['status'] == 'offline_only'
    if kind in {'prepare_motion', 'begin_openart_original', 'begin_native_image'}:
        assert summary['category'] == 'generation_boundary'
    if kind in {'unknown_future_action', 'blocked'}:
        assert summary['category'] == 'blocked'
