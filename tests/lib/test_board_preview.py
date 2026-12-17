"""Projection is advisory only, including for a constrained replacement."""
from lib import production_execution as execution, production_images as images
from tests.lib.test_factory_start_image_review import factory, to_start_review
from tests.lib.test_production_request import neutral_package  # noqa: F401


def test_preview_stops_before_motion(neutral_package):
    root = factory(neutral_package)
    assert execution.preview_board_action(root)['kind'] == 'prepare_board_image'
    assert images.image_usage(root)['total'] == 0
    to_start_review(root)
    assert execution.preview_board_action(root)['subject'] == 'storyboard_review'
    assert execution.next_production_action(root)['kind'] == 'prepare_motion'


def test_only_explicit_prior_slot_is_reopened(neutral_package, monkeypatch):
    root = factory(neutral_package)
    row = dict(call_id='old', counted=True, slot_id='start', route='prior_image_usage', state='historical_output')
    rows = [row, dict(row, call_id='other', slot_id='payoff')]
    monkeypatch.setattr(images, 'image_usage', lambda *a, **kw: dict(total=len(rows), occurrences=rows, unresolved_originals=[]))
    assert execution.preview_board_action(root)['kind'] == 'blocked'
    row['replacement_eligible'] = True
    assert execution.preview_board_action(root)['inputs']['slot_id'] == 'start'
    rows.append(dict(row, call_id='new', state='submitted', route='native'))
    assert execution.preview_board_action(root)['kind'] == 'blocked'


def test_replacement_pin_blocks_motion_and_upload(neutral_package):
    from lib import openart_mcp_jobs as jobs, prior_image_usage
    import pytest
    root = factory(neutral_package)
    to_start_review(root)
    pin = root / prior_image_usage.PIN
    pin.parent.mkdir(exist_ok=True)
    pin.write_text('interrupted')
    with pytest.raises(ValueError, match='prior image record missing'):
        execution.next_production_action(root)
    from types import SimpleNamespace
    for media in ('image', 'video'):
        tool = SimpleNamespace(provider='grok_cli', name='grok_cli_' + media, capability=media + '_generation')
        with pytest.raises(ValueError, match='excludes provider dispatch'):
            execution.preflight(tool, {'project_dir': str(root)})
    with pytest.raises(ValueError, match='excludes upload'):
        jobs.prepare_upload(root, files=['never-upload.png'], billing_declaration={})
