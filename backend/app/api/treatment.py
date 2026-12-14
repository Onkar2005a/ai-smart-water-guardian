"""Recommendations, auditable session actions and isolated simulations only."""
import json
from datetime import datetime,timedelta,timezone
from typing import Literal
from uuid import UUID,uuid4
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,ConfigDict,Field,model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend.app.api.dependencies import Principal,get_current_principal,get_db,require_site_role,require_admin
from backend.app.services.treatment_engine import TreatmentPolicy,validate_policy,decide,SCENARIOS,TERMINAL
from backend.app.services.treatment_sessions import encode,digest,profile_for,observation_snapshot,simulation_snapshot,transition,output,expire_sessions
from database.models import TreatmentProfile,TreatmentSession,TreatmentTransition,Site,AuditLog

def require_technical_access(site_id: UUID, principal: Principal = Depends(get_current_principal),
                             db: Session = Depends(get_db)) -> None:
    """The technical workspace requires both tenant visibility and a global grant."""
    require_site_role(db, principal, site_id, {'viewer', 'operator'})
    require_admin(principal, db)


router = APIRouter(tags=['treatment decisions'], dependencies=[Depends(require_technical_access)])

class CreateSession(BaseModel):
    model_config=ConfigDict(extra='forbid')
    request_key:UUID
    mode:Literal['observation','simulation']
    scenario:Literal['elevated_turbidity','elevated_tds','abnormal_ph','low_water_level','sensor_failure','device_disconnection','normal','emergency_stop']|None=None
    input_batch_id:UUID|None=None
    profile_id:UUID|None=None
    @model_validator(mode='after')
    def isolation(self):
        if self.mode=='simulation' and (not self.scenario or self.input_batch_id):raise ValueError('simulation_requires_scenario_without_observation_batch')
        if self.mode=='observation' and (not self.input_batch_id or self.scenario):raise ValueError('observation_requires_batch_without_scenario')
        return self

class Action(BaseModel):
    model_config=ConfigDict(extra='forbid')
    request_key:UUID
    expected_version:int=Field(ge=0)
    target:Literal['awaiting_authorization','treatment_simulated','post_treatment_verification','completed','emergency_stop']
    reason:str=Field(min_length=3,max_length=500)

class ProfileInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:str=Field(min_length=1,max_length=64)
    policy:TreatmentPolicy


def get_site(db,site_id):
    site=db.get(Site,site_id)
    if site is None:raise HTTPException(404,'site_not_found')
    return site

@router.get('/sites/{site_id}/treatment-profiles')
def profiles(site_id:UUID,principal:Principal=Depends(get_current_principal),db:Session=Depends(get_db)):
    require_site_role(db,principal,site_id,{'viewer','operator'})
    return [{'id':p.id,'version':p.version,'reviewed_by_user_id':p.reviewed_by_user_id,'policy':json.loads(p.policy_json)} for p in db.scalars(select(TreatmentProfile).where(TreatmentProfile.site_id==site_id))]

@router.post('/sites/{site_id}/treatment-profiles',status_code=201)
def create_profile(site_id:UUID,payload:ProfileInput,principal:Principal=Depends(get_current_principal),db:Session=Depends(get_db)):
    require_site_role(db,principal,site_id,{'operator'});require_admin(principal,db)
    site=get_site(db,site_id)
    try:validate_policy(payload.policy)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    if site.site_type!=payload.policy.site_type:raise HTTPException(422,'profile_site_type_mismatch')
    p=TreatmentProfile(site_id=site_id,version=payload.version,reviewed_by_user_id=principal.user.id,policy_json=encode(payload.policy.model_dump()))
    db.add(p);db.add(AuditLog(actor_user_id=principal.user.id,site_id=site_id,action='treatment_profile.reviewed',resource_type='treatment_profile',details_json=encode(payload.model_dump(mode='json'))))
    try:db.commit()
    except IntegrityError as exc:db.rollback();raise HTTPException(409,'profile_version_exists') from exc
    db.refresh(p);return {'id':p.id,'version':p.version,'physical_control_enabled':False}

@router.get('/sites/{site_id}/treatment-sessions')
def sessions(site_id:UUID,limit:int=50,principal:Principal=Depends(get_current_principal),db:Session=Depends(get_db)):
    require_site_role(db,principal,site_id,{'operator','viewer'})
    if not 1<=limit<=100:raise HTTPException(422,'limit_out_of_range')
    return [output(db,s) for s in db.scalars(select(TreatmentSession).where(TreatmentSession.site_id==site_id).order_by(TreatmentSession.created_at.desc()).limit(limit))]

@router.post('/sites/{site_id}/treatment-sessions',status_code=201)
def create_session(site_id:UUID,payload:CreateSession,principal:Principal=Depends(get_current_principal),db:Session=Depends(get_db)):
    require_site_role(db,principal,site_id,{'operator'})
    h=digest(payload.model_dump(mode='json'))
    existing=db.scalar(select(TreatmentSession).where(TreatmentSession.site_id==site_id,TreatmentSession.request_key==payload.request_key))
    if existing:
        if existing.request_hash!=h:raise HTTPException(409,'idempotency_key_payload_conflict')
        return output(db,existing)
    expire_sessions(db,site_id)
    site=get_site(db,site_id);simulation=payload.mode=='simulation';now=datetime.now(timezone.utc)
    policy=profile_for(db,site,payload.profile_id,simulation)
    snapshot=simulation_snapshot(payload.scenario,site.site_type,now) if simulation else observation_snapshot(db,site,payload.input_batch_id,policy,now)
    snapshot['policy']=policy.model_dump() if policy else None
    decision=decide(snapshot,policy,now)
    s=TreatmentSession(id=uuid4(),site_id=site_id,profile_id=payload.profile_id,input_batch_id=payload.input_batch_id,initiated_by_user_id=principal.user.id,request_key=payload.request_key,request_hash=h,mode=payload.mode,scenario=payload.scenario,state='idle',version=0,is_terminal=False,snapshot_json=encode(snapshot),decision_json=encode(decision),expires_at=now+timedelta(seconds=policy.max_session_seconds if policy else 120))
    db.add(s)
    try:
        db.flush()
        db.add(TreatmentTransition(session_id=s.id,site_id=site_id,sequence=0,from_state=None,to_state='idle',actor_user_id=principal.user.id,reason='simulation_created' if simulation else 'observation_review_created',request_key=uuid4(),request_hash=h,safety_json=encode({'snapshot':snapshot,'decision':decision})))
        for target in ['monitoring','assessment','emergency_stop' if snapshot.get('emergency') else 'fault' if decision['blockers'] else 'treatment_recommended' if decision['recommendations'] else 'monitoring']:
            transition(db,s,target,principal.user.id,'automatic_assessment_'+target,uuid4(),h)
        db.commit()
    except IntegrityError as exc:db.rollback();raise HTTPException(409,'active_or_duplicate_treatment_session') from exc
    return output(db,s)

@router.post('/sites/{site_id}/treatment-sessions/{session_id}/transitions')
def act(site_id:UUID,session_id:UUID,payload:Action,principal:Principal=Depends(get_current_principal),db:Session=Depends(get_db)):
    role=require_site_role(db,principal,site_id,{'operator'})
    s=db.scalar(select(TreatmentSession).where(TreatmentSession.id==session_id,TreatmentSession.site_id==site_id))
    if s is None:raise HTTPException(404,'treatment_session_not_found')
    h=digest(payload.model_dump(mode='json'))
    duplicate=db.scalar(select(TreatmentTransition).where(TreatmentTransition.session_id==s.id,TreatmentTransition.request_key==payload.request_key))
    if duplicate:
        if duplicate.request_hash!=h:raise HTTPException(409,'idempotency_key_payload_conflict')
        return output(db,s)
    now=datetime.now(timezone.utc)
    if not s.is_terminal and now>=s.expires_at:
        transition(db,s,'fault',None,'treatment_timeout',uuid4(),'system_timeout');db.commit()
        raise HTTPException(409,'treatment_timeout')
    if s.version!=payload.expected_version:raise HTTPException(409,'concurrent_treatment_update')
    site=get_site(db,site_id)
    authorized=role in {'admin','owner'}
    if payload.target=='treatment_simulated' and (not authorized or (site.site_type=='industrial' and principal.user.id==s.initiated_by_user_id)):
        raise HTTPException(403,'independent_treatment_authorization_required')
    snapshot=json.loads(s.snapshot_json)
    policy=TreatmentPolicy.model_validate(snapshot['policy']) if snapshot.get('policy') else None
    decision=decide(snapshot,policy,now)
    if s.mode=='observation':
        snapshot=observation_snapshot(db,site,s.input_batch_id,policy,now)
        snapshot['policy']=policy.model_dump() if policy else None
        decision=decide(snapshot,policy,now)
    target=payload.target
    reason=payload.reason
    if decision['blockers'] and target!='emergency_stop':target='fault';reason='safety_recheck_failed: '+','.join(decision['blockers'])
    try:
        transition(db,s,target,principal.user.id,reason,payload.request_key,h,authorized=authorized,decision=decision,evidence_snapshot=snapshot)
        db.commit()
    except PermissionError as exc:db.rollback();raise HTTPException(403,str(exc)) from exc
    except ValueError as exc:db.rollback();raise HTTPException(409,str(exc)) from exc
    except IntegrityError as exc:db.rollback();raise HTTPException(409,'duplicate_or_concurrent_transition') from exc
    return output(db,s)
