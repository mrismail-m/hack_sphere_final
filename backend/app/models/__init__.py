"""All tables from architecture §3. Importing this package registers them on SQLModel.metadata."""
from backend.app.models.catalog import BulkRule, Price, Product, StockMove
from backend.app.models.customers import Alias, ConversationState, Correction, Customer, PendingQuestion
from backend.app.models.orders import Decision, LedgerEntry, Order, OrderLine, OrderVersion
from backend.app.models.system import AuditLog, ImportRun, Message, ProcessedMessage, Setting, Span, Trace

__all__ = [
    "Alias", "AuditLog", "BulkRule", "ConversationState", "Correction", "Customer", "Decision",
    "ImportRun", "LedgerEntry", "Message", "Order", "OrderLine", "OrderVersion", "PendingQuestion",
    "Price", "ProcessedMessage", "Product", "Setting", "Span", "StockMove", "Trace",
]
