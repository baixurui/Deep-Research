from enum import StrEnum
from sqlalchemy import Enum


def enum_values(enum_cls: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_cls]


def value_enum(enum_cls: type[StrEnum], name: str, *, create_type: bool = True) -> Enum:
    return Enum(enum_cls, name=name, values_callable=enum_values, create_type=create_type)
