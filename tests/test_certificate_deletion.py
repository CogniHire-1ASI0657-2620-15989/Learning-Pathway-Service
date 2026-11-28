import asyncio

import pytest

from app.application.internal.command_services.default_certificate_command_service import DefaultCertificateCommandService


class FakeCertificateRepository:
    def __init__(self, deleted: bool):
        self.deleted = deleted
        self.delete_calls: list[tuple[int, int]] = []

    async def delete_by_id_and_user(self, certificate_id: int, user_id: int) -> bool:
        self.delete_calls.append((certificate_id, user_id))
        return self.deleted


def test_deletes_only_the_owned_certificate() -> None:
    repository = FakeCertificateRepository(deleted=True)
    commits: list[bool] = []

    async def commit() -> None:
        commits.append(True)

    service = DefaultCertificateCommandService(
        validation_service=None,
        certificate_repository=repository,
        learning_path_repository=None,
        identity_skill_client=None,
        gap_analysis_client=None,
        commit=commit,
    )

    asyncio.run(service.handle_delete(user_id=7, certificate_id=3))

    assert repository.delete_calls == [(3, 7)]
    assert commits == [True]


def test_does_not_commit_when_certificate_is_missing_or_belongs_to_another_user() -> None:
    repository = FakeCertificateRepository(deleted=False)
    commits: list[bool] = []

    async def commit() -> None:
        commits.append(True)

    service = DefaultCertificateCommandService(
        validation_service=None,
        certificate_repository=repository,
        learning_path_repository=None,
        identity_skill_client=None,
        gap_analysis_client=None,
        commit=commit,
    )

    with pytest.raises(ValueError, match="Certificate not found."):
        asyncio.run(service.handle_delete(user_id=7, certificate_id=3))

    assert repository.delete_calls == [(3, 7)]
    assert commits == []
