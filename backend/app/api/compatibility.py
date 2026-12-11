"""Route aliases retaining the initially agreed facility terminology."""
from fastapi import APIRouter

from backend.app.api.sites import SiteOut, list_sites
from backend.app.api.monitoring import (DashboardSummary, DeviceOut, ReadingPage, SensorValue,
                                        dashboard_summary, latest_readings, list_devices, list_predictions,
                                        list_readings, reading_report)

router = APIRouter(prefix="/facilities", tags=["facility compatibility"])
router.add_api_route("", list_sites, methods=["GET"], response_model=list[SiteOut])
router.add_api_route("/{site_id}/devices", list_devices, methods=["GET"], response_model=list[DeviceOut])
router.add_api_route("/{site_id}/readings", list_readings, methods=["GET"], response_model=ReadingPage)
router.add_api_route("/{site_id}/readings/latest", latest_readings, methods=["GET"], response_model=list[SensorValue])
router.add_api_route("/{site_id}/summary", dashboard_summary, methods=["GET"], response_model=DashboardSummary)
router.add_api_route("/{site_id}/predictions", list_predictions, methods=["GET"])
router.add_api_route("/{site_id}/reports/readings", reading_report, methods=["GET"])
