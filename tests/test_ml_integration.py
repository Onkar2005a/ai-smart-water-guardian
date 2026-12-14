"""Registry and site guards; fixture models/data are software fixtures only."""
import hashlib
import json
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import joblib
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from backend.app.services.model_registry import CentralModelRegistry, ModelEntry
from backend.app.services.predictions import ModelArtifactError, SqlAlchemyPredictionRepository
from backend.app.services.assessment import assess
from backend.app.api.dependencies import get_db, get_current_principal, Principal
from backend.app.core.config import Settings
from backend.app.main import create_app
from database.models import User, Site, ReadingBatch


def test_cwc_remains_blocked_even_when_experimental_flag_enabled():
    r=CentralModelRegistry()
    assert len(r.entries)==9
    for e in r.entries:
        assert 'dataset_reuse_unconfirmed' in r.blockers(e,True)
        assert r.load(e.name,e.version,experimental=True) is None
        assert r.load_validated(e.name,e.version) is None
    assert r.load('absent') is None


def fixture_registry(tmp_path):
    # An independent synthetic software fixture, not a licensed CWC artifact.
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import OneClassSVM
    import pandas as pd
    model=make_pipeline(StandardScaler(),OneClassSVM()).fit(pd.DataFrame({'feature_ph':[7.,7.1,7.2],'feature_tds_mg_l':[100.,110.,120.]}))
    joblib.dump(model,tmp_path/'fixture.joblib')
    e=CentralModelRegistry().entries[0].model_dump()
    from importlib.metadata import version
    e.update(name='fixture',artifact='fixture.joblib',task='anomaly',status='experimental',features=['feature_ph','feature_tds_mg_l'],checksum=hashlib.sha256((tmp_path/'fixture.joblib').read_bytes()).hexdigest(),license_authorized=True,license_evidence='Synthetic parser fixture only',dataset={'checksum':'fixture-only','name':'software fixture'},package_versions={k:version(k) for k in ['scikit-learn','numpy']})
    p=tmp_path/'registry.json';p.write_text(json.dumps({'schema_version':1,'models':[e]}))
    return CentralModelRegistry(p,tmp_path),p,e


def test_integrity_compatibility_and_experimental_gate(tmp_path):
    r,p,e=fixture_registry(tmp_path)
    assert r.load('fixture') is None
    assert r.load('fixture',experimental=True).predictor.predict({'feature_ph':7.,'feature_tds_mg_l':100.})['output_kind']=='anomaly'
    for data in [{}, {'feature_ph':None,'feature_tds_mg_l':1.}, {'feature_ph':15.,'feature_tds_mg_l':1.}, {'feature_ph':7.,'feature_tds_mg_l':-1.}]:
        with pytest.raises(ValueError):r.load('fixture',experimental=True).predictor.predict(data)
    (tmp_path/'fixture.joblib').write_bytes(b'corrupt fixture')
    with pytest.raises(ModelArtifactError):r.load('fixture',experimental=True)
    e['artifact']='../outside.joblib';p.write_text(json.dumps({'schema_version':1,'models':[e]}))
    with pytest.raises(ModelArtifactError):CentralModelRegistry(p,tmp_path).load('fixture',experimental=True)


def test_status_and_rights_are_independent(tmp_path):
    r,_,_=fixture_registry(tmp_path);e=r.entries[0]
    e.status='retired';assert 'model_retired' in r.blockers(e,True)
    e.status='validated';e.license_authorized=False;assert r.load_validated('fixture') is None
    e.license_authorized=True;e.task='forecast';e.baseline_approved=False
    assert 'baseline_performance_not_approved' in r.blockers(e,True)
    e.package_versions['numpy']='incompatible';e.task='anomaly'
    with pytest.raises(ModelArtifactError):r.load_validated('fixture')


def readings(ph=7.0):
    return [{'sensor_code':k,'value':v,'unit':u,'quality_status':'valid'} for k,v,u in [('ph',ph,'pH'),('tds',100.,'mg/L'),('turbidity',.5,'NTU')]]


def test_deterministic_assessment_never_certifies_safety():
    args=dict(site_type='domestic',source_kind='hardware',observed_at=datetime.now(timezone.utc))
    r=assess(readings(),**args)
    assert r['status']=='acceptable_measured_parameters' and not r['certifies_drinking_water_safety']
    assert assess(readings(9.),**args)['status']=='abnormal_measured_parameters'
    assert assess([],**args)['status']=='insufficient_data'
    assert assess(readings(),**{**args,'source_kind':'simulated'})['status']=='insufficient_data'
    assert assess(readings(),**{**args,'observed_at':datetime.now(timezone.utc)-timedelta(days=2)})['status']=='insufficient_data'
    assert assess(readings(),**{**args,'site_type':'industrial'})['status']=='insufficient_data'
    with pytest.raises(ValueError):assess(readings(),**args,profile='unreviewed')
    duplicate=readings()+[readings()[0]]
    assert assess(duplicate,**args)['status']=='insufficient_data'


def test_prediction_repository_enforces_registered_version_and_site_batch():
    db=Mock();db.scalar.return_value=None
    repo=SqlAlchemyPredictionRepository(db)
    with pytest.raises(ValueError,match='validated'):repo.persist(site_id=uuid4(),model_name='fixture',model_version='1',result={},provenance={})
    db.scalar.side_effect=[SimpleNamespace(id=uuid4()),None]
    with pytest.raises(ValueError,match='requested site'):repo.persist(site_id=uuid4(),model_name='fixture',model_version='1',result={},provenance={'input_reading_batch_id':uuid4()})
    db.commit.assert_not_called()


def test_site_scoped_registry_and_inference_http():
    site_id,batch_id=uuid4(),uuid4()
    user=User(id=uuid4(),is_active=True)
    class DB:
        role='viewer'
        def scalars(self,q):return []
        def scalar(self,q):
            params=q.compile().params
            if site_id not in params.values():return None
            if 'FROM roles' in str(q):return self.role
            if 'FROM reading_batches' in str(q):return ReadingBatch(id=batch_id,site_id=site_id,source_kind='imported')
            return None
    config=Settings(database_url='mssql+pyodbc://fixture:fixture@localhost/AIWaterGuardian?driver=ODBC+Driver+18+for+SQL+Server',jwt_secret_key='explicit-test-fixture-key-32-bytes-only')
    app=create_app(config,engine=create_engine(config.database_url.get_secret_value()))
    database=DB()
    app.dependency_overrides[get_db]=lambda:database
    app.dependency_overrides[get_current_principal]=lambda:Principal(user,uuid4())
    with TestClient(app) as c:
        base = f'/api/v1/sites/{site_id}'
        for role in ('viewer', 'operator', 'owner'):
            database.role = role
            catalog = c.get(base + '/models')
            assert catalog.status_code == 200
            assert catalog.json()['items'] == catalog.json()['comparison'] == []
            assert not catalog.json()['experimental_enabled']
            for path in ('/treatment-sessions', '/treatment-profiles'):
                assert c.get(base + path).status_code == 403
            assert c.post(base + '/treatment-sessions', json={
                'mode': 'simulation', 'request_key': str(uuid4()), 'scenario': 'normal'
            }).status_code == 403
            assert c.post(base + f'/treatment-sessions/{uuid4()}/transitions', json={
                'request_key': str(uuid4()), 'expected_version': 0,
                'target': 'completed', 'reason': 'test'
            }).status_code == 403
        database.role = 'viewer'
        assert c.get(f'/api/v1/sites/{uuid4()}/models').status_code==404
        body={'model_name':'one_class_svm','model_version':'exploratory-v1','feature_schema_version':'cwc-offline-v1','features':{'feature_ph':7.,'feature_tds_mg_l':100.},'input_reading_batch_id':str(batch_id),'dataset_checksum':'fixture','input_context':'historical_manual'}
        assert c.post(f'/api/v1/sites/{site_id}/predictions/infer',json=body).status_code==403
        assert c.post(f'/api/v1/sites/{site_id}/predictions/infer',json={**body,'features':{'x':True}}).status_code==422
        database.role='operator'
        response=c.post(f'/api/v1/sites/{site_id}/predictions/infer',json=body)
        assert response.status_code==200
        assert response.json()['status']=='model_unavailable'
        assert 'dataset_reuse_unconfirmed' in response.json()['reasons']
        assert c.post(f'/api/v1/sites/{site_id}/predictions/infer',json={**body,'experimental':True}).status_code==403

def test_prediction_repository_persists_only_authorized_version():
    db=Mock(); model_id=uuid4(); site_id=uuid4(); batch_id=uuid4()
    db.scalar.side_effect=[SimpleNamespace(id=model_id),batch_id]
    def flush():
        for call in db.add.call_args_list:
            row=call.args[0]
            if hasattr(row,'generated_at'):row.id=uuid4()
    db.flush.side_effect=flush
    repo=SqlAlchemyPredictionRepository(db)
    result=repo.persist(site_id=site_id,model_name='independent-software-fixture',model_version='fixture-v1',result={'output_kind':'numeric','predicted_value':7.,'predicted_unit':'pH'},provenance={'input_reading_batch_id':batch_id})
    assert result is not None
    saved=db.add.call_args_list[0].args[0]
    assert saved.site_id==site_id and saved.model_version_id==model_id
    assert saved.confidence is None
    db.commit.assert_called_once()

def test_reviewed_input_provenance_binding(tmp_path):
    r,_,_=fixture_registry(tmp_path);e=r.entries[0]
    site,batch=uuid4(),uuid4(); features={'feature_ph':7.0,'feature_tds_mg_l':100.0}
    assert not r.input_authorized(e,site,batch,features)
    digest=hashlib.sha256(json.dumps(features,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    e.authorized_inputs=[{'site_id':str(site),'batch_id':str(batch),'features_sha256':digest}]
    assert r.input_authorized(e,site,batch,features)
    assert 'authorized_inputs' not in r.catalog()[0]
    assert not r.input_authorized(e,uuid4(),batch,features)
    assert not r.input_authorized(e,site,batch,{**features,'feature_ph':8.0})
