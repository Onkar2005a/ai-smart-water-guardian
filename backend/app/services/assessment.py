"""Deterministic comparisons of one sample batch; never an ML prediction."""
import json
import math
from datetime import datetime, timezone
from pathlib import Path

PROFILE_PATH=Path(__file__).resolve().parents[2]/'config/assessment_profiles.json'

def assess(readings, *, site_type, source_kind, observed_at, profile=None, profiles=None):
    config=profiles if profiles is not None else json.loads(PROFILE_PATH.read_text(encoding='utf-8'))['profiles']
    selected=profile or ('domestic_is10500_reference_v1' if site_type=='domestic' else None)
    policy=config.get(selected)
    if profile and policy is None: raise ValueError('unknown_assessment_profile')
    if policy and policy['site_type']!=site_type: raise ValueError('profile_site_type_mismatch')
    stale=(datetime.now(timezone.utc)-observed_at.replace(tzinfo=observed_at.tzinfo or timezone.utc)).total_seconds()>86400
    rows=[]
    for code in ['ph','tds','turbidity','temperature','water_level']:
        matches=[r for r in readings if r['sensor_code']==code]
        rule=policy['limits'].get(code) if policy else None
        state='insufficient_data'; reason='no_reference_limit'; value=None
        if rule:
            reason='missing_or_ambiguous_reading'
            if len(matches)==1:
                row=matches[0];value=row['value']
                if source_kind=='simulated': reason='simulation_not_assessed'
                elif stale: reason='stale_sample'
                elif row['quality_status']!='valid' or value is None: reason='measurement_not_valid'
                elif row['unit']!=rule['unit']: reason='unit_mismatch'
                elif not math.isfinite(float(value)): reason='nonfinite_measurement'
                else:
                    state='acceptable_measured_parameter' if rule['min']<=float(value)<=rule['max'] else 'abnormal_measured_parameter'
                    reason='within_reference' if state.startswith('acceptable') else 'outside_reference'
        rows.append({'sensor_code':code,'value':value,'status':state,'reason':reason,'reference_limit':rule})
    assessed=[r for r in rows if r['reference_limit']]
    overall='abnormal_measured_parameters' if any(r['status']=='abnormal_measured_parameter' for r in assessed) else 'acceptable_measured_parameters' if assessed and all(r['status']=='acceptable_measured_parameter' for r in assessed) else 'insufficient_data'
    return {'kind':'deterministic_parameter_assessment','profile':selected if policy else None,'profile_title':policy['title'] if policy else 'No applicable reference profile configured','source':policy['source'] if policy else None,'observed_at':observed_at,'source_kind':source_kind,'status':overall,'parameters':rows,'limitations':(policy['limitations'] if policy else ['Industrial assessment requires a reviewed process, discharge route and permit-specific profile'])+['Available sensors cannot certify drinking-water safety; this is not ML output','Samples older than 24 hours and simulated records are not assessed'],'certifies_drinking_water_safety':False}
