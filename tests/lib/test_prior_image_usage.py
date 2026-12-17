import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from lib import production_images as images
from lib.prior_image_usage import RECORD, retain_prior_usage
from lib.shot_contract import file_sha256
from tests.lib.test_production_request import neutral_package  # noqa: F401


@pytest.fixture
def root(tmp_path):
    (tmp_path / "project.json").write_text(
        json.dumps(
            dict(
                project_id="trial",
                story_revision="1",
                governance=dict(mode="strict", version="1.0"),
            )
        )
    )
    for folder in ("assets", "notes", "artifacts"):
        (tmp_path / folder).mkdir()
    for i in range(5):
        req = tmp_path / f"notes/{i}-request.json"
        req.write_text(json.dumps(dict(prompt=str(i))))
        img = tmp_path / f"assets/{i}.png"
        img.write_bytes(bytes([i]))
        (tmp_path / f"notes/{i}-attempt-1.json").write_text(
            json.dumps(
                dict(
                    references=[],
                    status="hold",
                    original_path=str(img),
                    provider=images.NATIVE_TOOL,
                    frame_id=str(i),
                    attempt=1,
                    engine_path=str(img),
                    sha256=file_sha256(img),
                    request=dict(path=str(req), sha256=file_sha256(req)),
                )
            )
        )
    return tmp_path


def save(root):
    digest = retain_prior_usage(root, expected_count=5, expected_digest=None)["digest"]
    return retain_prior_usage(
        root, expected_count=5, expected_digest=digest, preview=False
    )


def test_idempotent_count_before_two_new_attempts(root, monkeypatch):
    assert images.image_usage(root)["total"] == 0
    with ThreadPoolExecutor(2) as pool:
        a, b = pool.map(save, [root, root])
    assert a == b and images.image_usage(root)["total"] == 5
    assert not (root / images.ARTIFACT).exists()
    monkeypatch.setattr(
        images,
        "_load",
        lambda root: dict(
            calls=[
                dict(
                    call_id=str(i),
                    slot_id="replacement-" + str(i),
                    route=images.NATIVE_ROUTE,
                    scope_id="approved",
                    state="submitted",
                )
                for i in range(2)
            ]
        ),
    )
    result = images.image_usage(root)
    assert result["total"] == 7 and result["unresolved_originals"] == ["0", "1"]
    monkeypatch.setattr(images, "effective_image_allowance", lambda *a, **k: 7)
    with pytest.raises(ValueError, match="exhausted"):
        images._admission(
            root,
            dict(allowed_image_routes=[images.NATIVE_ROUTE]),
            "extra",
            images.NATIVE_ROUTE,
        )


@pytest.mark.parametrize(
    "name",
    ["assets/0.png", "notes/0-request.json", "notes/0-attempt-1.json", str(RECORD)],
)
def test_tamper(root, name):
    save(root)
    (root / name).write_bytes(b"broken")
    with pytest.raises(ValueError):
        images.image_usage(root)


def test_preview_and_activation(root):
    with pytest.raises(ValueError, match="digest"):
        retain_prior_usage(
            root, expected_count=5, expected_digest="wrong", preview=False
        )
    with pytest.raises(ValueError, match="number"):
        retain_prior_usage(root, expected_count=4, expected_digest=None)
    (root / "artifacts/autonomy_policy.json").write_text("{}")
    with pytest.raises(ValueError, match="activation"):
        save(root)
    assert not (root / RECORD).exists()


def test_duplicate(root):
    p = root / "notes/0-attempt-1.json"
    (root / "notes/more-attempt-1.json").write_bytes(p.read_bytes())
    with pytest.raises(ValueError, match="duplicate"):
        save(root)


def test_redirect(root):
    source = root / "assets/0.png"
    source.rename(root / "assets/hidden")
    source.symlink_to(root / "assets/hidden")
    with pytest.raises(ValueError, match="regular"):
        save(root)


SLOTS = ("stack-start", "breach-start", "warning-start", "lift-start", "echo-start")
TARGETS = (SLOTS[2], SLOTS[4])


@pytest.fixture
def staged(root):
    from tests.lib.test_production_images import PNG
    ref = root / "assets/ref.png"
    ref.write_bytes(b"source")
    for i, slot in enumerate(SLOTS):
        note = root / f"notes/{i}-attempt-1.json"
        data = json.loads(note.read_bytes())
        image = root / f"assets/{i}.png"
        image.write_bytes(PNG + bytes([i]))
        data["sha256"] = file_sha256(image)
        req = root / f"notes/{i}-request.json"
        req.write_text(json.dumps(dict(prompt=str(i), referenced_image_paths=[str(ref)])))
        data["request"]["sha256"] = file_sha256(req)
        data.update(frame_id=slot, role="start_frame", reviewer="fixture", visual_review="observed",
                    references=[dict(path=str(ref), sha256=file_sha256(ref))],
                    status=("pass", "pass_with_note", "hold_identity", "pass", "failed_continuity")[i])
        note.write_text(json.dumps(data))
    return root


def freeze(root, slots=TARGETS):
    kwargs = dict(expected_count=5, replacement_slots=slots)
    preview = retain_prior_usage(root, expected_digest=None, **kwargs)
    return retain_prior_usage(root, expected_digest=preview["digest"], preview=False, **kwargs)


@pytest.mark.parametrize("slots", [(SLOTS[0], SLOTS[4]), TARGETS[:1], TARGETS * 2])
def test_replacement_must_match_failed_starts(staged, slots):
    with pytest.raises(ValueError, match="replacement"):
        freeze(staged, slots)


def test_relabelled_output_is_not_another_attempt(root):
    note = root / "notes/1-attempt-1.json"
    data = json.loads(note.read_bytes())
    data.update(frame_id="another", request=json.loads((root / "notes/0-attempt-1.json").read_bytes())["request"])
    note.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="duplicate"):
        save(root)


def test_relocated_frozen_evidence_never_reads_old_tree(staged):
    import shutil

    original = freeze(staged)
    moved = staged.parent / (staged.name + "-restored")
    shutil.move(staged, moved)
    assert freeze(moved) == original
    assert images.image_usage(moved)["total"] == 5
    (moved / "assets/ref.png").write_bytes(b"other")
    with pytest.raises(ValueError, match="source"):
        images.image_usage(moved)


@pytest.mark.parametrize("change", ["added_note", "deleted_debit", "revision", "project"])
def test_frozen_history_cannot_reset(staged, change):
    freeze(staged)
    if change == "added_note":
        (staged / "notes/extra-attempt-1.json").write_bytes((staged / "notes/0-attempt-1.json").read_bytes())
    elif change == "deleted_debit":
        (staged / RECORD).unlink()
    else:
        path = staged / "project.json"
        data = json.loads(path.read_bytes())
        data["story_revision" if change == "revision" else "project_id"] = "changed"
        path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        images.image_usage(staged)


def test_exact_debits_and_two_once_only_slots(staged, monkeypatch):
    from lib import production_autonomy as autonomy

    freeze(staged)
    rows = images.image_usage(staged)["occurrences"]
    assert {r["slot_id"] for r in rows if r["replacement_eligible"]} == set(TARGETS)
    assert sum(r["source_batch"] for r in rows) == 5
    assert not (staged / images.ARTIFACT).exists()
    monkeypatch.setattr(autonomy, "standing_image_start_review", lambda root: True)
    (staged / "production_scopes.json").write_text("{}")
    calls = []
    monkeypatch.setattr(images, "_load", lambda root: dict(calls=calls))
    def check(slot, limit=7):
        scope = dict(id="new", image_allowance=limit, allowed_image_routes=[images.NATIVE_ROUTE],
                     derived_from_image_envelope=dict(slot_id=slot))
        return images._admission(staged, scope, slot, images.NATIVE_ROUTE)
    with pytest.raises(ValueError, match="replacement"):
        check("other", 100)
    with pytest.raises(ValueError, match="replacement"):
        check(SLOTS[0])
    for index, slot in enumerate(TARGETS):
        assert check(slot)["used"] == 5 + index
        calls.append(dict(call_id=str(index), slot_id=slot, route=images.NATIVE_ROUTE,
                          scope_id="previous", state="failed"))
        with pytest.raises(ValueError, match="exhausted"):
            check(slot, 100)
    assert images.image_usage(staged)["total"] == 7


@pytest.fixture
def mixed_package(staged, neutral_package):
    from copy import deepcopy

    # Reuse only the synthetic package shape and observation schema.
    _, package, _ = neutral_package
    package.update(project_id="trial", story_revision="1")
    spec = package["boards"]
    template = spec["motion_binding"]["contract_template"]
    node = spec["image_nodes"][1]
    shot, plan = package["shots"][0], template["shots"][0]
    template.pop("payoff_asset_id")
    package["planning_mode"] = "shot_local_v1"
    plan.pop("prop_body_invariants")
    template["assets"], template["shots"] = [], []
    original = spec["references"][0]
    spec["references"], spec["image_nodes"], spec["shared_roles"], spec["shots"] = [], [], [], []
    package["shots"] = []
    for key in ("story", "approval"):
        spec[key]["path"] = "neutral/" + spec[key]["path"]

    def ref(asset_id, path, role):
        value = deepcopy(original)
        value.update(id=asset_id, path=path, role=role, sha256=file_sha256(staged / path))
        value["applicability"]["story_revision"] = "1"
        value["review"].update(review_id=asset_id + "-review", subject_sha256=value["sha256"], story_revision="1")
        spec["references"].append(value)

    ref("cast", "assets/ref.png", "identity")
    for i, slot in enumerate(SLOTS):
        sid = f"s{i+1}"
        package["shots"].append(dict(shot, id=sid))
        spec["shots"].append(dict(shot_id=sid, roles=[dict(asset_id=slot, role="start_frame")], video_dependencies=[]))
        template["shots"].append(dict(plan, id=sid, asset_ids=[slot]))
        template["assets"].append(dict(id=slot, role="start_frame", cast_ids=[]))
        if slot in TARGETS:
            spec["image_nodes"].append(dict(node, slot_id=slot, shot_id=sid, prompt="synthetic updated " + slot,
                                             output_path="assets/" + slot + ".png"))
        else:
            ref(slot, f"assets/{i}.png", "start_frame")
    freeze(staged)
    return staged, package


def test_mixed_package_admission_and_batches(mixed_package):
    from lib import production_autonomy as autonomy, production_request as request, production_boards as boards
    from tests.lib.test_production_factory import write

    root, package = mixed_package
    binding = write(root, "notes/package.json", package)
    result = request.prepare_package(root, binding)
    assert result["reservations"] == result["provider_calls"] == 0
    assert set(boards.board_schedule(root, images=images)["ready_images"]) == set(TARGETS)
    from lib import production_execution as execution

    action = execution.preview_board_action(root)
    assert action["kind"] == "prepare_board_image"
    assert action["inputs"]["slot_id"] == TARGETS[0]
    assert execution.next_production_action(root) == action

    def definition(limit, batches, review=True):
        setup = dict(native_images=dict(account="fixture", image_allowance=limit,
                                        allowed_image_routes=[images.NATIVE_ROUTE]),
                     approved_source_sha256=[r["sha256"] for r in package["boards"]["references"]],
                     source_transfer=[dict(provider=images.NATIVE_ROUTE, account="fixture",
                                           roles=["identity", "start_frame"], generated_board_sources=True,
                                           max_files=5, max_file_bytes=100, max_batch_bytes=500, max_batches=batches)])
        command = dict(image_start_review="current_bytes_v1") if review else {}
        basis = dict(standing_setup=write(root, "notes/setup.json", setup),
                     run_command=write(root, "notes/command.json", command))
        return images._standing_image_definition(root, dict(activation_basis=basis))

    with pytest.raises(autonomy.StandingSetupRequired, match="review"):
        definition(7, 7, False)
    with pytest.raises(autonomy.StandingSetupRequired, match="missing first-pass"):
        definition(6, 7)
    with pytest.raises(autonomy.StandingSetupRequired, match="batches"):
        definition(7, 6)
    admitted = definition(7, 7)
    assert set(admitted["templates"]) == set(TARGETS)
    assert admitted["prior_image_usage_sha256"] == json.loads((root / RECORD).read_bytes())["digest"]
    approval = dict(write(root, "notes/manual.json", {}), approved_by="synthetic")
    with pytest.raises(ValueError, match="standing image envelope"):
        images.record_native_image_envelope(root, admitted, approval=approval)
    assert images.image_usage(root)["total"] == 5
    assert not (root / images.ARTIFACT).exists()


@pytest.mark.parametrize("change", ["replay", "role", "hash", "shot", "source", "extra"])
def test_mixed_package_refuses_scope_changes(mixed_package, change):
    from lib import production_request as request
    from tests.lib.test_production_factory import write

    root, package = mixed_package
    spec = package["boards"]
    node = spec["image_nodes"][0]
    if change == "replay":
        node["prompt"] = "2"
    elif change == "role":
        node["role"] = "end_frame"
    elif change == "hash":
        spec["references"][1]["sha256"] = "a" * 64
    elif change == "shot":
        node["shot_id"] = "s1"
    elif change == "source":
        spec["references"][0]["sha256"] = "b" * 64
    else:
        spec["image_nodes"].append(dict(node, slot_id="additional"))
    with pytest.raises(ValueError):
        request.prepare_package(root, write(root, "notes/package.json", package))
    assert not (root / "artifacts/script.json").exists()


def test_board_only_selector_stops_after_both_slots(mixed_package, monkeypatch):
    from lib import production_execution as execution, production_request as request
    from tests.lib.test_production_factory import write

    root, package = mixed_package
    request.prepare_package(root, write(root, "notes/package.json", package))
    calls = []
    monkeypatch.setattr(images, "_load", lambda root: dict(calls=calls))
    for slot in TARGETS:
        action = execution.preview_board_action(root)
        assert action["inputs"]["slot_id"] == slot
        calls.append(dict(call_id=slot, slot_id=slot, route=images.NATIVE_ROUTE, scope_id="fixture", state="failed"))
    assert execution.next_production_action(root)["kind"] == "blocked"
    assert images.image_usage(root)["total"] == 7
    assert not (root / images.ARTIFACT).exists()


def test_delegation_never_substitutes_for_missing_originals(mixed_package):
    from lib import prior_image_usage as usage, production_request as request
    from tests.lib.test_production_factory import write

    root, package = mixed_package
    request.prepare_package(root, write(root, "notes/package.json", package))
    with pytest.raises(ValueError):
        usage.replacement_review_subject(root)
    assert usage.replacement_motion_blocked(root)


def test_delegated_sheet_is_live_bound_to_every_start_and_receipt(mixed_package, monkeypatch):
    import base64
    from lib import prior_image_usage as usage, production_request as request, production_boards as boards
    from lib import production_autonomy as autonomy
    from tests.lib.test_production_factory import write
    from tests.lib.test_production_images import PNG

    root, package = mixed_package
    request.prepare_package(root, write(root, "notes/package.json", package))
    setup = dict(native_images=dict(account="fixture", image_allowance=7, allowed_image_routes=[images.NATIVE_ROUTE]),
                 approved_source_sha256=[r["sha256"] for r in package["boards"]["references"]],
                 source_transfer=[dict(provider=images.NATIVE_ROUTE, account="fixture", roles=["identity", "start_frame"],
                                       generated_board_sources=True, max_files=5, max_file_bytes=100, max_batch_bytes=500,
                                       max_batches=7)])
    command = dict(image_start_review="current_bytes_v1")
    basis = dict(identity_id="fixture", standing_setup=write(root, "notes/setup.json", setup),
                 run_command=write(root, "notes/command.json", command))
    policy = dict(activation_basis=basis, evidence=basis["run_command"], providers=[
        dict(id="openart_mcp", routes=[dict(model="minimax-h3-swift", mode="image2video")])])
    monkeypatch.setattr(autonomy, "require_active_policy", lambda root: (policy, "a"*64, "fixture"))
    monkeypatch.setattr(autonomy, "standing_image_start_review", lambda root: True)
    monkeypatch.setattr(autonomy, "effective_standing_setup", lambda root, policy: setup)
    images.activate_standing_image_envelope(root)
    for slot in TARGETS:
        packet = boards.prepare_image_request(root, slot, images=images)
        scope = images.derive_native_image_scope(root, packet["packet"], slot, packet["arguments"],
                                                output_path=packet["output_path"])
        boards.reserve_board_image(root, slot, call_id=slot, scope_id=scope, images=images)
        envelope = images.begin_native_image(root, slot)
        encoded = base64.b64encode(PNG + slot.encode()).decode()
        receipt = dict(tool_name=images.NATIVE_TOOL, arguments=envelope["arguments"],
                       result={"image_url": "data:image/png;base64," + encoded}, tool_call_id="synthetic-" + slot)
        images.import_native_image(root, slot, host_receipt=receipt)
        boards.bind_imported_board(root, slot, slot, images=images)
    with pytest.raises(ValueError):
        usage.replacement_review_subject(root)
    for index, slot in enumerate(SLOTS):
        row, = boards.starting_image_reviews(root, f"s{index+1}")
        observation = dict(review_id="fixture-review-" + slot, reviewer=row["reviewer"], story_revision="1",
                           subject_sha256=row["sha256"], status="pass",
                           predicates=[dict(name=name, severity="critical", status="pass", evidence="synthetic")
                                       for name in row["required_predicates"]])
        boards.record_board_review(root, slot, observation, roles=["start_frame"], images=images)
    subject = usage.replacement_review_subject(root)
    assert len(subject["starts"]) == 5 and usage.replacement_motion_blocked(root)
    durations = {s["id"]: s["duration_seconds"] for s in package["shots"]}
    approval = write(root, "notes/creator-approval.json", dict(identity_id="fixture", origin="user_message",
                     story_revision="1", timing_approval=dict(durations=durations), quote=dict(total=100),
                     video_settings=dict(model="minimax-h3-swift")))
    delegation = write(root, "notes/private-draft-delegation.json", dict(version="1.0", identity_id="fixture",
        project_id="trial", story_revision="1", date="2026-12-14", source_session="synthetic",
        creator_words=["synthetic fixture"], private_draft_only=True, delegated_storyboard_review=True,
        script_approval_sha256=approval["sha256"], approved_durations=durations, video_credit_limit=100,
        video_rerolls=0, publish=False, model="minimax-h3-swift"))
    review = dict(subject=subject, reviewer=subject["reviewer"], decision="pass",
                  evidence="synthetic sheet review", delegation=delegation)
    for invalid in [dict(review, decision="hold"), dict(review, reviewer="other"),
                    dict(review, subject=dict(subject, prior_image_usage_sha256="b"*64))]:
        with pytest.raises(ValueError):
            usage.retain_replacement_review(root, review=invalid)
    assert usage.retain_replacement_review(root, review=review) == usage.retain_replacement_review(root, review=review)
    assert not usage.replacement_motion_blocked(root)
    from lib import production_execution as execution
    assert execution.next_production_action(root)["subject"] != "storyboard_review"
    assert execution.preview_board_action(root)["subject"] == "storyboard_review"
    policy["providers"][0]["routes"][0]["model"] = "other"
    assert usage.replacement_motion_blocked(root)
    policy["providers"][0]["routes"][0]["model"] = "minimax-h3-swift"
    for name in ("artifacts/shot_contract.json", "assets/0.png", "assets/warning-start.png", "production_images/echo-start/host-return.json",
                 "notes/private-draft-delegation.json", "notes/creator-approval.json", str(usage.REVIEW)):
        path = root / name
        before = path.read_bytes()
        path.chmod(0o644)
        path.write_bytes(b"changed")
        assert usage.replacement_motion_blocked(root)
        path.write_bytes(before)
    assert not usage.replacement_motion_blocked(root)
