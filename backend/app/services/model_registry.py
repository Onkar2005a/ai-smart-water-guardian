"""Reviewed file registry: status and rights are independent, fail-closed gates."""
import hashlib
import io
import json
from importlib.metadata import version
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from backend.app.services.predictions import ModelArtifactError, RegisteredModel

ROOT=Path(__file__).resolve().parents[3]

class ModelEntry(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name: str
    version: str
    algorithm: str
    task: Literal['forecast','anomaly','classification']
    status: Literal['experimental','validated','unavailable','retired']
    feature_schema: str
    features: list[str]
    artifact: str
    checksum: str = Field(pattern=r'^[a-f0-9]{64}$')
    trained_at: str
    dataset: dict
    license_authorized: bool = False
    license_evidence: str | None = None
    baseline_approved: bool = False
    supported_conditions: str
    limitations: list[str]
    metrics: dict
    package_versions: dict[str,str]
    known_stations: list[str] = []
    authorized_inputs: list[dict[str,str]] = []

class PipelineAdapter:
    def __init__(self, pipeline, entry): self.pipeline,self.entry=pipeline,entry
    def predict(self, features):
        import pandas as pd
        e=self.entry
        from ml.src.features import validate_numeric_features
        target = 'feature_ph' if e.name.startswith('feature_ph_') else 'feature_tds_mg_l' if e.name.startswith('feature_tds_mg_l_') else None
        validate_numeric_features(features,e.features,target)
        p=float(self.pipeline.predict(pd.DataFrame([features],columns=e.features))[0])
        return {'output_kind':'anomaly' if e.task=='anomaly' else 'numeric','predicted_value':p,'predicted_unit':None if e.task=='anomaly' else 'pH' if e.name.startswith('feature_ph_') else 'mg/L','limitations':'; '.join(e.limitations+(["Statistical novelty; not confirmed contamination"] if e.task=='anomaly' else ["Next irregular manual sample; not real-time ESP32 forecast"]))}

class CentralModelRegistry:
    def __init__(self, catalog_path=None, artifact_dir=None):
        self.artifact_dir=Path(artifact_dir or ROOT/'ml/models/exploratory').resolve()
        payload=json.loads(Path(catalog_path or ROOT/'backend/config/model_registry.json').read_text(encoding='utf-8'))
        if payload.get('schema_version')!=1: raise ValueError('unsupported_registry_schema')
        self.entries=[ModelEntry.model_validate(e) for e in payload['models']]
        if len({(e.name,e.version) for e in self.entries})!=len(self.entries): raise ValueError('duplicate_model_version')
    def entry(self,name,version=None):
        matches=[e for e in self.entries if e.name==name and (version is None or e.version==version)]
        # No implicit latest-version ordering. Pin a version when multiple exist.
        return matches[0] if len(matches)==1 else None
    def blockers(self,e,experimental=False):
        reasons=[]
        if e.status not in {'validated','experimental'}: reasons.append('model_'+e.status)
        if e.status=='experimental' and not experimental: reasons.append('experimental_disabled')
        if not e.license_authorized or not e.license_evidence: reasons.append('dataset_reuse_unconfirmed')
        if e.task=='forecast' and not e.baseline_approved: reasons.append('baseline_performance_not_approved')
        if e.task=='classification': reasons.append('classification_adapter_unavailable')
        return reasons
    def catalog(self,experimental=False):
        return [dict(e.model_dump(exclude={'artifact','package_versions','known_stations','authorized_inputs'}),available=not bool(self.blockers(e,experimental)),blockers=self.blockers(e,experimental)) for e in self.entries]
    def input_authorized(self,e,site_id,batch_id,features):
        digest=hashlib.sha256(json.dumps(features,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        return any(a.get('site_id')==str(site_id) and a.get('batch_id')==str(batch_id) and a.get('features_sha256')==digest for a in e.authorized_inputs)
    def load(self,name,version=None,*,experimental=False):
        e=self.entry(name,version)
        if e is None or self.blockers(e,experimental): return None
        p=(self.artifact_dir/e.artifact).resolve()
        if not p.is_relative_to(self.artifact_dir) or not p.is_file(): raise ModelArtifactError('artifact_unavailable')
        try:
            raw=p.read_bytes()
        except OSError as exc:
            raise ModelArtifactError('artifact_unreadable') from exc
        if hashlib.sha256(raw).hexdigest()!=e.checksum: raise ModelArtifactError('artifact_integrity_failed')
        for package in ['scikit-learn','numpy']:
            if e.package_versions.get(package)!=version_of(package): raise ModelArtifactError('artifact_runtime_incompatible')
        import joblib
        # Deserialize the very bytes checked above, avoiding a check/load file race.
        try:
            pipeline=joblib.load(io.BytesIO(raw))
        except Exception as exc:
            raise ModelArtifactError('artifact_load_failed') from exc
        return RegisteredModel(e.name,e.version,e.feature_schema,PipelineAdapter(pipeline,e))
    def load_validated(self,name,version=None):
        e=self.entry(name,version)
        return self.load(name,version) if e and e.status=='validated' else None

def version_of(package): return version(package)
