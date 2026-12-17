"""Durable originals and HTTP-byte proof; isolated synthetic evidence only."""
import copy
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
from lib import openart_mcp as mcp, openart_mcp_jobs as jobs, production_execution as execution
from tests.integration.test_openart_mcp_governance import fixture_observations, prepare_project, install_fake_download


def begun(tmp_path):
    inputs,native=prepare_project(tmp_path/'original')
    root=Path(inputs['project_dir'])
    jobs.prepare(root,attempt_id='one',generation_inputs=inputs,authority_fn=execution.prepare_openart_mcp_handoff)
    jobs.begin(root,'one',authority_fn=execution.prepare_openart_mcp_handoff)
    return root,inputs,native


def test_parallel_original_begin_consumes_once(fixture_observations,tmp_path):
    inputs,_=prepare_project(tmp_path/'parallel');root=Path(inputs['project_dir'])
    jobs.prepare(root,attempt_id='one',generation_inputs=inputs,authority_fn=execution.prepare_openart_mcp_handoff)
    def call():
        try:return jobs.begin(root,'one',authority_fn=execution.prepare_openart_mcp_handoff)
        except mcp.OpenArtMCPError:return None
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(lambda _:call(),range(2)))
    assert sum(r is not None for r in results)==1
    assert jobs.attempt_state(root,'one')['status']=='uncertain'
    with pytest.raises(ValueError):jobs.begin(root,'one',authority_fn=execution.prepare_openart_mcp_handoff)


@pytest.mark.parametrize('status,history', [('FAILED','submit-failed'),('FAILED',None),('CANCELLED','original-cancelled'),('COMPLETED','original-completed')])
def test_terminal_submission_is_retained_once_without_false_poll_or_new_begin(fixture_observations,tmp_path,status,history):
    root,_,_=begun(tmp_path)
    reply={'status':status,'error_code':'INVALID_ARGUMENT'}
    if history is not None:reply['historyId']=history
    if status=='COMPLETED':
        reply.pop('error_code')
        reply['resources']=[{'id':'original-video','mediaType':'video','status':'COMPLETED','url':'https://fixture.invalid/original.mp4'}]
    result=jobs.receive(root,'one',outcome=reply)
    assert result['status']==('completed' if status=='COMPLETED' else 'failed')
    state=jobs._load(root,'one')
    assert state['receipt']==reply and state['status_observations']==[reply]
    assert state['receipt_sha256']==mcp.digest(reply)
    before=retained_bytes(root)
    assert jobs.receive(root,'one',outcome=reply)==result
    assert retained_bytes(root)==before
    with pytest.raises(ValueError,match='original_terminal'):jobs.poll_args(root,'one')
    with pytest.raises(ValueError):jobs.begin(root,'one',authority_fn=execution.prepare_openart_mcp_handoff)
    if status!='COMPLETED':
        assert jobs.terminal_failure_record(root,'one')['terminal']==reply
    assert len([e for e in state['events'] if e['kind']=='begin_consumed_before_handoff'])==1


def test_exact_terminal_reply_replay_repairs_pre_fix_submitted_state_without_new_begin(fixture_observations,tmp_path):
    root,_,_=begun(tmp_path);reply={'status':'FAILED','historyId':'submit-failed','failedCode':'input_invalid'}
    jobs.receive(root,'one',outcome=reply)
    state=jobs._load(root,'one');state.update(status='submitted',status_observations=[])
    state['events']=[e for e in state['events'] if e['kind']!='status_observed'];jobs._save(root,'one',state)
    reply_bytes=(jobs._path(root,'one').parent/'original-host-reply.json').read_bytes()
    result=jobs.resume_original(root,'one',outcome=reply,request_sha256=state['frozen']['authority']['request_sha256'])
    assert result['status']=='failed' and jobs.terminal_failure_record(root,'one')['terminal']==reply
    assert (jobs._path(root,'one').parent/'original-host-reply.json').read_bytes()==reply_bytes
    assert len([e for e in jobs._load(root,'one')['events'] if e['kind']=='begin_consumed_before_handoff'])==1


@pytest.mark.parametrize('first_completion', ['submission', 'poll'])
@pytest.mark.parametrize('detail', [{}, {'resources':[]}, {'resources':[{'id':'v','mediaType':'video','status':'COMPLETED'}]}])
def test_completed_missing_details_recovers_same_original_to_download_and_collection(fixture_observations,tmp_path,monkeypatch,first_completion,detail):
    root,_,_=begun(tmp_path)
    partial={'historyId':'original','status':'COMPLETED',**copy.deepcopy(detail)}
    if first_completion=='submission':jobs.receive(root,'one',outcome=partial)
    else:
        jobs.receive(root,'one',outcome={'historyId':'original','status':'PENDING'})
        jobs.record_status(root,'one',result=partial)
    state=jobs._load(root,'one');frozen=copy.deepcopy(state['frozen']);receipt=copy.deepcopy(state['receipt'])
    reply_path=jobs._path(root,'one').parent/'original-host-reply.json';original_reply=reply_path.read_bytes()
    before=retained_bytes(root)
    recovery=jobs.resume_original(root,'one')
    assert recovery['status']=='completed' and recovery['next_action']['action']=='poll_original'
    assert recovery['next_action']['arguments']=={'historyId':'original'}
    assert jobs.poll_args(root,'one')['arguments']=={'historyId':'original'}
    assert retained_bytes(root)==before
    with pytest.raises(ValueError):jobs.begin(root,'one',authority_fn=execution.prepare_openart_mcp_handoff)
    complete={'historyId':'original','status':'COMPLETED','resources':[
        {'id':'v','mediaType':'video','status':'COMPLETED','url':'https://fixture.invalid/original.mp4'}]}
    jobs.record_status(root,'one',result=complete)
    assert jobs.resume_original(root,'one')['next_action']['action']=='download_original'
    with pytest.raises(ValueError,match='original_terminal'):jobs.poll_args(root,'one')
    before=retained_bytes(root);jobs.record_status(root,'one',result=complete);assert retained_bytes(root)==before
    from tests.integration.test_openart_first_pass_workflow import real_av_clip
    clip=real_av_clip(tmp_path/'SYNTHETIC-original.mp4',seconds=1)
    install_fake_download(monkeypatch,jobs,clip)
    downloaded=jobs.download_original(root,'one');jobs.collect(root,'one',downloaded_path=downloaded['downloaded_path'])
    state=jobs._load(root,'one')
    assert state['status']=='collected' and state['frozen']==frozen and state['receipt']==receipt
    assert reply_path.read_bytes()==original_reply and partial in state['status_observations']
    assert len(jobs.list_attempts(root))==1
    assert len([e for e in state['events'] if e['kind']=='begin_consumed_before_handoff'])==1


@pytest.mark.parametrize('change', ['foreign_id','foreign_model','regress_status','resource_id','resource_url','resource_type','resource_count','erase_known_resource','terminal_failure','rich_change'])
def test_completion_detail_enrichment_cannot_replace_original_evidence(fixture_observations,tmp_path,change):
    root,_,_=begun(tmp_path)
    partial={'historyId':'original','status':'COMPLETED','resourceCount':2,'resources':[
        {'id':'v','mediaType':'video','status':'COMPLETED','url':'https://fixture.invalid/original.mp4'}]}
    if change=='terminal_failure':partial={'historyId':'original','status':'FAILED'}
    elif change=='rich_change':partial.pop('resourceCount')
    jobs.receive(root,'one',outcome=partial)
    result={'historyId':'original','status':'COMPLETED','resourceCount':2,'resources':[
        {'id':'v','mediaType':'video','status':'COMPLETED','url':'https://fixture.invalid/original.mp4'},
        {'id':'poster','mediaType':'image','status':'COMPLETED','url':'https://fixture.invalid/poster.png'}]}
    if change=='foreign_id':result['historyId']='another-original'
    elif change=='foreign_model':result['capabilityId']='another:mode'
    elif change=='regress_status':result['status']='PENDING'
    elif change=='resource_id':result['resources'][0]['id']='different-video'
    elif change=='resource_url':result['resources'][0]['url']='https://fixture.invalid/different.mp4'
    elif change=='resource_type':result['resources'][0]['mediaType']='image'
    elif change=='resource_count':result['resourceCount']=1
    elif change=='erase_known_resource':result['resources']=result['resources'][1:]
    before=retained_bytes(root)
    with pytest.raises(ValueError):jobs.record_status(root,'one',result=result)
    assert retained_bytes(root)==before


def test_temporarily_inaccessible_original_resource_retries_only_the_same_download(fixture_observations,tmp_path,monkeypatch):
    from lib import openart_download
    from tests.integration.test_openart_first_pass_workflow import real_av_clip
    root,_,_=begun(tmp_path);complete={'historyId':'original','status':'COMPLETED','resources':[
        {'id':'v','mediaType':'video','status':'COMPLETED','url':'https://fixture.invalid/original.mp4'}]}
    jobs.receive(root,'one',outcome=complete)
    def unavailable(*args,**kwargs):raise openart_download.OpenArtDownloadError('SYNTHETIC temporary HTTP failure')
    with monkeypatch.context() as outage:
        outage.setattr(openart_download,'collect_output',unavailable)
        with pytest.raises(ValueError,match='download_failed'):jobs.download_original(root,'one')
    assert jobs.resume_original(root,'one')['next_action']['action']=='download_original'
    clip=real_av_clip(tmp_path/'SYNTHETIC-recovered.mp4',seconds=1);install_fake_download(monkeypatch,jobs,clip)
    downloaded=jobs.download_original(root,'one');jobs.collect(root,'one',downloaded_path=downloaded['downloaded_path'])
    state=jobs._load(root,'one');assert state['status']=='collected' and state['status_observations']==[complete]
    assert len([e for e in state['events'] if e['kind']=='begin_consumed_before_handoff'])==1


@pytest.mark.parametrize('change', ['url','count','warning','rich_terminal'])
def test_legacy_receipt_only_completion_cannot_lose_known_original_details(fixture_observations,tmp_path,change):
    root,_,_=begun(tmp_path)
    receipt={'historyId':'original','status':'COMPLETED','resourceCount':2,'resources':[
        {'id':'v','mediaType':'video','status':'COMPLETED','url':'https://fixture.invalid/original.mp4'}]}
    if change=='warning':receipt['warning']='SYNTHETIC known original warning'
    elif change=='rich_terminal':receipt.pop('resourceCount')
    jobs.receive(root,'one',outcome=receipt)
    state=jobs._load(root,'one');state.update(status='submitted',status_observations=[])
    jobs._save(root,'one',state)
    result={'historyId':'original','status':'COMPLETED','resourceCount':2,'resources':[
        {'id':'v','mediaType':'video','status':'COMPLETED','url':'https://fixture.invalid/original.mp4'},
        {'id':'poster','mediaType':'image','status':'COMPLETED','url':'https://fixture.invalid/poster.png'}]}
    if change=='url':result['resources'][0]['url']='https://fixture.invalid/replacement.mp4'
    elif change=='count':result['resourceCount']=1;result['resources']=result['resources'][:1]
    before=retained_bytes(root)
    with pytest.raises(ValueError,match='terminal_changed'):jobs.record_status(root,'one',result=result)
    assert retained_bytes(root)==before


@pytest.mark.parametrize('status,resources', [('FAILED',None),('CANCELLED',None),('COMPLETED',None),
    ('COMPLETED',[{'id':'v','mediaType':'video','status':'COMPLETED','url':'https://fixture.invalid/original.mp4'}])])
def test_legacy_terminal_receipt_only_resume_offers_exact_local_receive_repair(fixture_observations,tmp_path,status,resources):
    root,_,_=begun(tmp_path);receipt={'historyId':'original','status':status}
    if resources is not None:receipt['resources']=resources
    jobs.receive(root,'one',outcome=receipt)
    state=jobs._load(root,'one');state.update(status='submitted',status_observations=[]);jobs._save(root,'one',state)
    before=retained_bytes(root);recovery=jobs.resume_original(root,'one')
    assert retained_bytes(root)==before and recovery['provider_calls']==recovery['reservations']==0
    action=recovery['next_action'];assert action['action']=='receive_original' and action['outcome']==receipt
    assert action['request_sha256']==state['frozen']['authority']['request_sha256']
    jobs.resume_original(root,'one',outcome=action['outcome'],request_sha256=action['request_sha256'])
    next_action=jobs.resume_original(root,'one')['next_action']['action']
    assert next_action==('inspect_original' if status!='COMPLETED' else 'poll_original' if resources is None else 'download_original')
    assert len([e for e in jobs._load(root,'one')['events'] if e['kind']=='begin_consumed_before_handoff'])==1


@pytest.mark.parametrize('size,accepted', [((211,374),False),((299,300),False),((300,300),True),((6000,300),True),((6001,300),False)])
def test_seedance_dimensions_are_measured_without_source_mutation(tmp_path,size,accepted):
    from PIL import Image
    path=tmp_path/'supplied.png';Image.new('RGB',size).save(path);original=path.read_bytes()
    if accepted:mcp.validate_image_source_dimensions(path,model='byte-plus-seedance-2-5',mode='element2video')
    else:
        with pytest.raises(ValueError,match='reference_dimensions_invalid'):
            mcp.validate_image_source_dimensions(path,model='byte-plus-seedance-2-5',mode='element2video')
    # The observed constraint is not projected onto another route.
    mcp.validate_image_source_dimensions(path,model='minimax-h3',mode='element2video')
    assert path.read_bytes()==original


def test_receive_identical_original_is_idempotent_and_missing_id_uncertain(fixture_observations,tmp_path):
    root,_,_=begun(tmp_path)
    jobs.receive(root,'one',outcome={})
    assert jobs.attempt_state(root,'one')['status']=='uncertain'
    receipt={'historyId':'original','status':'PENDING'}
    jobs.receive(root,'one',outcome=receipt)
    assert jobs.receive(root,'one',outcome=copy.deepcopy(receipt))['history_id']=='original'
    with pytest.raises(ValueError):jobs.receive(root,'one',outcome={'historyId':'foreign'})
    with pytest.raises(ValueError):jobs.record_status(root,'one',result={'historyId':'foreign','status':'COMPLETED'})
    with pytest.raises(ValueError):jobs.record_status(root,'one',result={'historyId':'original','status':'COMPLETED','capabilityId':'wrong:mode'})


def duplicate_consumed_fixture(root, *, wrong_receipt=False, relative_output=False):
    """Isolated serialized legacy consumed-attempt fixture, never production edits."""
    state=copy.deepcopy(jobs._load(root,'one'));state['attempt_id']='two'
    state['status']='uncertain';state['receipt']=None;state.pop('receipt_sha256',None)
    state['status_observations']=[];state['events']=[]
    # The full-get correction boundary has explicit, frozen native format locks.
    state['frozen']['native']['body']['params']['aspectRatio']='9:16'
    state['frozen']['native']['body']['projectId']='fixture-project'
    if relative_output:state['frozen']['generation_inputs']['output_path']='assets/SYNTHETIC-existing.mp4'
    state['begin_envelope']['arguments']=copy.deepcopy(state['frozen']['native']['body'])
    state['frozen_sha256']=mcp.digest(state['frozen'])
    jobs._event(state,'begin_consumed_before_handoff',envelope_sha256=mcp.digest(state['begin_envelope']))
    jobs._save(root,'two',state)
    if wrong_receipt:
        outcome={'historyId':'owned-original','status':'PENDING'}
        reply={'attempt_id':'two','frozen_sha256':state['frozen_sha256'],
            'request_sha256':state['frozen']['authority']['request_sha256'],
            'begin_envelope_sha256':mcp.digest(state['begin_envelope']),
            'outcome':outcome,'outcome_sha256':mcp.digest(outcome)}
        jobs._write(jobs._path(root,'two').parent/'original-host-reply.json',reply)
        state.update(status='submitted',receipt=outcome,receipt_sha256=mcp.digest(outcome))
        jobs._save(root,'two',state)
    return state


def exact_get(state,history='actual-original'):
    native=state['frozen']['native'];params=native['body']['params']
    return {'historyId':history,'status':'RUNNING','projectId':native['body']['projectId'],
        'capabilityId':native['model']+':'+native['mode'],
        'prompt':params.get('sceneDescription',params.get('prompt'))+'\n',
        'resolution':params['resolution'],'aspectRatio':params['aspectRatio'],'inputImages':[]}


def retained_bytes(root):
    return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_original_history_cannot_belong_to_two_consumed_attempts(fixture_observations,tmp_path):
    root,_,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'owned-original'})
    state=duplicate_consumed_fixture(root)
    before=retained_bytes(root)
    with pytest.raises(ValueError,match='original_history_reused'):
        jobs.resume_original(root,'two',outcome={'historyId':'owned-original'},
            request_sha256=state['frozen']['authority']['request_sha256'])
    assert retained_bytes(root)==before


def test_receive_available_metadata_rejects_stale_prompt_before_writes(fixture_observations,tmp_path):
    root,_,_=begun(tmp_path);before=retained_bytes(root)
    with pytest.raises(ValueError,match='original_identity_mismatch'):
        jobs.receive(root,'one',outcome={'historyId':'foreign','prompt':'another shot'})
    assert retained_bytes(root)==before


def test_resume_audits_wrong_cross_attempt_receipt_without_resubmitting(fixture_observations,tmp_path):
    root,_,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'owned-original'})
    state=duplicate_consumed_fixture(root,wrong_receipt=True);old=retained_bytes(root)
    actual=exact_get(state);digest=state['frozen']['authority']['request_sha256']
    recovered=jobs.resume_original(root,'two',outcome=actual,request_sha256=digest,correct_receipt=True)
    assert recovered['history_id']=='actual-original'
    assert jobs.poll_args(root,'two')['arguments']=={'historyId':'actual-original'}
    assert (root/'openart_mcp/attempts/two/original-host-reply.json').read_bytes()==old['openart_mcp/attempts/two/original-host-reply.json']
    assert jobs._load(root,'two')['frozen']==state['frozen']
    assert len(jobs.list_attempts(root))==2
    assert jobs.resume_original(root,'two',outcome=actual,request_sha256=digest,correct_receipt=True)==recovered
    with pytest.raises(ValueError):jobs.begin(root,'two',authority_fn=execution.prepare_openart_mcp_handoff)


@pytest.mark.parametrize('change',['missing_prompt','missing_capability','missing_images','missing_resolution',
    'different_prompt','different_project','different_aspect','different_model','observed','output','relative_output','unowned','late_owner'])
def test_wrong_receipt_correction_requires_untouched_original_and_actual_binding(fixture_observations,tmp_path,change):
    root,_,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'owned-original'})
    state=duplicate_consumed_fixture(root,wrong_receipt=True,relative_output=change=='relative_output');actual=exact_get(state)
    if change.startswith('missing_'):
        actual.pop({'missing_prompt':'prompt','missing_capability':'capabilityId','missing_images':'inputImages','missing_resolution':'resolution'}[change])
    elif change=='different_prompt':actual['prompt']='another shot'
    elif change=='different_project':actual['projectId']='another-project'
    elif change=='different_aspect':actual['aspectRatio']='16:9'
    elif change=='different_model':actual['capabilityId']='another:model'
    elif change=='observed':state['status_observations']=[{'historyId':'owned-original','status':'PENDING'}];jobs._save(root,'two',state)
    elif change=='output':state['output']={'path':'SYNTHETIC-existing-output'};jobs._save(root,'two',state)
    elif change=='relative_output':
        path=root/state['frozen']['generation_inputs']['output_path'];path.parent.mkdir(exist_ok=True)
        path.write_bytes(b'SYNTHETIC existing original bytes')
    elif change=='unowned':
        original=jobs._load(root,'one');original['receipt']={'historyId':'other'};original['receipt_sha256']=mcp.digest(original['receipt'])
        (jobs._path(root,'one').parent/'original-host-reply.json').unlink();jobs._save(root,'one',original)
    else:
        original=jobs._load(root,'one');original['events'][-1]['observed_at']='2099-01-01T00:00:00+00:00';jobs._save(root,'one',original)
    before=retained_bytes(root)
    with pytest.raises(ValueError):
        jobs.resume_original(root,'two',outcome=actual,request_sha256=state['frozen']['authority']['request_sha256'],correct_receipt=True)
    assert retained_bytes(root)==before


@pytest.mark.parametrize('change',['proof','old_reply','remove_pointer','receipt'])
def test_corrected_receipt_independent_proof_tamper_fails_on_load(fixture_observations,tmp_path,change):
    root,_,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'owned-original'})
    state=duplicate_consumed_fixture(root,wrong_receipt=True);actual=exact_get(state)
    jobs.resume_original(root,'two',outcome=actual,request_sha256=state['frozen']['authority']['request_sha256'],correct_receipt=True)
    if change in {'proof','old_reply'}:
        path=jobs._path(root,'two').parent/('receipt-correction.json' if change=='proof' else 'original-host-reply.json')
        data=jobs._read(path);data['outcome']['prompt']='tampered';jobs._write(path,data)
    else:
        data=jobs._load(root,'two')
        if change=='remove_pointer':data.pop('receipt_correction_sha256')
        else:data['receipt']['historyId']='swapped';data['receipt_sha256']=mcp.digest(data['receipt'])
        jobs._save(root,'two',data)
    before=retained_bytes(root)
    with pytest.raises(ValueError):jobs.resume_original(root,'two')
    assert retained_bytes(root)==before


def test_correct_receipt_crash_replays_exact_audit_without_polling_wrong_id(fixture_observations,tmp_path,monkeypatch):
    root,_,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'owned-original'})
    state=duplicate_consumed_fixture(root,wrong_receipt=True);actual=exact_get(state)
    digest=state['frozen']['authority']['request_sha256'];save=jobs._save
    def interrupt(root,aid,state):
        if state.get('receipt_correction_sha256'):raise KeyboardInterrupt()
        return save(root,aid,state)
    with monkeypatch.context() as crash:
        crash.setattr(jobs,'_save',interrupt)
        with pytest.raises(KeyboardInterrupt):jobs.resume_original(root,'two',outcome=actual,request_sha256=digest,correct_receipt=True)
    before=retained_bytes(root);guide=jobs.resume_original(root,'two')
    assert guide['next_action']['action']=='correct_original_receipt'
    with pytest.raises(ValueError,match='original_correction_pending'):jobs.poll_args(root,'two')
    with pytest.raises(ValueError,match='original_correction_pending'):
        jobs.record_status(root,'two',result={'historyId':'owned-original','status':'PENDING'})
    with pytest.raises(ValueError,match='original_correction_pending'):jobs.download_original(root,'two')
    assert retained_bytes(root)==before
    assert jobs.resume_original(root,'two',outcome=guide['next_action']['outcome'],request_sha256=digest,correct_receipt=True)['history_id']=='actual-original'


@pytest.mark.parametrize('change',[None,'url','role','order','extra'])
def test_returned_frame_metadata_preserves_frozen_order_and_urls(fixture_observations,tmp_path,change):
    root,_,_=begun(tmp_path);state=duplicate_consumed_fixture(root)
    params=state['frozen']['native']['body']['params']
    params.update(startFrame={'url':'https://fixture.invalid/start.png'},endFrame={'url':'https://fixture.invalid/end.png'})
    actual=exact_get(state);actual['inputImages']=[{'role':'start','url':params['startFrame']['url']},{'role':'end','url':params['endFrame']['url']}]
    if change=='url':actual['inputImages'][0]['url']='https://fixture.invalid/other.png'
    elif change=='role':actual['inputImages'][0]['role']='end'
    elif change=='order':actual['inputImages'].reverse()
    elif change=='extra':actual['inputImages'].append(actual['inputImages'][0])
    if change is None:jobs._validate_original_metadata(state,actual,require_binding=True)
    else:
        with pytest.raises(ValueError,match='original_identity_mismatch'):jobs._validate_original_metadata(state,actual,require_binding=True)


@pytest.mark.parametrize('resources,extra',[
    ([{'id':'v','mediaType':'video','url':'https://fixture.invalid/v.mp4'},{'id':'v2','mediaType':'video','url':'https://fixture.invalid/v2.mp4'}],{}),
    ([{'id':'v','mediaType':'video','url':'https://fixture.invalid/v.mp4'},{'id':'i','mediaType':'image','url':'','status':'FAILED'}],{}),
    ([{'id':'v','mediaType':'video','url':'https://fixture.invalid/v.mp4'}],{'resourceCount':2}),
    ([{'id':'i','mediaType':'image','url':'https://fixture.invalid/i.png'}],{'nextStep':{'tool':'paid_continuation'}}),
])
def test_incomplete_or_sheet_only_original_never_downloads(fixture_observations,tmp_path,monkeypatch,resources,extra):
    root,_,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'original'})
    jobs.record_status(root,'one',result={'historyId':'original','status':'COMPLETED','resources':resources,**extra})
    from lib import openart_download
    monkeypatch.setattr(openart_download,'_PinnedHTTPSConnection',lambda *a,**k:pytest.fail('invalid original reached HTTP'))
    with pytest.raises(ValueError):jobs.download_original(root,'one')


def test_collection_requires_original_http_bytes_and_recovers_same_output(fixture_observations,tmp_path,monkeypatch):
    root,inputs,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'original'})
    jobs.record_status(root,'one',result={'historyId':'original','status':'COMPLETED','resources':[{'id':'v','mediaType':'video','url':'https://fixture.invalid/original.mp4'}]})
    from tests.integration.test_openart_first_pass_workflow import real_av_clip
    arbitrary=real_av_clip(tmp_path/'arbitrary.mp4',seconds=1)
    with pytest.raises(ValueError,match='download_receipt_required'):jobs.collect(root,'one',downloaded_path=arbitrary)
    install_fake_download(monkeypatch,jobs,arbitrary)
    download=jobs.download_original(root,'one')
    # Simulate crash after copy/fsync and before journal finalization.
    Path(inputs['output_path']).write_bytes(Path(download['downloaded_path']).read_bytes())
    result=jobs.collect(root,'one',downloaded_path=download['downloaded_path'])
    assert result['status']=='collected'
    assert jobs.collect(root,'one',downloaded_path=download['downloaded_path'])['status']=='collected'
    assert jobs.provenance_record(root,'one')['download_receipt']['resource_url']=='https://fixture.invalid/original.mp4'
    with pytest.raises(ValueError):jobs.qualify_result(root,'one')


def test_bare_self_hashed_marker_cannot_mint_qualification(fixture_observations,tmp_path):
    candidate=mcp.load_profile('pixverseV6','text2video',require='candidate')
    candidate['source']='real'  # local adversarial marker test, never real provider evidence
    q={'provider':'openart_mcp','candidate_sha256':candidate['profile_sha256'],'history_id':'invented'}
    q['qualification_sha256']=mcp.digest(q)
    jobs._write(jobs._state_root()/'mcp-qualifications'/'pixverseV6__text2video.json',q)
    with pytest.raises(ValueError,match='original transport proof'):jobs.qualified_profile('pixverseV6','text2video',candidate)

@pytest.mark.parametrize('mutation',['story_revision','q_reseal','archive_reseal','output_snapshot','native_control'])
def test_successful_fixture_archive_historical_lookup_and_tamper_rejection(fixture_observations,tmp_path,monkeypatch,mutation):
    from lib import production_provenance
    root,_,native=begun(tmp_path)
    jobs.receive(root,'one',outcome={'historyId':'original'})
    jobs.record_status(root,'one',result={'historyId':'original','status':'COMPLETED','creditsCharged':1,
        'resources':[{'id':'v','mediaType':'video','url':'https://fixture.invalid/original.mp4'}]})
    from tests.integration.test_openart_first_pass_workflow import real_av_clip
    media=real_av_clip(tmp_path/'synthetic.mp4',seconds=1)
    install_fake_download(monkeypatch,jobs,media)
    downloaded=jobs.download_original(root,'one')
    jobs.collect(root,'one',downloaded_path=downloaded['downloaded_path'])
    monkeypatch.setattr(jobs,'_ALLOW_FIXTURE_QUALIFICATION',True)
    monkeypatch.setattr(production_provenance,'_ALLOW_OPENART_FIXTURE_PROVENANCE',True)
    qualified=jobs.qualify_result(root,'one')
    assert qualified['source']=='fixture' and qualified['evidence_kind']=='fixture_only'
    assert qualified['production_ready'] is False
    candidate=mcp.load_profile(native['model'],native['mode'],require='candidate')
    qpath=jobs._state_root()/'mcp-fixture-qualifications'/'pixverseV6__text2video.json'
    q=jobs._read(qpath);archive_path=Path(q['archive_path']);archive=jobs._read(archive_path)
    if mutation=='story_revision':
        marker=json.loads((root/'project.json').read_text());marker['story_revision']='later-unrelated-story'
        (root/'project.json').write_text(json.dumps(marker))
        assert jobs.qualified_profile(native['model'],native['mode'],candidate)['source']=='fixture'
    elif mutation=='q_reseal':
        q['original_frozen_sha256']='a'*64
        q['qualification_sha256']=mcp.digest({k:v for k,v in q.items() if k!='qualification_sha256'})
        jobs._write(qpath,q)
        with pytest.raises(ValueError):jobs.qualified_profile(native['model'],native['mode'],candidate)
    elif mutation=='output_snapshot':
        Path(archive['output_snapshot_path']).write_bytes(b'foreign output')
        with pytest.raises(ValueError):jobs.qualified_profile(native['model'],native['mode'],candidate)
    else:
        if mutation=='native_control':archive['provenance']['native']['body']['params']['duration']=True
        else:archive['evidence']['review']['status']='fail'
        jobs._write(archive_path,archive)
        q['archive_sha256']=mcp.digest(archive)
        q['qualification_sha256']=mcp.digest({k:v for k,v in q.items() if k!='qualification_sha256'})
        jobs._write(qpath,q)
        with pytest.raises(ValueError):jobs.qualified_profile(native['model'],native['mode'],candidate)
    monkeypatch.setattr(jobs,'_ALLOW_FIXTURE_QUALIFICATION',False)
    assert jobs.qualified_profile(native['model'],native['mode'],candidate) is None
    assert not (jobs._state_root()/'mcp-qualifications'/'pixverseV6__text2video.json').exists()
    with pytest.raises(ValueError,match='profile_not_ready'):mcp.load_profile(native['model'],native['mode'],require='qualified')


@pytest.mark.parametrize('change', [None, 'missing_asset', 'wrong_bytes', 'wrong_binding_hash', 'wrong_review', 'duplicate_id',
                                    'shared_current', 'shared_wrong_review', 'shared_wrong_role', 'shared_wrong_cast'])
def test_capture_evidence_resolves_pathless_reference_binding_by_asset_id(tmp_path, monkeypatch, change):
    import base64
    from lib import production_request as prep
    from lib.shot_contract import contract_digest, file_sha256, review_digest
    root=tmp_path.resolve();artifacts=root/'artifacts';artifacts.mkdir()
    image=root/'identity.png';image.write_bytes(b'SYNTHETIC immutable reviewed identity')
    review={'review_id':'synthetic-only','reviewer':'Synthetic unit fixture','status':'pass'}
    asset={'id':'identity-one','role':'identity_reference','cast_ids':['one'],
           'path':str(image),'sha256':file_sha256(image),'review':review}
    contract={'assets':[asset],'shots':[]}
    reference={key:copy.deepcopy(asset[key]) for key in ('id','role','cast_ids','sha256')}
    reference['review_sha256']=review_digest(review)
    if change and change.startswith('shared_'):
        from lib import production_boards as boards
        aid = asset['id']
        current = dict(review, review_id='current-start', story_revision='r1',
                       subject_sha256=asset['sha256'], predicates=[])
        shots = [{'shot_id': sid, 'roles': [{'asset_id': aid, 'role': role}]}
                 for sid, role in [('previous', 'end_frame'), ('one', 'start_frame')]]
        pack = {'specification': {'shots': shots}, 'story_revision': 'r1',
                'board_bindings': {aid: {'path': 'identity.png', 'sha256': asset['sha256']}},
                'observations': [{'asset_id': aid, 'roles': ['start_frame'], 'review': current}]}
        (root / boards.ARTIFACT).touch()
        monkeypatch.setattr(boards, 'load_board_pack', lambda root: pack)
        reference['role'] = 'end_frame' if change == 'shared_wrong_role' else 'start_frame'
        if change != 'shared_wrong_review':
            reference['review_sha256'] = review_digest(current)
        if change == 'shared_wrong_cast':
            reference['cast_ids'] = ['foreign']
    elif change=='missing_asset':contract['assets']=[]
    elif change=='duplicate_id':contract['assets'].append(copy.deepcopy(asset))
    elif change=='wrong_bytes':image.write_bytes(b'changed')
    elif change=='wrong_binding_hash':reference['sha256']='f'*64
    elif change=='wrong_review':reference['review_sha256']='f'*64
    packet={'binding':{'references':[reference],'contract_sha256':contract_digest(contract)}}
    compiled={'source_binding':copy.deepcopy(packet['binding'])};preparation={'synthetic':True}
    for name,value in [('shot_contract.json',contract),('compiled_request-one.json',compiled),('preparation_review-one.json',preparation)]:
        (artifacts/name).write_text(json.dumps(value))
    monkeypatch.setattr(prep,'source_packet',lambda *args,**kwargs:copy.deepcopy(packet))
    authority={'shot_id':'one','preparation':{'compiled_sha256':mcp.digest(compiled),'review_sha256':mcp.digest(preparation)},
               'scope':{'evidence':{'path':'creator-approval.txt'}}}
    inputs={'compiled_request_id':'one','preparation_review_id':'one'}
    assert set(reference)=={'id','role','cast_ids','sha256','review_sha256'} and 'path' not in reference
    if change not in (None, 'shared_current'):
        with pytest.raises(mcp.OpenArtMCPError,match='source reference'):
            jobs._capture_evidence(root,inputs,{'input_assets':[]},authority)
        assert not (root/'openart_mcp').exists()
    else:
        captured=jobs._capture_evidence(root,inputs,{'input_assets':[]},authority)
        archived=captured['files']['identity.png']
        assert archived['sha256']==reference['sha256']
        assert base64.b64decode(archived['bytes_base64'])==image.read_bytes()
        assert captured['source_packet']==packet
        assert not (root/'openart_mcp').exists()


@pytest.mark.parametrize('tamper', [None, 'history_id', 'resource_sha256', 'terminal_sha256', 'path', 'sha256', 'bytes', 'unreceipted'])
def test_download_receipt_crash_recovers_without_get(fixture_observations,tmp_path,monkeypatch,tamper):
    root,_,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'original'})
    jobs.record_status(root,'one',result={'historyId':'original','status':'COMPLETED',
        'resources':[{'id':'v','mediaType':'video','url':'https://fixture.invalid/original.mp4'}]})
    source=tmp_path/'synthetic.mp4';source.write_bytes(b'synthetic original bytes')
    install_fake_download(monkeypatch,jobs,source)
    original_save=jobs._save
    def crash(root,aid,state):
        if state.get('download_receipt'):raise KeyboardInterrupt()
        return original_save(root,aid,state)
    with monkeypatch.context() as interrupt:
        interrupt.setattr(jobs,'_save',crash)
        with pytest.raises(KeyboardInterrupt):jobs.download_original(root,'one')
    receipt_path=jobs._path(root,'one').parent/'download-receipt.json'
    if tamper=='unreceipted':receipt_path.unlink()
    elif tamper:
        receipt=jobs._read(receipt_path);receipt[tamper]=0 if tamper=='bytes' else 'foreign'
        jobs._write(receipt_path,receipt)
    from lib import openart_download
    monkeypatch.setattr(openart_download,'collect_output',lambda *a,**k:pytest.fail('recovery must never GET'))
    if tamper:
        with pytest.raises(ValueError):jobs.download_original(root,'one')
        assert not jobs._load(root,'one').get('download_receipt')
    else:
        result=jobs.download_original(root,'one')
        assert jobs.download_original(root,'one')==result
        assert jobs._load(root,'one')['download_receipt']['sha256']==result['sha256']


def test_interrupted_original_receive_replays_retained_exact_reply(fixture_observations,tmp_path,monkeypatch):
    root,_,_=begun(tmp_path); original_save=jobs._save
    reply={'historyId':'original-host-history','status':'PENDING'}
    def interrupt(root,aid,state):
        if state.get('receipt'):raise KeyboardInterrupt()
        return original_save(root,aid,state)
    with monkeypatch.context() as crash:
        crash.setattr(jobs,'_save',interrupt)
        with pytest.raises(KeyboardInterrupt):jobs.receive(root,'one',outcome=reply)
    before={str(p):p.read_bytes() for p in (root/'openart_mcp').rglob('*') if p.is_file()}
    guide=jobs.resume_original(root,'one')
    assert guide['next_action']['action']=='receive_original'
    assert guide['next_action']['outcome']==reply
    assert {str(p):p.read_bytes() for p in (root/'openart_mcp').rglob('*') if p.is_file()}==before
    digest=guide['request_sha256']
    with pytest.raises(ValueError):jobs.resume_original(root,'one',outcome={'historyId':'foreign'},request_sha256=digest)
    recovered=jobs.resume_original(root,'one',outcome=guide['next_action']['outcome'],request_sha256=digest)
    assert recovered['history_id']=='original-host-history'
    assert jobs.resume_original(root,'one',outcome=reply,request_sha256=digest)==recovered
    assert jobs.poll_args(root,'one')['arguments']=={'historyId':'original-host-history'}
    assert len(jobs.list_attempts(root))==1


def test_missing_original_host_reply_blocks_without_writes_or_retry(fixture_observations,tmp_path):
    root,_,_=begun(tmp_path)
    statepath=jobs._path(root,'one');before=statepath.read_bytes()
    guide=jobs.resume_original(root,'one')
    assert guide['next_action']['action']=='blocked_original_host_reply_unavailable'
    assert guide['provider_calls']==guide['reservations']==0
    assert statepath.read_bytes()==before
    with pytest.raises(ValueError):jobs.poll_args(root,'one')
    with pytest.raises(ValueError):jobs.begin(root,'one',authority_fn=execution.prepare_openart_mcp_handoff)


def test_prepared_original_resume_returns_begin_after_exact_revalidation(fixture_observations,tmp_path):
    inputs,_=prepare_project(tmp_path/'prepared');root=Path(inputs['project_dir'])
    jobs.prepare(root,attempt_id='one',generation_inputs=inputs,authority_fn=execution.prepare_openart_mcp_handoff)
    before=jobs._path(root,'one').read_bytes();guide=jobs.resume_original(root,'one')
    assert guide['next_action']['action']=='begin_original'
    assert jobs._path(root,'one').read_bytes()==before
    envelope=jobs.begin(root,'one',authority_fn=execution.prepare_openart_mcp_handoff)
    assert envelope['arguments']==jobs.frozen_request(root,'one')['native']['body']


@pytest.mark.parametrize('tamper',[None,'bytes','resource','terminal'])
def test_original_publish_before_return_recovers_receipt_without_second_get(fixture_observations,tmp_path,monkeypatch,tamper):
    from lib import openart_download
    root,inputs,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'original'})
    jobs.record_status(root,'one',result={'historyId':'original','status':'COMPLETED',
        'resources':[{'id':'v','mediaType':'video','url':'https://fixture.invalid/original.mp4'}]})
    from tests.integration.test_openart_first_pass_workflow import real_av_clip
    source=real_av_clip(tmp_path/'synthetic.mp4',seconds=1)
    install_fake_download(monkeypatch,jobs,source)
    original_collect=openart_download.collect_output
    def publish_then_interrupt(*args,**kwargs):
        original_collect(*args,**kwargs)
        raise KeyboardInterrupt()
    with monkeypatch.context() as crash:
        crash.setattr(openart_download,'collect_output',publish_then_interrupt)
        with pytest.raises(KeyboardInterrupt):jobs.download_original(root,'one')
    state=jobs._load(root,'one');directory=jobs._path(root,'one').parent
    assert not state.get('download_receipt') and (directory/'download-original.mp4').is_file()
    assert (directory/'download-receipt.json').is_file()
    if tamper=='bytes':(directory/'download-original.mp4').write_bytes(b'foreign')
    elif tamper:
        state['status_observations'][-1]['resources'][0]['id']='foreign' if tamper=='resource' else 'v'
        if tamper=='terminal':state['status_observations'][-1]['creditsCharged']=999
        jobs._save(root,'one',state)
    monkeypatch.setattr(openart_download,'collect_output',lambda *a,**k:pytest.fail('original recovery must never download twice'))
    if tamper:
        with pytest.raises(ValueError):jobs.download_original(root,'one')
    else:
        result=jobs.download_original(root,'one')
        assert jobs.collect(root,'one',downloaded_path=result['downloaded_path'])['status']=='collected'
        proof=jobs.provenance_record(root,'one')
        assert proof['download_receipt']['history_id']=='original'
        assert Path(inputs['output_path']).read_bytes()==source.read_bytes()
    assert len(jobs.list_attempts(root))==1


@pytest.mark.parametrize('tamper',[None,'staged_bytes','staged_path'])
def test_original_receipt_before_publish_resumes_verified_staging_without_get(fixture_observations,tmp_path,monkeypatch,tamper):
    from lib import openart_download
    root,_,_=begun(tmp_path);jobs.receive(root,'one',outcome={'historyId':'original'})
    jobs.record_status(root,'one',result={'historyId':'original','status':'COMPLETED',
        'resources':[{'id':'v','mediaType':'video','url':'https://fixture.invalid/original.mp4'}]})
    source=tmp_path/'synthetic.mp4';source.write_bytes(b'synthetic verified original stream')
    install_fake_download(monkeypatch,jobs,source)
    original_collect=openart_download.collect_output
    def interrupt_before_link(*args,**kwargs):
        callback=kwargs['before_publish']
        def retain_then_interrupt(metadata):
            callback(metadata)
            raise KeyboardInterrupt()
        return original_collect(*args,**dict(kwargs,before_publish=retain_then_interrupt))
    with monkeypatch.context() as crash:
        crash.setattr(openart_download,'collect_output',interrupt_before_link)
        with pytest.raises(KeyboardInterrupt):jobs.download_original(root,'one')
    directory=jobs._path(root,'one').parent;receiptpath=directory/'download-receipt.json'
    receipt=jobs._read(receiptpath);staged=Path(receipt['publication_source'])
    assert staged.is_file() and not (directory/'download-original.mp4').exists()
    assert staged.read_bytes()==source.read_bytes()
    if tamper=='staged_bytes':staged.write_bytes(b'foreign')
    if tamper=='staged_path':
        foreign=directory/'arbitrary.mp4';foreign.write_bytes(source.read_bytes())
        receipt['publication_source']=str(foreign);jobs._write(receiptpath,receipt)
    monkeypatch.setattr(openart_download,'collect_output',lambda *a,**k:pytest.fail('staging recovery must never GET'))
    if tamper:
        with pytest.raises(ValueError):jobs.download_original(root,'one')
        assert not (directory/'download-original.mp4').exists()
    else:
        result=jobs.download_original(root,'one')
        assert Path(result['downloaded_path']).read_bytes()==source.read_bytes()
        assert jobs.download_original(root,'one')==result
    assert len(jobs.list_attempts(root))==1

# Synthetic offline host captures use the actual account/list/get schema. No
# personal account responses or production request/settings enter this fixture.
def history_original(tmp_path):
    root = tmp_path/'SYNTHETIC-history-project'; root.mkdir(mode=0o700)
    (root/'project.json').write_text('{}')
    jobs._private_dir(root/'openart_mcp')
    with jobs._lock(root): pass
    params = {'prompt': 'SYNTHETIC exact H3 prompt', 'duration': 5, 'resolution': '720p',
              'videoCount': 1, 'promptExpansionMode': 'off',
              'startFrame': {'id': 'SYNTHETIC-upload', 'url': 'https://fixture.invalid/source.png', 'type': 'image'}}
    account = mcp.account_summary()
    native = {'model': 'fal-h3-max-turbo', 'mode': 'image2video',
              'body': {'model': 'fal-h3-max-turbo', 'mode': 'image2video', 'projectId': 'SYNTHETIC-openart-project', 'params': params},
              'account_binding': {k: account[k] for k in ('uid_sha256', 'account_observation_sha256')},
              'input_assets': [{'role': 'first_frame'}]}
    frozen = {'native': native, 'authority': {'request_sha256': mcp.digest('SYNTHETIC request'),
               'scope': {'phase': 'first_pass'}, 'scope_id': 'SYNTHETIC-scope', 'shot_id': 'SYNTHETIC-shot', 'scope_attempt_index': 1,
               'output_path': str(root/'original.mp4')}, 'generation_inputs': {'output_path': str(root/'original.mp4')}}
    envelope = {'tool': 'mcp__codex_apps__openart_openart_generate_video', 'arguments': copy.deepcopy(native['body'])}
    state = {'attempt_id': 'one', 'status': 'uncertain', 'frozen': frozen, 'frozen_sha256': mcp.digest(frozen),
             'authority_sha256': mcp.digest(frozen['authority']),
             'begin_envelope': envelope, 'receipt': None, 'status_observations': [], 'output': None,
             'events': [{'kind': 'begin_consumed_before_handoff', 'attempt_id': 'one', 'envelope_sha256': mcp.digest(envelope),
                         'observed_at': '2026-11-15T05:11:10.029875+00:00'},
                        {'kind': 'uncertain', 'error': 'SYNTHETIC actual HTTP gateway transport failure'}]}
    jobs._save(root, 'one', state)
    def observation(tool, args, payload):
        return {'tool_name': 'mcp__codex_apps__openart_openart_'+tool, 'arguments': args,
                'result': {'isError': False, 'structuredContent': payload, 'content': [{'type': 'text', 'text': 'SYNTHETIC raw host reply'}]}}
    row = {'id': 'SYNTHETIC-resource', 'historyId': 'SYNTHETIC-original', 'model': native['model'], 'mode': native['mode'],
           'input': copy.deepcopy(params), 'inputImages': [{'role': 'start', 'url': params['startFrame']['url']}],
           'createdAt': 1794719471000, 'sourceType': 'generation', 'mediaType': 'video', 'status': 'completed',
           'url': 'https://fixture.invalid/original.mp4', 'metadata': {'width': 1280, 'height': 720}}
    evidence = {'version': '1.0', 'kind': 'openart_same_original_history', 'project_root': str(root),
                'attempt_id': 'one', 'frozen_sha256': state['frozen_sha256'], 'request_sha256': frozen['authority']['request_sha256'],
                'begin_envelope_sha256': mcp.digest(envelope),
                'account': observation('account_get', {}, copy.deepcopy(mcp.load_account()['data'])),
                'history': observation('creation_list', {'projectId': native['body']['projectId']},
                    {'projectId': native['body']['projectId'], 'hasMore': False, 'items': [row]})}
    return root, state, evidence, observation


def save_history(root, evidence, name='SYNTHETIC-host-history.json'):
    path = root/name; jobs._write(path, evidence)
    return {'path': str(path), 'sha256': jobs._sha(path)}


def test_history_unique_complete_H3_flat_input_adopts_once_with_explicit_provenance(fixture_observations, tmp_path):
    root, original, evidence, _ = history_original(tmp_path)
    # Same history may have multiple output-resource rows; count the original once.
    duplicate = copy.deepcopy(evidence['history']['result']['structuredContent']['items'][0]); duplicate['id'] = 'SYNTHETIC-poster'
    duplicate['mediaType'] = 'image'; duplicate.pop('input')
    evidence['history']['result']['structuredContent']['items'].append(duplicate)
    binding = save_history(root, evidence)
    result = jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
    assert result['history_id'] == 'SYNTHETIC-original' and result['status'] == 'completed'
    retained = jobs._load(root, 'one')
    assert retained['receipt_provenance'] == 'same_original_history_match'
    assert retained['frozen'] == original['frozen'] and retained['events'][:2] == original['events']
    assert not (jobs._path(root, 'one').parent/'original-host-reply.json').exists()
    assert jobs.resume_original(root, 'one')['next_action']['arguments'] == {'historyId': 'SYNTHETIC-original'}
    before = retained_bytes(root)
    assert jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding) == result
    assert retained_bytes(root) == before
    with pytest.raises(ValueError, match='original_consumed'):
        jobs.begin(root, 'one', authority_fn=lambda *_: pytest.fail('no authority re-reservation'))
    attempts = jobs.list_attempts(root)
    assert len(attempts) == 1 and attempts[0]['scope_attempt_index'] == 1


@pytest.mark.parametrize('mutation', ['account', 'workspace', 'project', 'model', 'mode', 'prompt', 'duration', 'resolution',
    'expansion', 'count', 'source_url', 'source_id', 'input_images', 'missing_input', 'missing_duration', 'missing_expansion',
    'missing_count', 'ambiguous', 'truncated', 'skipped_first_page', 'wrong_filter', 'favorite', 'dangling_cursor', 'frozen', 'request', 'reused', 'get_id', 'get_model', 'hash', 'row_conflict'])
def test_history_missing_ambiguous_foreign_or_incomplete_evidence_never_adopts(fixture_observations, tmp_path, mutation):
    root, state, evidence, observe = history_original(tmp_path)
    history = evidence['history']['result']['structuredContent']; row = history['items'][0]
    if mutation == 'account': evidence['account']['result']['structuredContent']['user']['uid'] = 'SYNTHETIC-other'
    elif mutation == 'workspace': history['workspace'] = {'id': 'SYNTHETIC-other-team'}
    elif mutation == 'project': history['projectId'] = 'SYNTHETIC-other'
    elif mutation in {'model', 'mode'}: row[mutation] = 'SYNTHETIC-other'
    elif mutation in {'prompt', 'duration', 'resolution'}: row['input'][mutation] = 'SYNTHETIC-other'
    elif mutation == 'expansion': row['input']['promptExpansionMode'] = 'on'
    elif mutation == 'count': row['input']['videoCount'] = 2
    elif mutation in {'source_url', 'source_id'}: row['input']['startFrame'][mutation.split('_')[1]] = 'SYNTHETIC-other'
    elif mutation == 'input_images': row['inputImages'][0]['url'] = 'https://fixture.invalid/other.png'
    elif mutation == 'missing_input': row.pop('input')
    elif mutation.startswith('missing_'): row['input'].pop({'missing_duration': 'duration', 'missing_expansion': 'promptExpansionMode', 'missing_count': 'videoCount'}[mutation])
    elif mutation == 'ambiguous':
        other = copy.deepcopy(row); other['historyId'] = 'SYNTHETIC-second'; history['items'].append(other)
    elif mutation == 'row_conflict':
        other = copy.deepcopy(row); other['input']['duration'] = 6; history['items'].append(other)
    elif mutation == 'truncated': history.update(hasMore=True, nextCursor='SYNTHETIC-next')
    elif mutation == 'skipped_first_page': evidence['history']['arguments']['cursor'] = 'SYNTHETIC-last-page'
    elif mutation == 'favorite': evidence['history']['arguments']['favorite'] = True
    elif mutation == 'dangling_cursor': history['nextCursor'] = 'unread'
    elif mutation == 'wrong_filter': evidence['history']['arguments']['mediaType'] = 'image'
    elif mutation in {'frozen', 'request'}: evidence[mutation+'_sha256'] = '0'*64
    elif mutation == 'reused':
        other = copy.deepcopy(state); other['attempt_id'] = 'two'; other['receipt'] = {'historyId': row['historyId'], 'status': 'PENDING'}
        other['receipt_sha256'] = mcp.digest(other['receipt']); jobs._save(root, 'two', other)
    elif mutation.startswith('get_'):
        detail = {'historyId': row['historyId'], 'status': 'COMPLETED'}
        detail['historyId' if mutation == 'get_id' else 'model'] = 'SYNTHETIC-other'
        evidence['details'] = [observe('creation_get', {'historyId': row['historyId']}, detail)]
    binding = save_history(root, evidence)
    if mutation == 'hash': binding['sha256'] = '0'*64
    before = retained_bytes(root)
    with pytest.raises(ValueError): jobs.resume_original(root, 'one', request_sha256=state['frozen']['authority']['request_sha256'], history_evidence=binding)
    assert retained_bytes(root) == before
    assert jobs.attempt_state(root, 'one')['history_id'] is None
    assert jobs.attempt_state(root, 'one')['status'] == 'uncertain'


def test_history_actual_cursor_chain_requires_exhaustion_and_unique_id(fixture_observations, tmp_path):
    root, state, evidence, observe = history_original(tmp_path)
    first = evidence['history']['result']['structuredContent']; row = first['items'].pop()
    first.update(hasMore=True, nextCursor='SYNTHETIC-cursor')
    evidence['history_pages'] = [observe('creation_list', {'projectId': first['projectId'], 'cursor': 'SYNTHETIC-cursor'},
        {'projectId': first['projectId'], 'hasMore': False, 'items': [row]})]
    binding = save_history(root, evidence)
    assert jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)['history_id'] == row['historyId']


def test_history_proof_survives_promotion_crash_and_external_receipt_loss(fixture_observations, tmp_path, monkeypatch):
    root, state, evidence, _ = history_original(tmp_path)
    binding = save_history(root, evidence)
    save = jobs._save
    with monkeypatch.context() as crash:
        crash.setattr(jobs, '_save', lambda *args: (_ for _ in ()).throw(RuntimeError('SYNTHETIC promotion interruption')))
        with pytest.raises(RuntimeError): jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
    Path(binding['path']).unlink()
    action = jobs.resume_original(root, 'one')['next_action']
    assert action['action'] == 'receive_original' and 'history_evidence' in action
    assert jobs.resume_original(root, 'one', request_sha256=action['request_sha256'], history_evidence=action['history_evidence'])['history_id'] == 'SYNTHETIC-original'
    assert len([e for e in jobs._load(root, 'one')['events'] if e['kind'] == 'begin_consumed_before_handoff']) == 1


@pytest.mark.parametrize('mutation', ['wrong_cursor', 'filtered_page', 'wrong_project', 'wrong_workspace', 'cycle', 'duplicate_page', 'still_truncated', 'late_ambiguity'])
def test_history_pagination_rejects_broken_or_ambiguous_chain(fixture_observations, tmp_path, mutation):
    root, _, evidence, observe = history_original(tmp_path)
    first = evidence['history']['result']['structuredContent']; row = copy.deepcopy(first['items'][0])
    first.update(hasMore=True, nextCursor='SYNTHETIC-next')
    page = {'projectId': first['projectId'], 'hasMore': False, 'items': []}
    observation = observe('creation_list', {'projectId': first['projectId'], 'cursor': 'SYNTHETIC-next'}, page)
    evidence['history_pages'] = [observation]
    if mutation == 'wrong_cursor': observation['arguments']['cursor'] = 'SYNTHETIC-wrong'
    elif mutation == 'filtered_page': observation['arguments']['favorite'] = True
    elif mutation == 'wrong_project': page['projectId'] = 'SYNTHETIC-wrong'
    elif mutation == 'wrong_workspace': page['workspace'] = {'id': 'SYNTHETIC-wrong'}
    elif mutation == 'duplicate_page': observation['result']['structuredContent'] = copy.deepcopy(first)
    elif mutation == 'still_truncated': page.update(hasMore=True, nextCursor='SYNTHETIC-more')
    elif mutation == 'late_ambiguity':
        row['historyId'] = 'SYNTHETIC-another-matching-original'; page['items'] = [row]
    elif mutation == 'cycle':
        page.update(hasMore=True, nextCursor='SYNTHETIC-next')
        evidence['history_pages'].append(observe('creation_list', {'projectId': first['projectId'], 'cursor': 'SYNTHETIC-next'},
            {'projectId': first['projectId'], 'hasMore': False, 'items': []}))
    binding = save_history(root, evidence); before = retained_bytes(root)
    with pytest.raises(mcp.OpenArtMCPError):
        jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
    assert retained_bytes(root) == before and jobs.attempt_state(root, 'one')['history_id'] is None


def test_history_adoption_follows_normal_same_id_detail_download_and_collection(fixture_observations, tmp_path, monkeypatch):
    from tests.integration.test_openart_first_pass_workflow import real_av_clip
    root, original, evidence, observe = history_original(tmp_path)
    detail = {'historyId': 'SYNTHETIC-original', 'status': 'COMPLETED', 'resources': [
        {'id': 'SYNTHETIC-video', 'mediaType': 'video', 'status': 'COMPLETED', 'url': 'https://fixture.invalid/original.mp4'}]}
    evidence['details'] = [observe('creation_get', {'historyId': 'SYNTHETIC-original'}, detail)]
    jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=save_history(root, evidence))
    assert jobs.resume_original(root, 'one')['next_action']['action'] == 'download_original'
    clip = real_av_clip(tmp_path/'SYNTHETIC-original.mp4', seconds=1)
    install_fake_download(monkeypatch, jobs, clip)
    downloaded = jobs.download_original(root, 'one')
    jobs.collect(root, 'one', downloaded_path=downloaded['downloaded_path'])
    assert jobs.attempt_state(root, 'one')['status'] == 'collected'
    provenance = jobs.provenance_record(root, 'one')
    assert provenance['receipt_provenance'] == 'same_original_history_match'
    assert provenance['history_match_proof']['evidence']['details'][0]['result']['structuredContent'] == detail
    assert jobs._load(root, 'one')['frozen'] == original['frozen']
    assert len(jobs.list_attempts(root)) == 1 and jobs.list_attempts(root)[0]['scope_attempt_index'] == 1


def test_history_exact_but_pre_begin_creation_cannot_be_adopted(fixture_observations, tmp_path):
    root, _, evidence, _ = history_original(tmp_path)
    evidence['history']['result']['structuredContent']['items'][0]['createdAt'] = 1
    binding = save_history(root, evidence); before = retained_bytes(root)
    with pytest.raises(mcp.OpenArtMCPError, match='original_binding_unavailable'):
        jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
    assert retained_bytes(root) == before and jobs.attempt_state(root, 'one')['history_id'] is None


@pytest.mark.parametrize('missing', ['duration', 'promptExpansionMode', 'videoCount', 'input', 'source_id', 'historyId', 'model', 'mode', 'mediaType', 'sourceType'])
def test_history_compatible_incomplete_other_original_stays_ambiguous(fixture_observations, tmp_path, missing):
    root, _, evidence, _ = history_original(tmp_path)
    rows = evidence['history']['result']['structuredContent']['items']
    second = copy.deepcopy(rows[0]); second.update(id='SYNTHETIC-second-resource', historyId='SYNTHETIC-possible-second')
    if missing == 'input': second.pop('input')
    elif missing == 'source_id': second['input']['startFrame'].pop('id')
    elif missing in {'historyId', 'model', 'mode', 'mediaType', 'sourceType'}: second.pop(missing)
    else: second['input'].pop(missing)
    rows.append(second)
    binding = save_history(root, evidence); before = retained_bytes(root)
    with pytest.raises(mcp.OpenArtMCPError, match='original_binding_unavailable'):
        jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
    assert retained_bytes(root) == before and jobs.attempt_state(root, 'one')['history_id'] is None


@pytest.mark.parametrize('excluded', ['pre_begin', 'different_duration', 'different_prompt'])
def test_history_known_contradiction_excludes_other_creation_without_using_time_as_identity(fixture_observations, tmp_path, excluded):
    root, _, evidence, _ = history_original(tmp_path)
    rows = evidence['history']['result']['structuredContent']['items']
    second = copy.deepcopy(rows[0]); second.update(id='SYNTHETIC-other-resource', historyId='SYNTHETIC-other')
    if excluded == 'pre_begin': second['createdAt'] = 1
    elif excluded == 'different_duration': second['input']['duration'] = 10
    else: second['input'].pop('duration'); second['prompt'] = 'SYNTHETIC definitely different prompt'
    rows.append(second)
    binding = save_history(root, evidence)
    assert jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)['history_id'] == 'SYNTHETIC-original'


def test_data_only_history_allows_display_metadata_and_replays(fixture_observations, tmp_path):
    root, _, evidence, observe = history_original(tmp_path)
    first = evidence['history']
    first['tool_name'] = 'mcp__codex_apps__openart_openart_creation_find'
    first['arguments']['limit'] = 50
    page = first['result']['structuredContent']
    row = page['items'].pop()
    row['inputImages'][0]['thumbnailUrl'] = 'https://fixture.invalid/source-thumbnail.png'
    page.update(hasMore=True, nextCursor='SYNTHETIC-next')
    evidence['history_pages'] = [observe('creation_find',
        {'projectId': page['projectId'], 'cursor': 'SYNTHETIC-next'},
        {'projectId': page['projectId'], 'hasMore': False, 'items': [row]})]
    binding = save_history(root, evidence)
    for _ in range(2):
        result = jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
        assert result['history_id'] == row['historyId']
    assert len([e for e in jobs._load(root, 'one')['events'] if e['kind'] == 'same_original_history_matched']) == 1


@pytest.mark.parametrize('field,value', [('favorite', True), ('folderId', None), ('query', 'SYNTHETIC'),
    ('model', 'SYNTHETIC'), ('labelId', 'SYNTHETIC'), ('tool', 'image-to-video')])
def test_response_only_filter_on_later_history_page_rejects(fixture_observations, tmp_path, field, value):
    root, _, evidence, observe = history_original(tmp_path)
    page = evidence['history']['result']['structuredContent']
    page.update(hasMore=True, nextCursor='SYNTHETIC-next')
    evidence['history_pages'] = [observe('creation_list',
        {'projectId': page['projectId'], 'cursor': 'SYNTHETIC-next'},
        {'projectId': page['projectId'], 'hasMore': False, 'items': [], field: value})]
    binding = save_history(root, evidence)
    before = retained_bytes(root)
    with pytest.raises(mcp.OpenArtMCPError, match='original_binding_unavailable'):
        jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
    assert retained_bytes(root) == before


@pytest.mark.parametrize('field', ['model', 'prompt', 'duration', 'source_id', 'thumbnail', 'empty_frames', 'video_frame'])
def test_inconclusive_metadata_does_not_exclude_competing_history(fixture_observations, tmp_path, field):
    root, _, evidence, _ = history_original(tmp_path)
    rows = evidence['history']['result']['structuredContent']['items']
    other = copy.deepcopy(rows[0])
    other.update(id='SYNTHETIC-other', historyId='SYNTHETIC-possible')
    if field == 'duration': other['input']['duration'] = None
    elif field == 'source_id': other['input']['startFrame']['id'] = ''
    elif field == 'thumbnail': other['inputImages'][0]['thumbnailUrl'] = 'https://fixture.invalid/a.png'
    elif field == 'empty_frames': other['inputImages'] = []
    elif field == 'video_frame': other['inputImages'][0]['mediaType'] = 'video'
    else: other[field] = None
    rows.append(other)
    binding = save_history(root, evidence)
    before = retained_bytes(root)
    with pytest.raises(mcp.OpenArtMCPError, match='original_binding_unavailable'):
        jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
    assert retained_bytes(root) == before


@pytest.mark.parametrize('interrupted_write', ['history-match-proof.json', 'state.json'])
def test_pending_history_proof_holds_both_late_reply_and_second_attempt(
        fixture_observations, tmp_path, monkeypatch, interrupted_write):
    root, _, evidence, _ = history_original(tmp_path)
    duplicate_consumed_fixture(root)
    binding = save_history(root, evidence)
    write = jobs._write
    def simulate_disk_full(path, data):
        if path.name == interrupted_write:
            raise OSError('SYNTHETIC disk full')
        write(path, data)
    with monkeypatch.context() as crash:
        crash.setattr(jobs, '_write', simulate_disk_full)
        with pytest.raises(OSError):
            jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
    before = retained_bytes(root)
    with pytest.raises(mcp.OpenArtMCPError, match='receipt_exists'):
        jobs.receive(root, 'one', outcome={'historyId': 'SYNTHETIC-conflict'})
    with pytest.raises(mcp.OpenArtMCPError, match='original_history_reused'):
        jobs.receive(root, 'two', outcome={'historyId': 'SYNTHETIC-original'})
    assert retained_bytes(root) == before
    assert jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'],
                                history_evidence=binding)['history_id'] == 'SYNTHETIC-original'


def test_accepted_legacy_history_keeps_its_exact_reader_without_migration(fixture_observations, tmp_path):
    root, _, evidence, _ = history_original(tmp_path)
    binding = save_history(root, evidence)
    jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'], history_evidence=binding)
    state = jobs._load(root, 'one')
    proof_path = jobs._path(root, 'one').parent / 'history-match-proof.json'
    proof = jobs._read(proof_path)
    assert proof['version'] == '1.1'
    # Recreate a synthetic pre-upgrade retained record with unknown reply metadata.
    evidence['history']['result']['structuredContent']['legacyDisplayField'] = 'SYNTHETIC'
    proof.update(version='1.0', evidence=evidence, evidence_sha256=mcp.digest(evidence))
    jobs._write(proof_path, proof)
    state['history_match_proof_sha256'] = mcp.digest(proof)
    jobs._save(root, 'one', state)
    binding = save_history(root, evidence)
    before = retained_bytes(root)
    assert jobs.resume_original(root, 'one', request_sha256=evidence['request_sha256'],
                                history_evidence=binding)['history_id'] == 'SYNTHETIC-original'
    assert retained_bytes(root) == before
    with pytest.raises(mcp.OpenArtMCPError, match='unsupported project history'):
        jobs._history_match(root, state, evidence)


@pytest.mark.parametrize('mutation', ['valid', 'truncated', 'ambiguous', 'prompt', 'leading', 'metadata',
                                      'unknown_key', 'wrong_url', 'changed_source', 'changed_duration'])
def test_swift_history_saved_png_and_single_terminal_lf(fixture_observations, tmp_path, mutation):
    import base64
    root, state, evidence, _ = history_original(tmp_path)
    source = root/'start.png'
    source.write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII='))
    native = state['frozen']['native']
    native['model'] = native['body']['model'] = 'minimax-h3-swift'
    native['input_assets'][0].update(source_path=str(source), source_sha256=jobs._sha(source))
    params = native['body']['params']
    params['startFrame']['label'] = '0.png'
    params['prompt'] += '\n'
    state['begin_envelope']['arguments'] = copy.deepcopy(native['body'])
    state['frozen_sha256'] = evidence['frozen_sha256'] = mcp.digest(state['frozen'])
    state['events'][0]['envelope_sha256'] = evidence['begin_envelope_sha256'] = mcp.digest(state['begin_envelope'])
    jobs._save(root, 'one', state)
    page = evidence['history']['result']['structuredContent']
    row = page['items'][0]
    saved = row['input'] = copy.deepcopy(params)
    row['model'] = native['model']
    saved['prompt'] = row['prompt'] = params['prompt'][:-1]
    saved['startFrame']['metadata'] = dict(media_type='image', format='png', width=1, height=1,
                                          file_size_bytes=source.stat().st_size)
    if mutation == 'truncated': page.update(hasMore=True, nextCursor='cursor')
    if mutation == 'ambiguous': page['items'].append(dict(row, historyId='another'))
    if mutation == 'prompt': saved['prompt'] += ' '
    if mutation == 'leading': saved['prompt'] = ' ' + saved['prompt']
    if mutation == 'metadata': saved['startFrame']['metadata']['width'] = 2
    if mutation == 'unknown_key': saved['startFrame']['extra'] = True
    if mutation == 'wrong_url': saved['startFrame']['url'] += '/wrong'
    if mutation == 'changed_source': source.write_bytes(source.read_bytes() + b'!')
    if mutation == 'changed_duration': saved['duration'] += 1
    binding = save_history(root,evidence)
    if mutation != 'valid':
        with pytest.raises(ValueError):
            jobs.resume_original(root,'one',request_sha256=evidence['request_sha256'],history_evidence=binding)
        assert jobs._load(root,'one')['status'] == 'uncertain'
        return
    result = jobs.resume_original(root,'one',request_sha256=evidence['request_sha256'],history_evidence=binding)
    assert result['history_id'] == 'SYNTHETIC-original'
    assert jobs._load(root,'one')['frozen'] == state['frozen']
    assert jobs._read(jobs._path(root,'one').parent/'history-evidence.json') == evidence
