"""Transactional treatment-session repository; physical command tables are never written."""
import hashlib,json
from datetime import datetime,timedelta,timezone
from uuid import UUID,uuid4
from sqlalchemy import select,update
from fastapi import HTTPException
from database.models import (TreatmentProfile,TreatmentSession,TreatmentTransition,AuditLog,ReadingBatch,WaterReading,SensorCatalog,Device,FilterAssembly,FilterMaintenance,SensorCalibration,Prediction,ModelVersion)
from backend.app.services.treatment_engine import decide,next_state,TERMINAL,simulation_snapshot,teaching_policy,TreatmentPolicy


def encode(x):return json.dumps(x,sort_keys=True,separators=(',',':'),default=str,allow_nan=False)
def digest(x):return hashlib.sha256(encode(x).encode()).hexdigest()


def profile_for(db,site,profile_id,simulation):
    if profile_id:
        row=db.scalar(select(TreatmentProfile).where(TreatmentProfile.id==profile_id,TreatmentProfile.site_id==site.id))
        if row is None:raise HTTPException(404,'treatment_profile_not_found')
        policy=TreatmentPolicy.model_validate_json(row.policy_json)
        if policy.site_type!=site.site_type:raise HTTPException(422,'profile_site_type_mismatch')
        return policy
    return teaching_policy() if simulation and site.site_type=='domestic' else None


def observation_snapshot(db,site,batch_id,policy,now):
    batch=db.scalar(select(ReadingBatch).where(ReadingBatch.id==batch_id,ReadingBatch.site_id==site.id))
    if batch is None:raise HTTPException(404,'reading_batch_not_found')
    if batch.source_kind=='simulated':raise HTTPException(422,'simulation_cannot_be_observation')
    device=db.get(Device,batch.device_id) if batch.device_id else None
    connected=bool(device and device.status=='active' and device.last_seen_at and 0<=(now-device.last_seen_at).total_seconds()<= (policy.device_timeout_seconds if policy else 300))
    pairs=db.execute(select(WaterReading,SensorCatalog).join(SensorCatalog,SensorCatalog.id==WaterReading.sensor_catalog_id).where(WaterReading.reading_batch_id==batch.id)).all()
    readings={};trends={}
    for r,c in pairs:
        calibration=db.scalar(select(SensorCalibration.id).where(SensorCalibration.device_sensor_id==r.device_sensor_id,SensorCalibration.valid_from<=r.observed_at,SensorCalibration.valid_until>=now)) if r.device_sensor_id else None
        row={'value':float(r.normalized_value) if r.normalized_value is not None else None,'unit':r.normalized_unit,'quality':r.quality_status,'observed_at':r.observed_at.isoformat(),'reading_id':str(r.id),'calibration_valid':calibration is not None}
        if c.code in readings:row['quality']='ambiguous'
        readings[c.code]=row
        if r.device_sensor_id:
            history=db.scalars(select(WaterReading).join(ReadingBatch,ReadingBatch.id==WaterReading.reading_batch_id).where(ReadingBatch.site_id==site.id,ReadingBatch.device_id==batch.device_id,ReadingBatch.source_kind==batch.source_kind,WaterReading.device_sensor_id==r.device_sensor_id,WaterReading.observed_at<r.observed_at,WaterReading.quality_status=='valid').order_by(WaterReading.observed_at.desc()).limit(10)).all()
            if history and row['value'] is not None:
                prior=history[0];elapsed=(r.observed_at-prior.observed_at).total_seconds()
                if prior.normalized_value is not None and elapsed>0:trends[c.code]={'previous_reading_id':str(prior.id),'change_per_hour':(row['value']-float(prior.normalized_value))*3600/elapsed,'advisory_only':True}
    filters=db.scalars(select(FilterAssembly).where(FilterAssembly.device_id==batch.device_id,FilterAssembly.retired_at.is_(None))).all() if batch.device_id else []
    maintenance_ok=bool(filters)
    for f in filters:
        event=db.scalar(select(FilterMaintenance).where(FilterMaintenance.filter_assembly_id==f.id).order_by(FilterMaintenance.performed_at.desc()))
        if event is None or not 0<=(now-event.performed_at).total_seconds()<=(policy.maintenance_max_days if policy else 30)*86400:maintenance_ok=False
    ml=db.execute(select(Prediction,ModelVersion).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.site_id==site.id,Prediction.input_reading_batch_id==batch.id,ModelVersion.status=='validated').order_by(Prediction.generated_at.desc()).limit(5)).all()
    return {'source_kind':batch.source_kind,'site_type':site.site_type,'batch_id':str(batch.id),'device_id':str(batch.device_id) if batch.device_id else None,'readings':readings,'connected':connected,'maintenance_ok':maintenance_ok,'trends':trends,'ml':[{'prediction_id':str(p.id),'model_name':m.model_name,'model_version':m.version,'output_kind':p.output_kind,'predicted_value':float(p.predicted_value) if p.predicted_value is not None else None,'predicted_label':p.predicted_label,'limitations':p.limitations,'advisory_only':True} for p,m in ml],'emergency':False}


def output(db,s):
    events=db.scalars(select(TreatmentTransition).where(TreatmentTransition.session_id==s.id,TreatmentTransition.site_id==s.site_id).order_by(TreatmentTransition.sequence)).all()
    return {'id':s.id,'site_id':s.site_id,'mode':s.mode,'scenario':s.scenario,'state':s.state,'version':s.version,'terminal':s.is_terminal,'initiated_by_user_id':s.initiated_by_user_id,'expires_at':s.expires_at,'created_at':s.created_at,'snapshot':json.loads(s.snapshot_json),'decision':json.loads(s.decision_json),'physical_control_enabled':False,'transitions':[{'sequence':e.sequence,'from_state':e.from_state,'to_state':e.to_state,'reason':e.reason,'actor_user_id':e.actor_user_id,'occurred_at':e.occurred_at,'evidence':json.loads(e.safety_json)} for e in events]}


def transition(db,s,target,actor,reason,key,request_hash,*,authorized=False,decision=None,evidence_snapshot=None):
    decision=decision or json.loads(s.decision_json)
    if target in {'fault','emergency_stop'}:
        decision=dict(decision)
        code='emergency_stop' if target=='emergency_stop' else 'treatment_timeout' if reason=='treatment_timeout' else 'software_fault'
        decision['blockers']=sorted(set(decision['blockers']+[code]))
        decision['stages']={k:'interlocked' for k in decision['stages']}
        decision['can_simulate']=False
    next_state(s.state,target,mode=s.mode,decision=decision,authorized=authorized)
    old=s.state;version=s.version
    changed=db.execute(update(TreatmentSession).where(TreatmentSession.id==s.id,TreatmentSession.site_id==s.site_id,TreatmentSession.version==version).values(state=target,version=version+1,is_terminal=target in TERMINAL,decision_json=encode(decision),updated_at=datetime.now(timezone.utc)).execution_options(synchronize_session=False))
    if changed.rowcount!=1:raise HTTPException(409,'concurrent_treatment_update')
    db.add(TreatmentTransition(session_id=s.id,site_id=s.site_id,sequence=version+1,from_state=old,to_state=target,actor_user_id=actor,reason=reason,request_key=key,request_hash=request_hash,safety_json=encode({'decision':decision,'snapshot':evidence_snapshot or json.loads(s.snapshot_json)})))
    db.add(AuditLog(actor_user_id=actor,site_id=s.site_id,action='treatment.'+target,resource_type='treatment_session',resource_id=str(s.id),details_json=encode({'mode':s.mode,'reason':reason,'version':version+1,'physical_control_enabled':False})))
    db.flush();db.expire(s);db.refresh(s)


def expire_sessions(db,site_id=None):
    now=datetime.now(timezone.utc)
    query=select(TreatmentSession).where(TreatmentSession.is_terminal==False,TreatmentSession.expires_at<=now)
    if site_id:query=query.where(TreatmentSession.site_id==site_id)
    for s in db.scalars(query.limit(100)).all():
        try:
            transition(db,s,'fault',None,'treatment_timeout',uuid4(),'system_timeout')
            db.commit()
        except HTTPException:db.rollback()
