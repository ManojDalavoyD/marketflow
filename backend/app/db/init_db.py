from app.db.base import Base
from app.db.session import engine

# Import all ORM models so Base.metadata registers every table cleanly
from app.models.approval import ApprovalRequest  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
from app.models.ingestion import IngestedFile, RunSchedule  # noqa: F401
from app.models.partner import Partner, PartnerLayout  # noqa: F401
from app.models.reference import AddressReference, MoversReference, ReferenceDataset  # noqa: F401
from app.models.rules import RuleSet, ToleranceRule  # noqa: F401
from app.models.run import RecordLineage, Run, RunStepMetric  # noqa: F401
from app.models.suppression import StateProductExclusion, SuppressionEntry, SuppressionList  # noqa: F401
from app.models.user import User  # noqa: F401


def init_db() -> None:
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)
