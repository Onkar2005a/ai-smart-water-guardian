"""Synthetic decision fixtures verify software rules, never treatment effectiveness."""
from datetime import datetime,timedelta,timezone
import pytest
from backend.app.services.treatment_engine import *
from backend.app.api.treatment import CreateSession
from uuid import uuid4

@pytest.mark.parametrize('scenario,blocker',[('low_water_level','low_water_level'),('sensor_failure','invalid_or_disconnected_turbidity'),('device_disconnection','device_connectivity_loss'),('emergency_stop','emergency_stop')])
def test_safety_scenarios(scenario,blocker):
    d=decide(simulation_snapshot(scenario,'domestic'),teaching_policy())
    assert blocker in d['blockers'] and not d['can_simulate']
    assert not d['physical_control_enabled']

@pytest.mark.parametrize('scenario',['elevated_tds','abnormal_ph'])
def test_unsupported_treatment_never_recommends_inappropriate_stage(scenario):
    d=decide(simulation_snapshot(scenario,'domestic'),teaching_policy())
    assert d['unsupported_conditions'] and not d['can_simulate']
    assert all(r['stage'] is None for r in d['recommendations'])


def test_turbidity_is_review_only_and_ml_absence_is_supported():
    d=decide(simulation_snapshot('elevated_turbidity','domestic'),teaching_policy())
    assert d['can_simulate'] and d['ml_status']=='model_unavailable'
    assert d['recommendations'][0]['stage']=='sediment'
    with pytest.raises(PermissionError):next_state('awaiting_authorization','treatment_simulated',mode='simulation',decision=d)
    with pytest.raises(ValueError,match='physical_actuation_disabled'):next_state('awaiting_authorization','treatment_simulated',mode='observation',decision=d,authorized=True)
    assert next_state('awaiting_authorization','treatment_simulated',mode='simulation',decision=d,authorized=True)=='treatment_simulated'


def test_state_graph_requires_authorization_and_verification():
    d=decide(simulation_snapshot('elevated_turbidity','domestic'),teaching_policy())
    for a,b in [('monitoring','treatment_simulated'),('treatment_simulated','completed'),('emergency_stop','monitoring'),('fault','monitoring')]:
        with pytest.raises(ValueError):next_state(a,b,mode='simulation',decision=d,authorized=True)
    for a in ['idle','monitoring','assessment','treatment_recommended','awaiting_authorization','treatment_simulated','post_treatment_verification']:
        assert next_state(a,'emergency_stop',mode='simulation',decision=d)=='emergency_stop'


def test_missing_stale_invalid_calibration_maintenance_override_all_ml():
    p=teaching_policy();now=datetime.now(timezone.utc)
    s=simulation_snapshot('elevated_turbidity','domestic',now)
    s['ml']=[{'fixture_advisory':'never bypass safety'}]
    s['readings']['water_level']['value']=None
    s['readings']['ph']['observed_at']=(now-timedelta(minutes=10)).isoformat()
    s['readings']['tds']['calibration_valid']=False
    s['maintenance_ok']=False
    d=decide(s,p,now)
    assert {'missing_water_level','stale_or_future_ph','calibration_unknown_tds','maintenance_due_or_unknown'}<=set(d['blockers'])
    assert not d['can_simulate']


def test_simulation_cannot_bind_live_observation():
    with pytest.raises(ValueError):CreateSession(request_key=uuid4(),mode='simulation',scenario='normal',input_batch_id=uuid4())
    with pytest.raises(ValueError):CreateSession(request_key=uuid4(),mode='observation',scenario='normal',input_batch_id=uuid4())
    assert decide(simulation_snapshot('normal','industrial'),None)['blockers']==['reviewed_site_profile_required']


def test_normal_is_monitoring_not_potability():
    d=decide(simulation_snapshot('normal','domestic'),teaching_policy())
    assert not d['recommendations'] and not d['can_simulate']
    assert not d['physical_control_enabled']

def test_reviewed_trends_can_require_review_without_actuating():
    p=teaching_policy();p.trend_alert_per_hour={'turbidity':1.0}
    snapshot=simulation_snapshot('normal','domestic')
    snapshot['trends']={'turbidity':{'change_per_hour':2.0}}
    decision=decide(snapshot,p)
    assert decision['unsupported_conditions'] and not decision['can_simulate']
    assert 'historical rate' in decision['recommendations'][0]['reason']

def test_timeout_and_emergency_events_latch_software_interlocks():
    from types import SimpleNamespace
    from unittest.mock import Mock
    from uuid import uuid4
    from backend.app.services.treatment_sessions import transition,encode
    decision=decide(simulation_snapshot('elevated_turbidity','domestic'),teaching_policy())
    for target,reason in [('fault','treatment_timeout'),('emergency_stop','manual software stop')]:
        session=SimpleNamespace(id=uuid4(),site_id=uuid4(),state='treatment_simulated',mode='simulation',version=4,decision_json=encode(decision),snapshot_json=encode({'source_kind':'simulated'}))
        db=Mock();db.execute.return_value.rowcount=1
        transition(db,session,target,uuid4(),reason,uuid4(),'fixture')
        event=db.add.call_args_list[0].args[0]
        import json
        saved=json.loads(event.safety_json)['decision']
        assert not saved['can_simulate'] and all(v=='interlocked' for v in saved['stages'].values())
        assert ('emergency_stop' if target=='emergency_stop' else 'treatment_timeout') in saved['blockers']
