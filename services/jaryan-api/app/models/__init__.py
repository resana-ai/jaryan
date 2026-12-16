"""The tables, defined once for every service in ``jaryan_common.models``."""

from jaryan_common import models as _all

from app.models.alerts import *  # noqa: F403
from app.models.jobs import *  # noqa: F403
from app.models.outbox import *  # noqa: F403
from app.models.tracker import *  # noqa: F403
from app.models.users import *  # noqa: F403

Base = _all.Base
