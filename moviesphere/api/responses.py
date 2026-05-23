from typing import Any, Dict, Optional

from moviesphere.core.errors import api_created, api_ok
from moviesphere.database.session import jsonable


def ok(data: Any = None, mesaj: Optional[str] = None) -> Dict[str, Any]:
    return api_ok(jsonable(data), mesaj)


def created(data: Any = None) -> Dict[str, Any]:
    return api_created(jsonable(data))


def positive_limit(value: Optional[int], default: int) -> int:
    return value if value is not None and value > 0 else default

