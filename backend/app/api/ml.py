"""Site-scoped registry, gated inference and deterministic sample assessment."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictFloat
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app.api.dependencies import get_current_principal, get_db, require_site_role, require_admin, Principal
from backend.app.services.predictions import PredictionService, PredictionRequest, SqlAlchemyPredictionRepository, ModelArtifactError, validate_prediction_output
from backend.app.services.assessment import assess
from database.models import ReadingBatch, WaterReading, SensorCatalog, Site

router=APIRouter(tags=['machine learning'])

class InferenceInput(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    model_name: str = Field(min_length=1,max_length=128)
    model_version: str = Field(min_length=1,max_length=64)
    feature_schema_version: str
    features: dict[str,StrictFloat | None]
    input_reading_batch_id: UUID
    dataset_checksum: str
    input_context: str
    experimental: bool = False
    persist: bool = False

@router.get('/sites/{site_id}/models')
def models(site_id:UUID,request:Request,principal:Principal=Depends(get_current_principal),db:Session=Depends(get_db)):
    role = require_site_role(db, principal, site_id, {'operator', 'viewer'})
    if role != 'admin':
        return {'items': [], 'experimental_enabled': False, 'comparison': [],
                'note': 'Research details require administrator access.'}
    registry=request.app.state.model_registry
    return {'items':registry.catalog(),'experimental_enabled':request.app.state.settings.ml_experimental_enabled,'comparison':request.app.state.model_comparison,'note':'Historical CWC evaluation only. No real-time ESP32 validation. No deployment-approved model.'}

@router.post('/sites/{site_id}/predictions/infer')
def infer(site_id:UUID,payload:InferenceInput,request:Request,principal:Principal=Depends(get_current_principal),db:Session=Depends(get_db)):
    require_site_role(db,principal,site_id,{'operator'})
    if payload.experimental: require_admin(principal,db)
    batch=db.scalar(select(ReadingBatch).where(ReadingBatch.id==payload.input_reading_batch_id,ReadingBatch.site_id==site_id))
    if batch is None: raise HTTPException(404,'reading_batch_not_found')
    registry=request.app.state.model_registry
    e=registry.entry(payload.model_name,payload.model_version)
    if e is None: return {'status':'model_unavailable','reasons':['model_not_registered']}
    experimental=payload.experimental and request.app.state.settings.ml_experimental_enabled
    reasons=registry.blockers(e,experimental)
    if reasons: return {'status':'model_unavailable','reasons':reasons,'model_version':e.version}
    if e.status=='experimental' and payload.persist: raise HTTPException(409,'experimental_persistence_disabled')
    if payload.feature_schema_version!=e.feature_schema: raise HTTPException(422,'feature_schema_mismatch')
    if payload.dataset_checksum!=e.dataset['checksum'] or payload.input_context!='historical_manual' or batch.source_kind!='imported':
        raise HTTPException(422,'dataset_or_inference_conditions_incompatible')
    if not registry.input_authorized(e,site_id,batch.id,payload.features):
        raise HTTPException(422,'input_provenance_not_authorized')
    try:
        if e.status=='validated' and payload.persist:
            service=PredictionService(registry.artifact_dir,registry,SqlAlchemyPredictionRepository(db))
            return service.predict(PredictionRequest(site_id=site_id,model_name=e.name,model_version=e.version,feature_schema_version=e.feature_schema,features=payload.features,input_reading_batch_id=batch.id))
        loaded=registry.load(e.name,e.version,experimental=experimental)
        if loaded is None: return {'status':'model_unavailable','reasons':['model_not_authorized']}
        result=validate_prediction_output(loaded.predictor.predict(payload.features))
        return {'status':'experimental' if e.status=='experimental' else 'available','model_name':e.name,'model_version':e.version,'result':result,'persisted':False}
    except ModelArtifactError as exc: raise HTTPException(503,'model_artifact_unavailable') from exc
    except ValueError as exc: raise HTTPException(422,str(exc)) from exc

@router.get('/sites/{site_id}/assessments/{batch_id}')
def assessment(site_id:UUID,batch_id:UUID,profile:str|None=None,principal:Principal=Depends(get_current_principal),db:Session=Depends(get_db)):
    require_site_role(db,principal,site_id,{'operator','viewer'})
    batch=db.scalar(select(ReadingBatch).where(ReadingBatch.id==batch_id,ReadingBatch.site_id==site_id))
    if batch is None: raise HTTPException(404,'reading_batch_not_found')
    site=db.get(Site,site_id)
    rows=db.execute(select(WaterReading,SensorCatalog).join(SensorCatalog,SensorCatalog.id==WaterReading.sensor_catalog_id).where(WaterReading.reading_batch_id==batch.id)).all()
    try:
        result=assess([{'sensor_code':c.code,'value':r.normalized_value,'unit':r.normalized_unit,'quality_status':r.quality_status} for r,c in rows],site_type=site.site_type,source_kind=batch.source_kind,observed_at=batch.observed_at,profile=profile)
    except ValueError as exc: raise HTTPException(422,str(exc)) from exc
    return dict(result,site_id=site_id,reading_batch_id=batch.id)
