"""Integrity tests use explicitly synthetic parser fixtures or real local CWC rows."""
import json
import numpy as np
import pandas as pd
import pytest
from ml.src.train import build_examples, split_examples, regressors, FEATURES, ART, PROJECT_ROOT
from ml.src.infer import predict_features, load_trusted, forecast_history

@pytest.fixture(scope='module')
def examples():
    frame=pd.read_csv(PROJECT_ROOT/'ml/data/processed/cwc_ap_chemical_2021_2025.csv')
    data,_=build_examples(frame,'feature_ph')
    return frame,data

def test_calendar_split_has_strict_target_and_origin_boundaries(examples):
    _,data=examples
    train,valid,test=split_examples(data)
    assert train.target_time.max()<valid.origin.min()
    assert valid.target_time.max()<test.origin.min()
    assert (data.origin<data.target_time).all()
    assert 'target' not in FEATURES and 'horizon_days' not in FEATURES


def test_future_perturbation_does_not_change_past_features(examples):
    frame,original=examples
    altered=frame.copy()
    mask=pd.to_datetime(altered.source_timestamp_naive)>='2024-01-01'
    altered.loc[mask,'feature_ph']=999
    after,_=build_examples(altered,'feature_ph')
    a=original[original.origin<'2024-01-01'].reset_index(drop=True)
    b=after[after.origin<'2024-01-01'].reset_index(drop=True)
    pd.testing.assert_frame_equal(a[FEATURES],b[FEATURES])


def test_seeded_training_reproduces_predictions_and_scaling_is_train_only(examples):
    _,data=examples;train,valid,_=split_examples(data)
    for name in regressors():
        first=regressors()[name].fit(train[FEATURES],train.target)
        second=regressors()[name].fit(train[FEATURES],train.target)
        np.testing.assert_allclose(first.predict(valid[FEATURES]),second.predict(valid[FEATURES]),rtol=0,atol=1e-10)
        np.testing.assert_allclose(first[0].mean_,train[FEATURES].mean())


def test_saved_models_and_output_contract(examples):
    _,data=examples;train,_,test=split_examples(data)
    values={k:float(test.iloc[0][k]) for k in FEATURES}
    for name,est in regressors().items():
        artifact='feature_ph_'+name
        loaded,meta=load_trusted(artifact)
        original=est.fit(train[FEATURES],train.target)
        np.testing.assert_allclose(loaded.predict(test[FEATURES]),original.predict(test[FEATURES]))
        result=predict_features(artifact,values,acknowledge_experimental=True)
        assert result['status']=='experimental' and result['deployment_approved'] is False
        assert result['unit']=='pH' and np.isfinite(result['value'])
        assert len(meta['artifact_sha256'])==64
    for name in ['isolation_forest','local_outlier_factor','one_class_svm']:
        result=predict_features(name,{'feature_ph':7.5,'feature_tds_mg_l':350.0},acknowledge_experimental=True)
        assert result['value'] in [-1,1] and np.isfinite(result['decision_score'])
        assert 'confidence' not in result


def test_reject_missing_invalid_or_unacknowledged_input(examples):
    _,data=examples; values={k:float(data.iloc[0][k]) for k in FEATURES}
    for bad in [{}, {**values,'current':None}, {**values,'current':float('inf')}, {**values,'current':True}, {**values,'extra':1}]:
        with pytest.raises(ValueError):
            predict_features('feature_ph_random_forest',bad,acknowledge_experimental=True)
    with pytest.raises(ValueError): predict_features('feature_ph_random_forest',values)
    with pytest.raises(ValueError): load_trusted('../untrusted')


def test_history_feature_consistency(examples):
    frame,data=examples
    row=data.iloc[-1]
    history=frame[(frame.source_site==row.station)&(pd.to_datetime(frame.source_timestamp_naive)<=row.origin)].sort_values('source_timestamp_naive')
    records=[{'timestamp':r.source_timestamp_naive,'value':float(r.feature_ph)} for r in history.itertuples()]
    result=forecast_history('feature_ph_random_forest',row.station,records,acknowledge_experimental=True)
    expected=predict_features('feature_ph_random_forest',{k:float(row[k]) for k in FEATURES},acknowledge_experimental=True)
    assert result['value']==pytest.approx(expected['value'])
    with pytest.raises(ValueError): forecast_history('feature_ph_random_forest','unknown',records,acknowledge_experimental=True)
    with pytest.raises(ValueError): forecast_history('feature_ph_random_forest',row.station,records[:2],acknowledge_experimental=True)

def test_checksum_mismatch_rejected_before_loading(tmp_path, monkeypatch):
    import shutil
    import ml.src.infer as inference
    name='one_class_svm'
    shutil.copy(ART/f'{name}.json',tmp_path/f'{name}.json')
    (tmp_path/f'{name}.joblib').write_bytes(b'explicitly-invalid-test-artifact')
    monkeypatch.setattr(inference,'ART',tmp_path)
    with pytest.raises(ValueError,match='checksum'):
        inference.load_trusted(name)
