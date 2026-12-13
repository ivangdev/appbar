"""Modelo: day_closures (cierre manual del dia operativo / corte del dia)."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import Date, DateTime, ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import CreatedAtMixin


class DayClosure(CreatedAtMixin, Base):
    """Cierre manual de un dia operativo: instante real y usuario que cerro.

    Sin fila para una fecha, su periodo cierra automatico a la hora de corte
    configurada (06:00 por defecto, America/Bogota). Reabrir el dia es borrar
    esta fila.
    """

    __tablename__ = "day_closures"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    business_date: Mapped[dt.date] = mapped_column(Date, nullable=False, unique=True)
    closes_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
