"""Trusted local exploratory artifact inference; not connected to FastAPI."""
import argparse
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from ml.src.preprocess import sha256_file
from ml.src.features import validate_numeric_features
from ml.src.train import ART, FEATURES


def load_trusted(name: str):
    if not name or any(c not in 'abcdefghijklmnopqrstuvwxyz_0123456789' for c in name):
        raise ValueError('Invalid artifact name')
    path=ART/f'{name}.joblib'
    metadata=json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
    if metadata['artifact_sha256'] != sha256_file(path):
        raise ValueError('Artifact checksum mismatch')
    # A checksum is an integrity check, not trust proof. Only this local directory is accepted.
    return joblib.load(path), metadata


def predict_features(name: str, values: dict, *, acknowledge_experimental: bool = False):
    if not acknowledge_experimental:
        raise ValueError('Explicit experimental-use acknowledgement required')
    model,meta=load_trusted(name)
    keys=meta['feature_names']
    validate_numeric_features(values,keys,meta.get('target'))
    if set(values)!=set(keys):
        raise ValueError('Feature schema mismatch: missing or unexpected fields')
    if any(isinstance(values[k],bool) or not isinstance(values[k],(int,float)) for k in keys):
        raise ValueError('Features must be finite numeric values')
    arr=np.array([values[k] for k in keys],dtype=float)
    if not np.isfinite(arr).all():
        raise ValueError('Missing or nonfinite feature value')
    if meta.get('task')=='unsupervised_anomaly':
        if not 0<=values['feature_ph']<=14 or values['feature_tds_mg_l']<0:
            raise ValueError('Input outside broad measurement domain')
    else:
        if any(not -1<=values[k]<=1 for k in ['month_sin','month_cos']):
            raise ValueError('Invalid month encoding')
        if values['std3']<0:
            raise ValueError('Invalid rolling standard deviation')
        if any(values[k]<0 for k in ['current','lag1','lag2','mean3','station_past_mean']):
            raise ValueError('Negative measurement or rolling mean')
        if meta['target']=='feature_ph' and any(values[k]>14 for k in ['current','lag1','lag2','mean3','station_past_mean']):
            raise ValueError('pH outside broad measurement domain')
    X=pd.DataFrame([values],columns=keys)
    p=float(model.predict(X)[0])
    if not np.isfinite(p):
        raise ValueError('Nonfinite model output')
    result={'status':'experimental','model_version':meta['model_version'],'feature_schema_version':meta['feature_schema_version'],'value':p,'task':meta.get('task','next_observation_forecast'),'limitations':meta['limitations'],'deployment_approved':False}
    if meta.get('task')=='unsupervised_anomaly':
        result['interpretation']='statistical novelty; not confirmed contamination'
        result['decision_score']=float(model.decision_function(X)[0])
    else:
        result['unit']='pH' if meta['target']=='feature_ph' else 'mg/L'
        result['horizon']='next recorded manual sample; elapsed time unspecified'
    return result


def forecast_history(name: str, station: str, records: list[dict], *, acknowledge_experimental=False):
    """Derive training-consistent features from consecutive known source history."""
    _,meta=load_trusted(name)
    if station not in meta.get('known_stations',[]):
        raise ValueError('Unsupported station')
    if len(records)<3:
        raise ValueError('At least three complete consecutive observations required')
    frame=pd.DataFrame(records)
    if set(frame)!= {'timestamp','value'}:
        raise ValueError('History requires timestamp and value only')
    times=pd.to_datetime(frame.timestamp,errors='raise')
    if times.dt.tz is not None or not times.is_monotonic_increasing or times.duplicated().any():
        raise ValueError('Source times must be strictly increasing and timezone-naive')
    vals=pd.to_numeric(frame.value,errors='raise')
    # Earlier missing samples remain missing; expanding mean skips them exactly
    # as in training. The three most recent consecutive samples must be complete.
    if np.isinf(vals).any() or not np.isfinite(vals.iloc[-3:]).all():
        raise ValueError('Incomplete recent history or infinite observation')
    if (vals<0).any() or (meta['target']=='feature_ph' and (vals>14).any()):
        raise ValueError('History outside broad measurement domain')
    gap=(times.iloc[-1]-times.iloc[-2]).total_seconds()/86400
    month=times.iloc[-1].month
    features=dict(zip(FEATURES,[float(vals.iloc[-1]),float(vals.iloc[-2]),float(vals.iloc[-3]),float(vals.iloc[-3:].mean()),float(vals.iloc[-3:].std()),float((vals.iloc[-1]-vals.iloc[-2])/gap),float(vals.mean()),float(np.sin(2*np.pi*month/12)),float(np.cos(2*np.pi*month/12))]))
    return predict_features(name,features,acknowledge_experimental=acknowledge_experimental)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model');parser.add_argument('input_json',type=Path)
    parser.add_argument('--acknowledge-experimental',action='store_true')
    args=parser.parse_args()
    payload=json.loads(args.input_json.read_text(encoding='utf-8'))
    if 'records' in payload:
        result=forecast_history(args.model,payload['station'],payload['records'],acknowledge_experimental=args.acknowledge_experimental)
    else: result=predict_features(args.model,payload,acknowledge_experimental=args.acknowledge_experimental)
    print(json.dumps(result,indent=2))
