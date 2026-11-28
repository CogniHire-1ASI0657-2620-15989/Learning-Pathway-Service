from types import SimpleNamespace

from app import dependencies
from app.application.internal.command_services.default_certificate_command_service import (
    DefaultCertificateCommandService,
)


def test_builds_certificate_command_service_with_runtime_settings(monkeypatch) -> None:
    settings = SimpleNamespace(
        identity_service_url="http://identity-service:8000",
        gap_analysis_service_url="http://gap-analysis-service:8000",
        gateway_user_id_header="X-User-Id",
        internal_api_key="test-internal-key",
    )
    monkeypatch.setattr(dependencies, "get_settings", lambda: settings)

    service = dependencies.get_certificate_command_service(session=object())

    assert isinstance(service, DefaultCertificateCommandService)
