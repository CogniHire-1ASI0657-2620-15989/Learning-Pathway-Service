from collections.abc import AsyncGenerator
from functools import lru_cache

from fastapi import HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.internal.command_services.default_learning_path_command_service import DefaultLearningPathCommandService
from app.application.internal.command_services.default_learning_path_recommendation_service import DefaultLearningPathRecommendationService
from app.application.internal.command_services.default_certificate_command_service import DefaultCertificateCommandService
from app.application.internal.command_services.default_certificate_validation_service import DefaultCertificateValidationService
from app.application.internal.query_service.default_certificate_query_service import DefaultCertificateQueryService
from app.application.internal.query_service.default_learning_path_query_service import DefaultLearningPathQueryService
from app.infrastructure.clients.gap_analysis_service_client import GapAnalysisServiceClient
from app.infrastructure.clients.identity_service_client import IdentityServiceClient
from app.infrastructure.clients.youtube_data_api_client import YouTubeDataApiClient
from app.infrastructure.configuration.settings import get_settings
from app.infrastructure.cache.redis_json_cache import RedisJsonCache
from app.infrastructure.resilience.circuit_breaker import CircuitBreaker
from app.infrastructure.persistence.sqlalchemy.database import get_session
from app.infrastructure.persistence.sqlalchemy.repositories.sqlalchemy_learning_path_repository import SQLAlchemyLearningPathRepository
from app.infrastructure.persistence.sqlalchemy.repositories.sqlalchemy_certificate_repository import SQLAlchemyCertificateRepository
from app.infrastructure.ocr.tesseract_certificate_text_extractor import TesseractCertificateTextExtractor


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async for session in get_session():
        yield session


@lru_cache
def get_redis_cache() -> RedisJsonCache:
    return RedisJsonCache(get_settings().redis_url)


@lru_cache
def get_youtube_circuit_breaker() -> CircuitBreaker:
    return CircuitBreaker()


def get_current_user_id(request: Request) -> int:
    header = get_settings().gateway_user_id_header
    raw_user_id = request.headers.get(header)
    if raw_user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Missing gateway identity header: {header}")
    try:
        user_id = int(raw_user_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid gateway user identifier.") from exc
    if user_id <= 0:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid gateway user identifier.")
    return user_id


def get_learning_path_recommendation_service() -> DefaultLearningPathRecommendationService:
    settings = get_settings()
    return DefaultLearningPathRecommendationService(
        gap_analysis_client=GapAnalysisServiceClient(
            settings.gap_analysis_service_url,
            settings.gateway_user_id_header,
            settings.internal_api_key,
        ),
        youtube_video_search_client=YouTubeDataApiClient(
            settings.youtube_data_api_key,
            get_redis_cache(),
            get_youtube_circuit_breaker(),
        ),
    )


def get_learning_path_command_service(session: AsyncSession) -> DefaultLearningPathCommandService:
    return DefaultLearningPathCommandService(
        recommendation_service=get_learning_path_recommendation_service(),
        repository=SQLAlchemyLearningPathRepository(session),
        commit=session.commit,
    )


def get_learning_path_query_service(session: AsyncSession) -> DefaultLearningPathQueryService:
    return DefaultLearningPathQueryService(SQLAlchemyLearningPathRepository(session))


def get_certificate_validation_service() -> DefaultCertificateValidationService:
    settings = get_settings()
    return DefaultCertificateValidationService(
        text_extractor=TesseractCertificateTextExtractor(),
        identity_profile_client=IdentityServiceClient(settings.identity_service_url, settings.internal_api_key),
    )


def get_certificate_command_service(session: AsyncSession) -> DefaultCertificateCommandService:
    settings = get_settings()
    return DefaultCertificateCommandService(
        validation_service=get_certificate_validation_service(),
        certificate_repository=SQLAlchemyCertificateRepository(session),
        learning_path_repository=SQLAlchemyLearningPathRepository(session),
        identity_skill_client=IdentityServiceClient(settings.identity_service_url, settings.internal_api_key),
        gap_analysis_client=GapAnalysisServiceClient(
            settings.gap_analysis_service_url,
            settings.gateway_user_id_header,
            settings.internal_api_key,
        ),
        commit=session.commit,
    )


def get_certificate_query_service(session: AsyncSession) -> DefaultCertificateQueryService:
    return DefaultCertificateQueryService(SQLAlchemyCertificateRepository(session))
