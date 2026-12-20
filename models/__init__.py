"""Importing this package registers every model with SQLAlchemy's metadata."""
from models.activity_log import ActivityLog
from models.base import Base
from models.book import Book
from models.book_copy import BookCopy
from models.issue_transaction import IssueTransaction
from models.member import Member
from models.notification import Notification
from models.quality import QualityEvent, QualitySnapshot
from models.reservation import Reservation
from models.setting import LibrarySetting
from models.supplier import BookSupply, BookSupplyItem, Supplier
from models.support_ticket import SupportTicket
from models.user import User

__all__ = [
    "ActivityLog",
    "Base",
    "Book",
    "BookCopy",
    "BookSupply",
    "BookSupplyItem",
    "IssueTransaction",
    "LibrarySetting",
    "Member",
    "Notification",
    "QualityEvent",
    "QualitySnapshot",
    "Reservation",
    "Supplier",
    "SupportTicket",
    "User",
]
