"""Pure deterministic treatment policy and simulation-only state machine."""
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

STAGES=['sediment','carbon','uv','pump','relay','valve']
TERMINAL={'completed','fault','emergency_stop'}
TRANSITIONS={
 'idle':{'monitoring','fault','emergency_stop'},
 'monitoring':{'assessment','completed','fault','emergency_stop'},
 'assessment':{'monitoring','treatment_recommended','fault','emergency_stop'},
 'treatment_recommended':{'awaiting_authorization','completed','fault','emergency_stop'},
 'awaiting_authorization':{'treatment_simulated','completed','fault','emergency_stop'},
 'treatment_simulated':{'post_treatment_verification','fault','emergency_stop'},
 'post_treatment_verification':{'completed','fault','emergency_stop'},
 'completed':set(),'fault':set(),'emergency_stop':set(),
}
SCENARIOS=['elevated_turbidity','elevated_tds','abnormal_ph','low_water_level','sensor_failure','device_disconnection','normal','emergency_stop']
UNITS={'ph':'pH','tds':'mg/L','turbidity':'NTU','temperature':'degC','water_level':'m'}

class Limit(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    minimum: float
    maximum: float
    unit: str

class TreatmentPolicy(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    reference: str = Field(min_length=10,max_length=1000)
    site_type: Literal['domestic','industrial']
    min_water_level_m: float = Field(gt=0)
    max_age_seconds: int = Field(default=120,ge=1,le=900)
    device_timeout_seconds: int = Field(default=300,ge=1,le=900)
    max_session_seconds: int = Field(default=120,ge=10,le=900)
    maintenance_max_days: int = Field(default=30,ge=1,le=365)
    trend_alert_per_hour: dict[str,float] = Field(default_factory=dict)
    capabilities: list[Literal['sediment','carbon','uv','pump','relay','valve']]
    limits: dict[str,Limit]


def validate_policy(policy):
    import math
    if any(k not in UNITS or not math.isfinite(v) or v<=0 for k,v in policy.trend_alert_per_hour.items()):
        raise ValueError('invalid_trend_policy')
    for k,r in policy.limits.items():
        if k not in {'ph','tds','turbidity'} or r.unit!=UNITS[k] or r.minimum>r.maximum:
            raise ValueError('invalid_policy_limits')
    if set(policy.limits)!={'ph','tds','turbidity'}:raise ValueError('ph_tds_turbidity_limits_required')
    return policy


def simulation_snapshot(scenario,site_type,now=None):
    if scenario not in SCENARIOS:raise ValueError('unknown_simulation_scenario')
    now=now or datetime.now(timezone.utc)
    values={'ph':7.,'tds':250.,'turbidity':.4,'temperature':25.,'water_level':.8}
    if scenario=='elevated_turbidity':values['turbidity']=8.
    if scenario=='elevated_tds':values['tds']=1800.
    if scenario=='abnormal_ph':values['ph']=10.
    if scenario=='low_water_level':values['water_level']=.05
    readings={k:{'value':v,'unit':UNITS[k],'quality':'sensor_error' if scenario=='sensor_failure' and k=='turbidity' else 'valid','observed_at':now.isoformat(),'calibration_valid':True} for k,v in values.items()}
    return {'source_kind':'simulated','scenario':scenario,'site_type':site_type,'readings':readings,'connected':scenario!='device_disconnection','maintenance_ok':True,'trends':{},'ml':[],'emergency':scenario=='emergency_stop','simulation_notice':'Synthetic scenario inputs only; no measured outcome or purification effectiveness evidence'}


def teaching_policy():
    return TreatmentPolicy(reference='Domestic IS10500 indicative parameter reference; synthetic level cutoff only for teaching',site_type='domestic',min_water_level_m=.15,capabilities=STAGES,limits={'ph':Limit(minimum=6.5,maximum=8.5,unit='pH'),'tds':Limit(minimum=0,maximum=500,unit='mg/L'),'turbidity':Limit(minimum=0,maximum=1,unit='NTU')})


def decide(snapshot,policy,now=None):
    import math
    now=now or datetime.now(timezone.utc)
    blockers=[];assessment=[];recommendations=[];stages={k:'disabled' for k in STAGES}
    if snapshot.get('emergency'):blockers.append('emergency_stop')
    if policy is None: blockers.append('reviewed_site_profile_required')
    elif policy.site_type!=snapshot['site_type']:blockers.append('profile_site_type_mismatch')
    if not snapshot.get('connected'):blockers.append('device_connectivity_loss')
    if not snapshot.get('maintenance_ok'):blockers.append('maintenance_due_or_unknown')
    for code in UNITS:
        row=snapshot.get('readings',{}).get(code)
        if not row or row.get('value') is None:
            blockers.append('missing_'+code);continue
        v=row['value']
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or row.get('quality')!='valid' or row.get('unit')!=UNITS[code]:
            blockers.append('invalid_or_disconnected_'+code);continue
        if (code=='ph' and not 0<=v<=14) or (code in {'tds','turbidity','water_level'} and v<0):
            blockers.append('out_of_domain_'+code);continue
        try:
            age=(now-datetime.fromisoformat(row['observed_at'])).total_seconds()
            if age< -5 or age>(policy.max_age_seconds if policy else 120):blockers.append('stale_or_future_'+code)
        except (ValueError,TypeError):blockers.append('invalid_timestamp_'+code)
        if not row.get('calibration_valid'):blockers.append('calibration_unknown_'+code)
        if code=='water_level' and policy and v<policy.min_water_level_m:blockers.append('low_water_level')
        if policy and code in policy.limits:
            limit=policy.limits[code];abnormal=not limit.minimum<=v<=limit.maximum
            assessment.append({'parameter':code,'value':v,'unit':row['unit'],'status':'abnormal' if abnormal else 'within_reference','minimum':limit.minimum,'maximum':limit.maximum})
            if abnormal:
                if code=='turbidity':
                    recommendations.append({'stage':'sediment' if 'sediment' in policy.capabilities else None,'reason':'Elevated turbidity: inspect particles, sampling and filter condition; consider reviewed sediment prefiltration. Confirm suitability and independently remeasure.','supported':'sediment' in policy.capabilities})
                    if 'sediment' in policy.capabilities:stages['sediment']='recommended'
                else:recommendations.append({'stage':None,'reason':f'Abnormal {code}: sediment, carbon and UV do not establish correction. Seek qualified source-specific treatment review and reference testing.','supported':False})
    if policy:
        for code,threshold in policy.trend_alert_per_hour.items():
            rate=snapshot.get('trends',{}).get(code,{}).get('change_per_hour')
            if rate is not None and math.isfinite(rate) and abs(rate)>threshold:
                recommendations.append({'stage':None,'reason':f'{code} historical rate exceeds the reviewed trend threshold; inspect calibration/source conditions before treatment.','supported':False})
    if blockers:stages={k:'interlocked' for k in STAGES}
    # Trends/validated ML are advisory context; cannot remove safety blockers.
    return {'engine_version':'decision-v1','physical_control_enabled':False,'source_kind':snapshot['source_kind'],'blockers':sorted(set(blockers)),'assessment':assessment,'recommendations':recommendations,'stages':stages,'trends':snapshot.get('trends',{}),'ml_status':'validated_advisory_only' if snapshot.get('ml') else 'model_unavailable','ml_context':snapshot.get('ml',[]),'explanation':'Safety rules precede all recommendations; no treatment effectiveness or drinking-water safety is inferred.','can_simulate':snapshot['source_kind']=='simulated' and not blockers and any(r['supported'] for r in recommendations),'unsupported_conditions':any(not r['supported'] for r in recommendations)}


def next_state(current,target,*,mode,decision,authorized=False):
    if target not in TRANSITIONS.get(current,set()):raise ValueError('invalid_state_transition')
    if target=='treatment_simulated':
        if mode!='simulation':raise ValueError('physical_actuation_disabled')
        if not authorized:raise PermissionError('treatment_authorization_required')
        if not decision['can_simulate'] or decision['blockers'] or decision['unsupported_conditions']:raise ValueError('safety_interlock')
    if target in {'post_treatment_verification','completed'} and decision['blockers'] and current not in {'monitoring','treatment_recommended','awaiting_authorization'}:raise ValueError('safety_interlock')
    return target
