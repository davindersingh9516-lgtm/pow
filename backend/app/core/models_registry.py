"""Imports every module's models so Base.metadata sees all tables.

Alembic's env.py (and any create_all) imports this module; add new model modules here.
"""

from app.modules.attestation import models as attestation_models  # noqa: F401
from app.modules.disputes import models as disputes_models  # noqa: F401
from app.modules.notifications import models as notifications_models  # noqa: F401
from app.modules.proofs import models as proofs_models  # noqa: F401
from app.modules.safety import models as safety_models  # noqa: F401
from app.modules.tasks import models as tasks_models  # noqa: F401
from app.modules.users import models as users_models  # noqa: F401
from app.modules.wallet import models as wallet_models  # noqa: F401
