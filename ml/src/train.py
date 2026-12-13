"""Offline exploratory training; never registered with the live API."""
from pathlib import Path
from datetime import datetime, timezone
import json, hashlib, platform, subprocess
import numpy as np
import pandas as pd
import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from ml.src.preprocess import PROJECT_ROOT, DATASETS, RAW_DIR, sha256_file, process_all

OUT = PROJECT_ROOT / 'ml/reports/training'
ART = PROJECT_ROOT / 'ml/models/exploratory'
FEATURES = ['current', 'lag1', 'lag2', 'mean3', 'std3', 'rate_per_day', 'station_past_mean', 'month_sin', 'month_cos']
SEED = 42

def build_examples(frame, feature):
    """Origin includes current observation; target is strictly next observed sample."""
    examples, coverage = [], []
    for station, group in frame.groupby('source_site'):
        g = group.sort_values('source_timestamp_naive').copy()
        g['time'] = pd.to_datetime(g.source_timestamp_naive)
        all_gaps = g.time.diff().dt.total_seconds().div(86400)
        v = pd.to_numeric(g[feature], errors='coerce')
        gaps = g.time.diff().dt.total_seconds().div(86400)
        x = pd.DataFrame({'current':v, 'lag1':v.shift(1), 'lag2':v.shift(2), 'mean3':v.rolling(3).mean(), 'std3':v.rolling(3).std(), 'rate_per_day':v.diff()/gaps.replace(0,np.nan), 'station_past_mean':v.expanding().mean(), 'month_sin':np.sin(2*np.pi*g.time.dt.month/12), 'month_cos':np.cos(2*np.pi*g.time.dt.month/12), 'origin':g.time, 'target_time':g.time.shift(-1), 'target':v.shift(-1), 'station':station})
        x['horizon_days'] = (x.target_time-x.origin).dt.total_seconds()/86400
        # Never bridge a missing measurement: lags and target are consecutive source rows.
        x = x.replace([np.inf,-np.inf],np.nan).dropna()
        x = x[x.horizon_days > 0]
        examples.append(x)
        coverage.append({'station':station,'feature':feature,'source_rows':len(g),'missing':int(v.isna().sum()),'gap_min_days':all_gaps.min(),'gap_median_days':all_gaps.median(),'gap_max_days':all_gaps.max(),'eligible':len(x)})
    return pd.concat(examples,ignore_index=True).sort_values(['target_time','station']).reset_index(drop=True), coverage

def split_examples(data):
    # Shared calendar boundaries avoid mixing later observations from other stations.
    train = data[(data.target_time < '2023-01-01')]
    valid = data[(data.origin >= '2023-01-01') & (data.target_time < '2024-01-01')]
    test = data[(data.origin >= '2024-01-01')]
    return train,valid,test

def regressors():
    return {'linear_regression':make_pipeline(StandardScaler(),LinearRegression()), 'random_forest':make_pipeline(StandardScaler(),RandomForestRegressor(n_estimators=120,min_samples_leaf=5,random_state=SEED,n_jobs=1)), 'gradient_boosting':make_pipeline(StandardScaler(),GradientBoostingRegressor(n_estimators=80,max_depth=2,min_samples_leaf=5,random_state=SEED))}

def metrics(y,p):
    return {'mae':float(mean_absolute_error(y,p)), 'rmse':float(np.sqrt(mean_squared_error(y,p))), 'r2':float(r2_score(y,p)) if len(y)>1 and np.var(y)>0 else None}

def save_artifact(name,model,features,extra):
    ART.mkdir(parents=True,exist_ok=True)
    path=ART/f'{name}.joblib'
    joblib.dump(model,path)
    meta={'model_version':'exploratory-v1','feature_schema_version':'cwc-offline-v1','feature_names':features,'status':'experimental_not_deployment_approved','artifact_sha256':sha256_file(path),'dataset_sha256':sha256_file(RAW_DIR/DATASETS['cwc_ap_chemical_2021_2025']['filename']),'dataset_source':DATASETS['cwc_ap_chemical_2021_2025']['source_page_url'],'license':'Other (Open); reuse scope unresolved; local research only; no redistribution','seed':SEED,'python':platform.python_version(),'package_versions':{p:__import__('importlib.metadata',fromlist=['version']).version(p) for p in ['numpy','pandas','scikit-learn','joblib']},'supported_conditions':'CWC known-station manual samples only; complete history; next recorded observation; no fixed time horizon','limitations':['No independent contamination labels','No ESP32 transfer validation','No unseen-site evaluation','No safety certification','No physical control'],'configuration':model.get_params(deep=False).__repr__(),**extra}
    meta['configuration'] = model.get_params(deep=True)
    meta['trained_at_utc'] = datetime.now(timezone.utc).isoformat()
    path.with_suffix('.json').write_text(json.dumps(meta,indent=2,default=str),encoding='utf-8')
    return meta

def run():
    OUT.mkdir(parents=True,exist_ok=True)
    process_all()
    d=pd.read_csv(PROJECT_ROOT/'ml/data/processed/cwc_ap_chemical_2021_2025.csv')
    all_metrics=[]; forecasts=[]; coverage=[]; selections={}; manifests={}; cv=[]; station_metrics=[]
    for feature in ['feature_ph','feature_tds_mg_l']:
        data,cov=build_examples(d,feature); coverage.extend(cov)
        train,valid,test=split_examples(data)
        candidates=regressors(); validation={}
        # Expanding calendar folds; no final-test observations participate.
        for year in [2022,2023]:
            fold_train=data[data.target_time < f'{year}-01-01']
            fold_valid=data[(data.origin >= f'{year}-01-01') & (data.target_time < f'{year+1}-01-01')]
            for name,m in regressors().items():
                m.fit(fold_train[FEATURES],fold_train.target)
                cv.append({'target':feature,'algorithm':name,'fold_year':year,'train_n':len(fold_train),'validation_n':len(fold_valid),**metrics(fold_valid.target,m.predict(fold_valid[FEATURES]))})
        for name in ['persistence','moving_average',*candidates]:
            if name=='persistence': vp=valid.current.to_numpy(); tp=test.current.to_numpy()
            elif name=='moving_average': vp=valid.mean3.to_numpy(); tp=test.mean3.to_numpy()
            else:
                candidates[name].fit(train[FEATURES],train.target)
                vp=candidates[name].predict(valid[FEATURES]); tp=candidates[name].predict(test[FEATURES])
                manifests[f'{feature}_{name}']=save_artifact(f'{feature}_{name}',candidates[name],FEATURES,{'target':feature,'known_stations':sorted(train.station.unique()),'training_end_exclusive':'2023-01-01','metrics_validation':metrics(valid.target,vp),'metrics_test':metrics(test.target,tp),'fit_rows':len(train),'validation_rows':len(valid),'test_rows':len(test),'feature_engineering':'current, previous 2 samples, current-inclusive 3-sample rolling mean/std, backward rate/day, expanding station mean, origin month'})
                estimator=candidates[name][-1]
                importance=getattr(estimator,'feature_importances_',getattr(estimator,'coef_',np.zeros(len(FEATURES))))
                pd.DataFrame({'feature':FEATURES,'importance_or_coefficient':importance}).to_csv(OUT/f'{feature}_{name}_importance.csv',index=False)
            for station, part in test.assign(prediction=tp).groupby('station'):
                station_metrics.append({'target':feature,'algorithm':name,'station':station,'n':len(part),**metrics(part.target,part.prediction)})
            validation[name]=metrics(valid.target,vp)['mae']
            for split,part,p in [('validation',valid,vp),('test',test,tp)]:
                all_metrics.append({'target':feature,'algorithm':name,'split':split,'n':len(part),**metrics(part.target,p)})
            forecasts.extend([{'target':feature,'algorithm':name,'station':s,'time':str(t),'actual':float(y),'prediction':float(p),'horizon_days':float(h)} for s,t,y,p,h in zip(test.station,test.target_time,test.target,tp,test.horizon_days)])
        winner=min(validation,key=validation.get); selections[feature]={'selected_on_validation_mae':winner,'validation_mae':validation,'train_n':len(train),'validation_n':len(valid),'test_n':len(test),'test_horizon_days':test.horizon_days.describe().to_dict(),'unseen_test_stations':sorted(set(test.station)-set(train.station))}
        # Feature ablation, validation only; the final test is not used to choose a feature set.
        ablations=[]
        for subset in [['current'],FEATURES[:3],FEATURES]:
            m=make_pipeline(StandardScaler(),LinearRegression()).fit(train[subset],train.target)
            ablations.append({'features':subset,'validation':metrics(valid.target,m.predict(valid[subset]))})
        selections[feature]['linear_feature_ablation']=ablations
        selected_model=candidates.get(winner)
        if selected_model is not None:
            estimator=selected_model[-1]
            importance=getattr(estimator,'feature_importances_',getattr(estimator,'coef_',np.zeros(len(FEATURES))))
            plt.figure(figsize=(9,4)); plt.barh(FEATURES,importance); plt.title(f'{feature}: {winner} coefficients / importance'); plt.tight_layout(); plt.savefig(OUT/f'{feature}_importance.png',dpi=160); plt.close()
    pd.DataFrame(coverage).to_csv(OUT/'station_sampling.csv',index=False)
    pd.DataFrame(cv).to_csv(OUT/'chronological_cv.csv',index=False)
    pd.DataFrame(station_metrics).to_csv(OUT/'station_test_metrics.csv',index=False)
    scores=pd.DataFrame(all_metrics); scores.to_csv(OUT/'forecast_metrics.csv',index=False)
    pd.DataFrame(forecasts).to_csv(PROJECT_ROOT/'ml/data/processed/forecast_test_predictions.csv',index=False)
    for feature in selections:
        s=scores[(scores.target==feature)&(scores.split=='test')]
        plt.figure(figsize=(8,4)); plt.bar(s.algorithm,s.mae,color='#0B8F87'); plt.xticks(rotation=20); plt.ylabel('MAE in target unit'); plt.title(feature+' — held-out comparison'); plt.tight_layout(); plt.savefig(OUT/f'{feature}_comparison.png',dpi=160); plt.close()
        f=pd.DataFrame(forecasts); f=f[(f.target==feature)&(f.algorithm==selections[feature]['selected_on_validation_mae'])]
        fig,ax=plt.subplots(1,2,figsize=(10,4)); ax[0].scatter(f.actual,f.prediction,s=12,alpha=.5); lo=min(f.actual.min(),f.prediction.min()); hi=max(f.actual.max(),f.prediction.max()); ax[0].plot([lo,hi],[lo,hi],'k--'); ax[0].set(xlabel='Actual',ylabel='Predicted',title='Held-out observations'); ax[1].hist(f.prediction-f.actual,bins=20,color='#0B8F87'); ax[1].set(xlabel='Prediction − actual',title='Held-out residuals'); fig.tight_layout(); fig.savefig(OUT/f'{feature}_predictions_residuals.png',dpi=160); plt.close(fig)
    # Unsupervised reference population fitted before 2023 only.
    pairs=d[['feature_ph','feature_tds_mg_l']].apply(pd.to_numeric,errors='coerce'); pairs['time']=pd.to_datetime(d.source_timestamp_naive); pairs=pairs.dropna()
    train=pairs[pairs.time<'2023-01-01']; test=pairs[pairs.time>='2024-01-01']; cols=['feature_ph','feature_tds_mg_l']; anomaly=[]
    methods={'isolation_forest':IsolationForest(n_estimators=120,contamination=.05,random_state=SEED),'local_outlier_factor':LocalOutlierFactor(n_neighbors=20,novelty=True,contamination=.05),'one_class_svm':OneClassSVM(nu=.05,gamma='scale')}
    fig,axes=plt.subplots(1,3,figsize=(12,4))
    for ax,(name,est) in zip(axes,methods.items()):
        model=make_pipeline(StandardScaler(),est).fit(train[cols]); flags=model.predict(test[cols]); score=model.decision_function(test[cols]); anomaly.append({'algorithm':name,'fit_n':len(train),'test_n':len(test),'flagged_n':int((flags==-1).sum()),'flagged_fraction':float((flags==-1).mean()),'decision_score_min':float(score.min()),'decision_score_max':float(score.max()),'accuracy':None,'interpretation':'statistical novelty only; no event labels'})
        manifests[name]=save_artifact(name,model,cols,{'task':'unsupervised_anomaly','fit_rows':len(train),'test_summary':anomaly[-1]})
        ax.scatter(test[cols[0]],test[cols[1]],c=np.where(flags==-1,'#C47743','#0B8F87'),s=12,alpha=.7); ax.set(title=name,xlabel='pH',ylabel='TDS (mg/L)')
        ax.legend(handles=[Line2D([],[],marker='o',linestyle='',color='#0B8F87',label='Reference-like'),Line2D([],[],marker='o',linestyle='',color='#C47743',label='Statistical novelty')],fontsize=8)
    fig.tight_layout();fig.savefig(OUT/'anomaly_distributions.png',dpi=160);plt.close(fig)
    pd.DataFrame(anomaly).to_csv(OUT/'anomaly_summary.csv',index=False)
    report={'seed':SEED,'selection_rule':'minimum validation MAE; no test-based selection or refitting','split':'train target before 2023; validation origins in 2023 and targets before 2024; test origins >=2024; boundary-crossing pairs excluded','horizon':'next recorded manual sample; realized elapsed time reported retrospectively, not used as feature','classification':'blocked: no independent, hardware-compatible verified labels','rights':'local exploratory review only; Other (Open) source scope unresolved; no artifact redistribution','selections':selections,'anomaly_results':anomaly,'artifact_manifests':manifests,'code_revision':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()}
    report['completed_at_utc'] = datetime.now(timezone.utc).isoformat()
    (OUT/'run_manifest.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')
    print(scores.to_string(index=False));print(pd.DataFrame(anomaly).to_string(index=False))
    return report

if __name__=='__main__': run()
