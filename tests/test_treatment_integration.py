"""Rollback-isolated SQL Server treatment workflows under the runtime identity."""
import os
import json
from uuid import uuid4
from datetime import datetime,timezone,timedelta
import pytest
from sqlalchemy import select,text
from sqlalchemy.orm import Session
from fastapi import HTTPException
from backend.app.api.dependencies import Principal
from backend.app.api.treatment import create_session,act,CreateSession,Action,sessions,create_profile,ProfileInput
from backend.app.services.treatment_sessions import expire_sessions,transition
from database.db import create_database_engine
from database.models import User,Site,Role,SiteMembership,TreatmentTransition,TreatmentSession,ReadingBatch,DeviceCommand,TreatmentProfile

pytestmark=pytest.mark.skipif(os.getenv('AIWG_RUN_DB_INTEGRATION')!='1',reason='requires configured live SQL Server runtime')

def test_live_treatment_simulation_audit_safety_and_idempotency():
    engine=create_database_engine();connection=engine.connect();transaction=connection.begin();db=Session(bind=connection,expire_on_commit=False)
    try:
        user=User(id=uuid4(),email='treatment-fixture-'+uuid4().hex+'@example.test',email_normalized='treatment-fixture-'+uuid4().hex+'@example.test',password_hash='$argon2id$explicit-fixture-only',display_name='Treatment fixture',is_active=True)
        site=Site(id=uuid4(),name='Treatment rollback fixture',site_type='domestic',timezone_name='UTC');db.add_all([user,site]);db.flush()
        role=db.scalar(select(Role).where(Role.code=='owner'));db.add(SiteMembership(user_id=user.id,site_id=site.id,role_id=role.id));db.flush()
        p=Principal(user,uuid4());key=uuid4()
        from backend.app.services.treatment_engine import teaching_policy
        with pytest.raises(HTTPException) as admin_only:
            create_profile(site.id,ProfileInput(version='fixture',policy=teaching_policy()),p,db)
        assert admin_only.value.status_code==403
        viewer_role=db.scalar(select(Role).where(Role.code=='viewer'))
        viewer_user=User(id=uuid4(),email='viewer-'+uuid4().hex+'@example.test',email_normalized='viewer-'+uuid4().hex+'@example.test',password_hash='$argon2id$explicit-fixture-only',display_name='Viewer software fixture',is_active=True)
        db.add(viewer_user);db.flush()
        db.add(SiteMembership(user_id=viewer_user.id,site_id=site.id,role_id=viewer_role.id));db.flush()
        with pytest.raises(HTTPException) as read_only:
            create_session(site.id,CreateSession(request_key=uuid4(),mode='simulation',scenario='normal'),Principal(viewer_user,uuid4()),db)
        assert read_only.value.status_code==403
        request=CreateSession(request_key=key,mode='simulation',scenario='elevated_turbidity')
        created=create_session(site.id,request,p,db)
        assert created['state']=='treatment_recommended' and created['mode']=='simulation'
        assert len(created['transitions'])==4
        assert create_session(site.id,request,p,db)['id']==created['id']
        with pytest.raises(HTTPException) as conflict:create_session(site.id,CreateSession(request_key=key,mode='simulation',scenario='normal'),p,db)
        assert conflict.value.status_code==409
        with pytest.raises(HTTPException):sessions(uuid4(),50,p,db)
        with pytest.raises(HTTPException):act(site.id,created['id'],Action(request_key=uuid4(),expected_version=0,target='awaiting_authorization',reason='Fixture stale concurrent version'),p,db)
        state=created
        for target in ['awaiting_authorization','treatment_simulated','post_treatment_verification','completed']:
            payload=Action(request_key=uuid4(),expected_version=state['version'],target=target,reason='Explicit simulation workflow fixture')
            state=act(site.id,state['id'],payload,p,db)
            assert act(site.id,state['id'],payload,p,db)['version']==state['version']
        assert state['terminal'] and state['state']=='completed'
        assert all(t['actor_user_id']==user.id for t in state['transitions'])
        assert all(t['reason'] for t in state['transitions'])
        assert db.scalar(select(ReadingBatch.id).where(ReadingBatch.site_id==site.id)) is None
        assert db.scalar(select(DeviceCommand.id).where(DeviceCommand.site_id==site.id)) is None
        for scenario in ['low_water_level','sensor_failure','device_disconnection','elevated_tds','abnormal_ph','normal','emergency_stop']:
            result=create_session(site.id,CreateSession(request_key=uuid4(),mode='simulation',scenario=scenario),p,db)
            if not result['terminal']:
                result=act(site.id,result['id'],Action(request_key=uuid4(),expected_version=result['version'],target='emergency_stop',reason='Stop synthetic scenario fixture'),p,db)
            assert result['terminal']
        timed=create_session(site.id,CreateSession(request_key=uuid4(),mode='simulation',scenario='normal'),p,db)
        row=db.get(TreatmentSession,timed['id']);row.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1);db.flush()
        expire_sessions(db,site.id);db.expire_all()
        assert db.get(TreatmentSession,timed['id']).state=='fault'
        assert db.scalar(select(TreatmentTransition).where(TreatmentTransition.session_id==timed['id'],TreatmentTransition.to_state=='fault')).reason=='treatment_timeout'
        racing=create_session(site.id,CreateSession(request_key=uuid4(),mode='simulation',scenario='normal'),p,db)
        competing=Session(bind=connection,expire_on_commit=False)
        stale=competing.get(TreatmentSession,racing['id'])
        current=db.get(TreatmentSession,racing['id'])
        transition(db,current,'completed',user.id,'First concurrent reviewer',uuid4(),'fixture1')
        with pytest.raises(HTTPException) as lost:
            transition(competing,stale,'completed',user.id,'Competing stale reviewer',uuid4(),'fixture2')
        assert lost.value.status_code==409
        industrial=Site(id=uuid4(),name='Synthetic industrial approval fixture',site_type='industrial',timezone_name='UTC')
        db.add(industrial);db.flush()
        db.add(SiteMembership(site_id=industrial.id,user_id=user.id,role_id=role.id));db.flush()
        # Software test profile only: no assertion of actual industrial limits.
        policy=teaching_policy().model_copy(update={'site_type':'industrial','reference':'Synthetic industrial software fixture, not an operating standard'})
        prof=TreatmentProfile(site_id=industrial.id,version='synthetic-fixture',reviewed_by_user_id=user.id,policy_json=policy.model_dump_json())
        db.add(prof);db.flush()
        pending=create_session(industrial.id,CreateSession(request_key=uuid4(),mode='simulation',scenario='elevated_turbidity',profile_id=prof.id),p,db)
        pending=act(industrial.id,pending['id'],Action(request_key=uuid4(),expected_version=pending['version'],target='awaiting_authorization',reason='Synthetic independent approval test'),p,db)
        with pytest.raises(HTTPException) as self_approval:
            act(industrial.id,pending['id'],Action(request_key=uuid4(),expected_version=pending['version'],target='treatment_simulated',reason='Initiator must not self approve industrial simulation'),p,db)
        assert self_approval.value.status_code==403
        competing.close()


    finally:
        db.close();transaction.rollback();connection.close();engine.dispose()
