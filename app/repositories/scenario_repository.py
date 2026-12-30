from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, load_only

from app.models import Scenario, ScenarioAccess, ScenarioVersion, User
from app.repositories.development_user import ensure_development_user_id
from app.repositories.scenario_repository_interface import IScenarioRepository


class ScenarioRepository(IScenarioRepository):
    def __init__(self, session: Session):
        self.session = session

    def list_scenarios(
        self, user_id: int, offset: int, limit: int
    ) -> tuple[Sequence[dict[str, Any]], int]:
        default_preview = (
            select(ScenarioVersion.preview)
            .where(ScenarioVersion.id == Scenario.default_version_id)
            .scalar_subquery()
        )
        accessible = (
            select(
                Scenario.id,
                Scenario.scenario_id,
                Scenario.name_of_scenario.label("name"),
                Scenario.annotation,
                Scenario.owner_id,
                ScenarioAccess.role.label("assigned_role"),
            )
            .outerjoin(
                ScenarioAccess,
                and_(
                    ScenarioAccess.scenario_id == Scenario.id,
                    ScenarioAccess.user_id == user_id,
                ),
            )
            .where(
                Scenario.is_archived.is_(False),
                or_(Scenario.owner_id == user_id, ScenarioAccess.user_id.is_not(None)),
            )
        )
        total = (
            self.session.scalar(select(func.count()).select_from(accessible.subquery()))
            or 0
        )
        rows = self.session.execute(
            accessible.add_columns(default_preview.label("preview"))
            .order_by(Scenario.updated_at.desc(), Scenario.id.desc())
            .offset(offset)
            .limit(limit)
        ).mappings()
        return [dict(row) for row in rows], total

    def get_scenario_detail(self, scenario_id: str) -> dict[str, Any] | None:
        row = (
            self.session.execute(
                select(
                    Scenario.id,
                    Scenario.scenario_id,
                    Scenario.name_of_scenario,
                    Scenario.annotation,
                    Scenario.default_version_id,
                    ScenarioVersion.iid.label("revision"),
                    ScenarioVersion.content.label("scenario_text"),
                    ScenarioVersion.preview,
                    ScenarioVersion.map_key,
                    ScenarioVersion.map,
                )
                .join(
                    ScenarioVersion, ScenarioVersion.id == Scenario.default_version_id
                )
                .where(
                    Scenario.scenario_id == scenario_id,
                    Scenario.is_archived.is_(False),
                )
            )
            .mappings()
            .one_or_none()
        )
        return dict(row) if row is not None else None

    def list_versions(
        self, scenario_id: str, offset: int, limit: int
    ) -> tuple[Sequence[dict[str, Any]], int, int | None, int | None] | None:
        scenario = self.session.execute(
            select(
                Scenario.id,
                Scenario.default_version_id,
                func.count(ScenarioVersion.id).label("total"),
                func.max(ScenarioVersion.iid).label("latest_revision"),
            )
            .outerjoin(ScenarioVersion, ScenarioVersion.scenario_id == Scenario.id)
            .where(
                Scenario.scenario_id == scenario_id,
                Scenario.is_archived.is_(False),
            )
            .group_by(Scenario.id, Scenario.default_version_id)
        ).one_or_none()
        if scenario is None:
            return None
        if scenario.latest_revision is None:
            return [], scenario.total, None, scenario.default_version_id

        rows = (
            self.session.execute(
                select(
                    ScenarioVersion.id,
                    ScenarioVersion.iid.label("number"),
                    ScenarioVersion.author_id,
                    ScenarioVersion.previous_version_id,
                    ScenarioVersion.created_at,
                    ScenarioVersion.map,
                )
                .where(
                    ScenarioVersion.scenario_id == scenario.id,
                    ScenarioVersion.iid <= scenario.latest_revision,
                )
                .order_by(ScenarioVersion.iid.desc())
                .offset(offset)
                .limit(limit)
            )
            .mappings()
            .all()
        )
        return (
            [dict(row) for row in rows],
            scenario.total,
            scenario.latest_revision,
            scenario.default_version_id,
        )

    def get_version_detail(
        self, scenario_id: str, number: int
    ) -> dict[str, Any] | None:
        latest_revision = (
            select(func.max(ScenarioVersion.iid))
            .where(ScenarioVersion.scenario_id == Scenario.id)
            .correlate(Scenario)
            .scalar_subquery()
        )
        row = (
            self.session.execute(
                select(
                    ScenarioVersion.id,
                    ScenarioVersion.iid.label("number"),
                    ScenarioVersion.author_id,
                    ScenarioVersion.previous_version_id,
                    ScenarioVersion.created_at,
                    ScenarioVersion.map,
                    ScenarioVersion.content,
                    ScenarioVersion.map_key,
                    ScenarioVersion.preview,
                    latest_revision.label("latest_revision"),
                    Scenario.default_version_id,
                )
                .join(Scenario, Scenario.id == ScenarioVersion.scenario_id)
                .where(
                    Scenario.scenario_id == scenario_id,
                    Scenario.is_archived.is_(False),
                    ScenarioVersion.iid == number,
                )
            )
            .mappings()
            .one_or_none()
        )
        return dict(row) if row is not None else None

    def scenario_exists(self, scenario_id: str | None) -> bool:
        return (
            self.session.scalar(
                select(Scenario.id).where(Scenario.scenario_id == scenario_id)
            )
            is not None
        )

    def ensure_development_user_id(self) -> int:
        return ensure_development_user_id(self.session.connection())

    def create(self, scenario: Scenario, version: ScenarioVersion) -> bool:
        scenario_id = scenario.scenario_id
        self.session.add(scenario)
        try:
            self.session.flush()
        except IntegrityError:
            self.session.rollback()
            if self.scenario_exists(scenario_id):
                return False
            raise

        version.scenario_id = scenario.id
        self.session.add(version)
        self.session.flush()
        scenario.default_version_id = version.id
        self.session.commit()
        return True

    def get_active(
        self, scenario_id: str, *, for_update: bool = False
    ) -> Scenario | None:
        query = select(Scenario).where(
            Scenario.scenario_id == scenario_id,
            Scenario.is_archived.is_(False),
        )
        if for_update:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.session.scalar(query)

    def get_version_by_key(
        self, scenario_id: int, idempotency_key: UUID
    ) -> ScenarioVersion | None:
        return self.session.scalar(
            select(ScenarioVersion)
            .options(
                load_only(
                    ScenarioVersion.id,
                    ScenarioVersion.iid,
                    ScenarioVersion.author_id,
                    ScenarioVersion.request_hash,
                )
            )
            .where(
                ScenarioVersion.scenario_id == scenario_id,
                ScenarioVersion.idempotency_key == idempotency_key,
            )
        )

    def get_version(
        self,
        scenario_id: int,
        number: int | None = None,
        *,
        version_id: int | None = None,
    ) -> ScenarioVersion | None:
        query = (
            select(ScenarioVersion)
            .options(
                load_only(
                    ScenarioVersion.id,
                    ScenarioVersion.iid,
                    ScenarioVersion.map,
                    ScenarioVersion.map_key,
                    ScenarioVersion.preview,
                )
            )
            .where(ScenarioVersion.scenario_id == scenario_id)
        )
        if version_id is not None:
            query = query.where(ScenarioVersion.id == version_id)
        elif number is not None:
            query = query.where(ScenarioVersion.iid == number)
        else:
            query = query.order_by(ScenarioVersion.iid.desc()).limit(1)
        return self.session.scalar(query)

    def save_version(
        self,
        scenario: Scenario,
        version: ScenarioVersion,
        *,
        source_version_id: int | None = None,
        advance_default: bool = False,
    ) -> int:
        if source_version_id is not None:
            # Copy unchanged JSON in the database to preserve numeric precision.
            version.content = (
                select(ScenarioVersion.content)
                .where(ScenarioVersion.id == source_version_id)
                .scalar_subquery()
            )

        scenario.updated_at = func.now()
        self.session.add(version)
        self.session.flush()
        if advance_default:
            scenario.default_version_id = version.id
        self.session.commit()
        return version.id

    def set_default_version(self, scenario: Scenario, number: int) -> bool:
        version_id = self.session.scalar(
            select(ScenarioVersion.id).where(
                ScenarioVersion.scenario_id == scenario.id,
                ScenarioVersion.iid == number,
            )
        )
        if version_id is None:
            return False
        scenario.default_version_id = version_id
        self.session.commit()
        return True

    def archive(self, scenario: Scenario) -> None:
        scenario.is_archived = True
        self.session.commit()

    def get_access(self, scenario_id: int, user_id: int) -> ScenarioAccess | None:
        return self.session.get(ScenarioAccess, (scenario_id, user_id))

    def list_access(self, scenario_id: int) -> Sequence[tuple[ScenarioAccess, str]]:
        rows = self.session.execute(
            select(ScenarioAccess, User.login)
            .join(User, User.id == ScenarioAccess.user_id)
            .where(ScenarioAccess.scenario_id == scenario_id)
            .order_by(User.login)
        )
        return [(access, login) for access, login in rows]

    def save_access(self, access: ScenarioAccess) -> None:
        self.session.add(access)
        self.session.commit()

    def delete_access(self, access: ScenarioAccess) -> None:
        self.session.delete(access)
        self.session.commit()
