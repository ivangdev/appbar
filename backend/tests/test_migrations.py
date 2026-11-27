"""Test de migraciones: ida y vuelta completa del esquema con Alembic.

Crea una base de datos temporal, aplica todas las migraciones desde cero,
retrocede una revisión y vuelve a avanzar. Garantiza que el esquema se puede
construir desde cero y que la última migración tiene downgrade funcional
(necesario para rollbacks).
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

from sqlalchemy import create_engine, text

from app.core.config import settings

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _alembic(env: dict[str, str], *args: str) -> str:
    """Ejecuta `alembic <args>` en un subproceso con el entorno dado."""
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout + result.stderr


def test_upgrade_downgrade_upgrade_roundtrip() -> None:
    """upgrade head desde cero -> downgrade -1 -> upgrade head, sin errores."""
    db_name = f"pos_bar_mig_{uuid.uuid4().hex[:8]}"
    admin_engine = create_engine(settings.database_url, isolation_level="AUTOCOMMIT")

    # Base temporal aislada (pos_user es superusuario en el contenedor).
    with admin_engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{db_name}"'))

    try:
        env = os.environ.copy()
        env["POSTGRES_DB"] = db_name

        _alembic(env, "upgrade", "head")
        _alembic(env, "current")
        # Ida y vuelta de la última migración (downgrade funcional).
        _alembic(env, "downgrade", "-1")
        _alembic(env, "upgrade", "head")
    finally:
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)'))
        admin_engine.dispose()
