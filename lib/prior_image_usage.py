"""Count verified pre-activation outputs without minting generation receipts.

A debit only. Neither the note nor its output is approval, a source grant, a
successful engine call, or proof that another attempt is permissible.
"""

from pathlib import Path
import json
import os
import uuid

from lib.production_request import digest
from lib.shot_contract import file_sha256

RECORD = Path("artifacts/prior_image_usage.json")
PIN = Path("notes/prior_image_usage.sha256")


def _file(root, name):
    path = root / name
    if path.resolve() != path or not path.is_relative_to(root) or not path.is_file():
        raise ValueError("expected regular project-local evidence")
    return path


def _inventory(root, marker, notes, *, verify_sources=False, replacement_slots=(), origin=None):
    """Resolve frozen absolute note paths only beneath their original project root."""
    origin = Path(origin or root)
    if not origin.is_absolute() or ".." in origin.parts:
        raise ValueError("invalid prior evidence root")

    def local(name):
        path = Path(name)
        return _file(root, path.relative_to(origin) if path.is_absolute() else path)

    from lib.production_images import NATIVE_TOOL

    rows = []
    seen = set()
    requests, outputs, failed = set(), set(), set()
    for note in sorted(notes, key=str):
        path = _file(root, note)
        if not path.is_relative_to(root / "notes"):
            raise ValueError("expected a retained attempt note")
        data = json.loads(path.read_bytes())
        slot, attempt = data["frame_id"], data["attempt"]
        if (
            not isinstance(slot, str)
            or not slot.strip()
            or type(attempt) is not int
            or attempt < 1
            or (slot, attempt) in seen
            or data["provider"] != NATIVE_TOOL
        ):
            raise ValueError("invalid or duplicate prior image attempt")
        seen.add((slot, attempt))
        request = local(data["request"]["path"])
        image = local(data["engine_path"])
        if data["request"]["sha256"] in requests or data["sha256"] in outputs:
            raise ValueError("duplicate prior request or output")
        requests.add(data["request"]["sha256"])
        outputs.add(data["sha256"])
        if replacement_slots:
            if (attempt != 1 or data.get("role") != "start_frame"
                    or not all(isinstance(data.get(k), str) and data[k].strip()
                               for k in ("reviewer", "visual_review"))):
                raise ValueError("replacement needs original reviewed start evidence")
            if data["status"] in ("hold_identity", "failed_continuity"):
                failed.add(slot)
            elif data["status"] not in ("pass", "pass_with_note"):
                raise ValueError("unrecognized replacement review status")
        if (
            not request.is_relative_to(root / "notes")
            or not image.is_relative_to(root / "assets")
            or file_sha256(request) != data["request"]["sha256"]
            or file_sha256(image) != data["sha256"]
            or not image.stat().st_size
            or not json.loads(request.read_bytes()).get("prompt")
        ):
            raise ValueError("prior input or image bytes changed")
        sources = data["references"]
        paths = [s["path"] for s in sources]
        if paths != json.loads(request.read_bytes()).get("referenced_image_paths", []):
            raise ValueError("source roles or order changed")
        for source in sources:
            if Path(source["path"]).is_relative_to(origin):
                if file_sha256(local(source["path"])) != source["sha256"]:
                    raise ValueError("prior local source changed")
        if verify_sources:
            # External originals are checked at intake only. Subsequent reads
            # use pinned project-local bytes, so a restore needs no host cache.
            for source in [
                *sources,
                {"path": data["original_path"], "sha256": data["sha256"]},
            ]:
                src = Path(source["path"])
                if (
                    not src.is_absolute()
                    or src.is_symlink()
                    or not src.is_file()
                    or file_sha256(src) != source["sha256"]
                ):
                    raise ValueError("prior source or original bytes changed")
        rows.append(
            dict(
                **(dict(image=str(image.relative_to(root)), request=str(request.relative_to(root)))
                   if replacement_slots else {}),
                slot=slot,
                attempt=attempt,
                note=str(path.relative_to(root)),
                status=data["status"],
                source_hashes=[s["sha256"] for s in sources],
                provider=data["provider"],
                original_path=data["original_path"],
                note_sha256=file_sha256(path),
                request_sha256=data["request"]["sha256"],
                image_sha256=data["sha256"],
            )
        )
    if not rows:
        raise ValueError("empty prior inventory")
    if replacement_slots and (len(rows) != 5 or len(failed) != 2 or sorted(replacement_slots) != sorted(failed)):
        raise ValueError("replacement slots must exactly match the two failed starts")
    return dict(
        **(dict(replacement_slots=sorted(failed), original_root=str(origin)) if replacement_slots else {}),
        version=1,
        project_id=marker["project_id"],
        story_revision=marker["story_revision"],
        rows=rows,
    )


def _record(root, marker):
    target = root / RECORD
    if target.is_symlink() or (root / "artifacts").is_symlink():
        raise ValueError("redirected prior image evidence")
    pin = root / PIN
    if pin.is_symlink() or (pin.exists() and not target.exists()):
        raise ValueError("prior image record missing or redirected")
    if not target.exists():
        return None
    record = json.loads(_file(root, RECORD).read_bytes())
    if record.get("replacement_slots") or pin.exists():
        if not pin.exists() or _file(root, PIN).read_text() != record.get("digest"):
            raise ValueError("prior replacement digest missing or changed")
    expected = _inventory(root, marker, (root / "notes").glob("*-attempt-*.json"),
                          replacement_slots=record.get("replacement_slots", ()),
                          origin=record.get("original_root"))
    if record != dict(expected, digest=digest(expected)):
        raise ValueError("prior image record differs from evidence")
    return record


def retain_prior_usage(project_dir, *, expected_count, expected_digest, preview=True, replacement_slots=()):
    """Freeze once before activation. Verify all numbered attempt notes on disk."""
    from lib import production_images as images, production_autonomy as autonomy

    root, marker = images._root(project_dir)
    with images._ex()._lock(root):
        old = _record(root, marker)
        notes = sorted((root / "notes").glob("*-attempt-*.json"))
        data = _inventory(
            root, marker, notes, verify_sources=old is None, replacement_slots=replacement_slots,
            origin=(old or {}).get("original_root")
        )
        if type(expected_count) is not int or len(data["rows"]) != expected_count:
            raise ValueError("unexpected number of original attempts")
        record = dict(data, digest=digest(data))
        if old is not None and old != record:
            raise ValueError("prior inventory already frozen")
        if preview is True:
            return record
        if preview is not False or expected_digest != record["digest"]:
            raise ValueError("reviewed prior inventory digest required")
        if old is not None:
            return old
        if (
            (root / autonomy.POLICY_ARTIFACT).exists()
            or (root / images.ARTIFACT).exists()
            or (root / "artifacts/board_preparation.json").exists()
            or (root / "production_attempts").exists()
            or (root / "production_scopes.json").exists()
        ):
            raise ValueError("cannot add prior usage after activation")
        path = root / RECORD
        path.parent.mkdir(exist_ok=True)
        temp = path.with_name(".prior-" + uuid.uuid4().hex)
        try:
            with temp.open("x") as handle:
                json.dump(record, handle, indent=2, allow_nan=False)
                handle.flush()
                os.fsync(handle.fileno())
            if replacement_slots:
                # Pin independently of the debit. An interrupted freeze fails closed.
                with (root / PIN).open("x") as handle:
                    handle.write(record["digest"])
                    handle.flush()
                    os.fsync(handle.fileno())
            os.link(temp, path)
        finally:
            temp.unlink(missing_ok=True)
        return record


def occurrences(root, marker):
    record = _record(root, marker)
    if record is None:
        return []
    return [
        dict(
            call_id="prior-" + row["note_sha256"],
            slot_id=row["slot"],
            route="prior_image_usage",
            provider=row["provider"],
            source_batch=bool(row["source_hashes"]),
            inventory_digest=record["digest"],
            replacement_eligible=row["slot"] in record.get("replacement_slots", ()),
            scope_id=None,
            allowance_scope_id=None,
            state="historical_output",
            counted=True,
        )
        for row in record["rows"]
    ]


def validate_replacement_specification(root, specification):
    """Allow only the frozen mixed board through the pre-dispatch package gate.

    This grants no source, review, or execution rights. The ordinary package,
    standing command, envelope and transfer gates still apply independently.
    """
    from lib import production_boards as boards, production_images as images

    root, marker = images._root(root)
    record = _record(root, marker)
    if not record or not record.get("replacement_slots"):
        return False
    slots = record["replacement_slots"]
    rows = record["rows"]
    starts = [[r["asset_id"] for r in shot["roles"] if r["role"] == "start_frame"]
              for shot in specification["shots"]]
    nodes = specification["image_nodes"]
    owners = {row["slot"]: shot["shot_id"] for row, shot in zip(rows, specification["shots"])}
    if (starts != [[r["slot"]] for r in rows]
            or sorted(n["slot_id"] for n in nodes) != slots
            or any(n["role"] != "start_frame" or "upstream_source" in n
                   or n["shot_id"] != owners[n["slot_id"]] for n in nodes)):
        raise ValueError("replacement requires the original ordered starts and exact failed slots")
    reused = {r["slot"]: r["image_sha256"] for r in rows if r["slot"] not in slots}
    references = specification["references"]
    if {r["id"]: r["sha256"] for r in references if r["role"] == "start_frame"} != reused:
        raise ValueError("replacement must preserve passed start hashes and roles")
    original_sources = {sha for r in rows for sha in r["source_hashes"]}
    if any(ref["id"] not in reused and ref["sha256"] not in original_sources for ref in references):
        raise ValueError("replacement reference outside original sources")
    prompts = {json.loads(_file(root, r["request"]).read_bytes())["prompt"].strip() for r in rows}
    for node in nodes:
        if (boards._prompt(node).strip() in prompts or node.get("image_dependencies")
                or any(ref in reused for ref in node.get("reference_ids", []))):
            raise ValueError("replacement cannot replay an original or transfer generated starts")
    return True


REVIEW = Path("artifacts/delegated_storyboard_review.json")
DELEGATION = Path("notes/private-draft-delegation.json")


def _replacement_receipt(root, pack, slot, envelope, call, scopes):
    """Recheck the canonical current request, approved scope and original bytes."""
    import hashlib
    from lib import production_boards as boards, production_images as images

    binding = pack["board_bindings"][slot]
    packet = pack["image_packets"][slot]
    output = call["output"]
    expected = images._derived_image_scope(root, envelope, packet["packet"], slot,
                                           packet["arguments"], packet["output_path"])
    if (call["state"] != "imported" or call["route"] != images.NATIVE_ROUTE
            or call["tool_name"] != images.NATIVE_TOOL or call["slot_id"] != slot
            or call["scope_id"] != expected["id"] or call["scope_sha256"] != digest(expected)
            or [s for s in scopes if s["id"] == expected["id"]] != [expected]
            or call["request_sha256"] != expected["requests"][slot]
            or call["packet"] != packet["packet"] or call["host_arguments"] != packet["arguments"]
            or call["output_path"] != output["path"] or binding != dict(
                path=output["path"], sha256=output["sha256"], origin="canonical_image_import",
                call_id=call["call_id"], route=images.NATIVE_ROUTE, source_bindings=packet["source_bindings"])
            or boards.imported_board_eligibility(root, pack, slot, call["call_id"], images=images) != "current"
            or file_sha256(_file(root, output["preserved_path"])) != output["sha256"]):
        raise ValueError("replacement needs its current eligible original import")
    submitted = dict(call["submitted_arguments"])
    snapshots = submitted.pop("referenced_image_paths", [])
    expected_args = {k: v for k, v in call["host_arguments"].items() if k != "referenced_image_paths"}
    if (submitted != expected_args
            or [file_sha256(_file(root, p)) for p in snapshots] != [r["sha256"] for r in call["packet"]["references"]]
            or not any(e["kind"] == "submitted" and e["details"].get("arguments_sha256") == digest(call["submitted_arguments"])
                       for e in call["events"])):
        raise ValueError("replacement submitted arguments or source snapshots differ")
    original = call["host_receipt"]
    receipt = json.loads(images._bound_file(root, original, "original host return").read_bytes())
    provenance = call["provenance"]
    if (provenance["kind"] != "agent_recorded_host_return"
            or provenance["arguments_sha256"] != digest(call["submitted_arguments"])
            or provenance["tool_name"] != images.NATIVE_TOOL or provenance["receipt_sha256"] != original["sha256"]
            or receipt["tool_name"] != images.NATIVE_TOOL or receipt["arguments"] != call["submitted_arguments"]
            or receipt.get("tool_call_id") != provenance.get("host_tool_call_id")):
        raise ValueError("replacement host receipt mismatch")
    if call.get("supplemental_host_receipt"):
        supplement = call["supplemental_host_receipt"]
        full = json.loads(images._bound_file(root, supplement, "supplemental return").read_bytes())
        if (supplement["original_receipt_sha256"] != original["sha256"]
                or any(full.get(k) != receipt.get(k) for k in ("tool_name", "tool_call_id", "arguments"))
                or any(full["result"].get(k) != v for k, v in receipt["result"].items())):
            raise ValueError("replacement receipt supplement mismatch")
        receipt = full
    raw, source, media_type = images._original_image(receipt["result"])
    if (receipt["result"].get("isError") or hashlib.sha256(raw).hexdigest() != output["sha256"]
            or source != output["source"] or media_type != output["media_type"]):
        raise ValueError("replacement host result differs from imported image")
    return digest(call)


def replacement_review_subject(project_dir):
    """Read the five actual reviewed starts. Never emit a verdict or authorization."""
    from lib import production_images as images, production_boards as boards

    root, marker = images._root(project_dir)
    record = _record(root, marker)
    if not record or not record.get("replacement_slots"):
        raise ValueError("missing frozen replacement inventory")
    pack = boards.load_board_pack(root)
    spec = pack["specification"]
    validate_replacement_specification(root, spec)
    usage = images.image_usage(root)
    calls = [call for call in images._load(root)["calls"] if call["state"] != "never_submitted"]
    if (usage["total"] != 7 or usage["unresolved_originals"]
            or sorted(call["slot_id"] for call in calls) != record["replacement_slots"]
            or any(call["state"] != "imported" for call in calls)):
        raise ValueError("both replacements require settled imported originals")
    scopes = json.loads(_file(root, "production_scopes.json").read_bytes())
    envelope = images._image_envelope(root, scopes)
    if (not envelope.get("activation_basis")
            or envelope["definition"].get("prior_image_usage_sha256") != record["digest"]):
        raise ValueError("standing image envelope must bind the prior inventory")
    starts = []
    hashes = {row["image_sha256"] for row in record["rows"]}
    for shot, row in zip(spec["shots"], record["rows"]):
        slot = row["slot"]
        reviews = boards.starting_image_reviews(root, shot["shot_id"], pack=pack)
        if len(reviews) != 1 or reviews[0]["asset_id"] != slot or reviews[0]["blockers"]:
            raise ValueError("current designated starting-image review required for " + slot)
        binding = pack["board_bindings"][slot]
        entry = dict(slot=slot, shot_id=shot["shot_id"], sha256=binding["sha256"],
                     review_sha256=reviews[0]["review_sha256"], binding_sha256=digest(binding))
        if slot in record["replacement_slots"]:
            if binding["sha256"] in hashes:
                raise ValueError("replacement cannot reuse previous output")
            hashes.add(binding["sha256"])
            call = next(c for c in calls if c["slot_id"] == slot)
            entry["call_sha256"] = _replacement_receipt(root, pack, slot, envelope, call, scopes["scopes"])
        else:
            reference = next(r for r in spec["references"] if r["id"] == slot)
            if binding != dict(origin="reuse", path=reference["path"], sha256=row["image_sha256"]):
                raise ValueError("reused start differs from reviewed original")
        starts.append(entry)
    return dict(project_id=marker["project_id"], story_revision=marker["story_revision"],
                prior_image_usage_sha256=record["digest"], specification_sha256=pack["specification_sha256"],
                reviewer=spec["reviewer"], starts=starts, envelope_sha256=envelope["envelope_sha256"])


def _validate_review(root, review):
    from lib import production_autonomy as autonomy

    subject = replacement_review_subject(root)
    if (set(review) != {"subject", "reviewer", "decision", "evidence", "delegation"}
            or review["subject"] != subject or review["reviewer"] != subject["reviewer"]
            or review["decision"] != "pass" or not isinstance(review["evidence"], str)
            or not review["evidence"].strip()):
        raise ValueError("exact passing delegated sheet review and evidence required")
    approval_path = _file(root, "notes/creator-approval.json")
    approval = json.loads(approval_path.read_bytes())
    delegation_path = _file(root, DELEGATION)
    if review["delegation"] != dict(path=str(DELEGATION), sha256=file_sha256(delegation_path)):
        raise ValueError("delegated review authority missing or changed")
    delegation = json.loads(delegation_path.read_bytes())
    policy, _, _ = autonomy.require_active_policy(root)
    identity = policy["activation_basis"]["identity_id"]
    contract = json.loads(_file(root, "artifacts/shot_contract.json").read_bytes())
    if (any(contract[k] != subject[k] for k in ("project_id", "story_revision"))
            or [shot["id"] for shot in contract["shots"]] != [row["shot_id"] for row in subject["starts"]]
            or {shot["id"]: shot["duration_seconds"] for shot in contract["shots"]} != delegation["approved_durations"]
            or [(p["id"], p["routes"]) for p in policy["providers"]] !=
               [("openart_mcp", [{"model": delegation["model"], "mode": "image2video"}])]):
        raise ValueError("current motion route or shot timings differ from delegation")
    if (not identity or approval.get("origin") != "user_message" or approval.get("identity_id") != identity
            or approval["story_revision"] != subject["story_revision"]
            or delegation.get("version") != "1.0" or delegation.get("identity_id") != identity
            or any(delegation.get(key) != subject[key] for key in ("project_id", "story_revision"))
            or not all(isinstance(delegation.get(k), str) and delegation[k].strip() for k in ("date", "source_session"))
            or not isinstance(delegation.get("creator_words"), list) or not delegation["creator_words"]
            or not all(isinstance(w, str) and w.strip() for w in delegation["creator_words"])
            or delegation.get("delegated_storyboard_review") is not True
            or delegation.get("private_draft_only") is not True or delegation.get("publish") is not False
            or type(delegation.get("video_rerolls")) is not int or delegation["video_rerolls"] != 0
            or delegation.get("script_approval_sha256") != file_sha256(approval_path)
            or delegation.get("approved_durations") != approval["timing_approval"]["durations"]
            or delegation.get("model") != approval["video_settings"]["model"]
            or delegation["model"] != "minimax-h3-swift"
            or type(delegation.get("video_credit_limit")) is not int
            or delegation["video_credit_limit"] != approval["quote"]["total"]):
        raise ValueError("delegation differs from original private draft scope")


def retain_replacement_review(project_dir, *, review):
    """Retain an explicitly supplied decision once. Ordinary standing checks still apply."""
    from lib import production_images as images

    root, _ = images._root(project_dir)
    with images._ex()._lock(root):
        _validate_review(root, review)
        record = dict(review=review, digest=digest(review))
        target = root / REVIEW
        if target.exists():
            if json.loads(_file(root, REVIEW).read_bytes()) != record:
                raise ValueError("a different delegated review is already retained")
            return record
        temp = target.with_name(".review-" + uuid.uuid4().hex)
        try:
            with temp.open("x") as handle:
                json.dump(record, handle, indent=2, allow_nan=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.link(temp, target)
        finally:
            temp.unlink(missing_ok=True)
        return record


def replacement_motion_blocked(project_dir):
    """Fail closed on missing, stale or malformed evidence; grant no dispatch authority."""
    from jsonschema import ValidationError
    from lib.production_execution import _replacement_only

    root = Path(project_dir).resolve()
    try:
        if not _replacement_only(root) and not (root / REVIEW).exists():
            return False
        record = json.loads(_file(root, REVIEW).read_bytes())
        if record != dict(review=record["review"], digest=digest(record["review"])):
            return True
        _validate_review(root, record["review"])
        return False
    except (OSError, ValueError, KeyError, TypeError, StopIteration, ValidationError, SyntaxError, AttributeError):
        return True
