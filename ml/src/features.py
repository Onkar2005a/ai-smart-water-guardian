"""Shared offline/API numeric feature validation; no imputation or proxy units."""
import math

def validate_numeric_features(features, names, target=None):
    if set(features)!=set(names):raise ValueError('feature_schema_mismatch')
    if any(v is None or isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in features.values()):
        raise ValueError('complete_finite_numeric_features_required')
    for key,value in features.items():
        if key=='feature_ph' or (target=='feature_ph' and key in {'current','lag1','lag2','mean3','station_past_mean'}):
            if not 0<=value<=14:raise ValueError('ph_out_of_domain')
        if key=='feature_tds_mg_l' or (target=='feature_tds_mg_l' and key in {'current','lag1','lag2','mean3','station_past_mean'}):
            if value<0:raise ValueError('tds_out_of_domain')
        if key in {'month_sin','month_cos'} and not -1<=value<=1:raise ValueError('month_out_of_domain')
        if key=='std3' and value<0:raise ValueError('std_out_of_domain')
