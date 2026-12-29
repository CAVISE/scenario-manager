from sqlalchemy import Boolean, Integer, String, column, insert, select, table
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError


DEVELOPMENT_USER_LOGIN = "$scenario_dev"

_users = table(
    "users",
    column("id", Integer),
    column("login", String),
    column("password_hash", String),
    column("role", String),
    column("is_active", Boolean),
)


def ensure_development_user_id(connection: Connection) -> int:
    lookup = select(_users.c.id).where(_users.c.login == DEVELOPMENT_USER_LOGIN)
    user_id = connection.scalar(lookup)
    if user_id is not None:
        return user_id

    try:
        with connection.begin_nested():
            return connection.execute(
                insert(_users)
                .values(
                    login=DEVELOPMENT_USER_LOGIN,
                    password_hash="!",
                    role="viewer",
                    is_active=False,
                )
                .returning(_users.c.id)
            ).scalar_one()
    except IntegrityError:
        user_id = connection.scalar(lookup)
        if user_id is None:
            raise
        return user_id
