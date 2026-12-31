# Mandatory human-in-the-loop Change Proposals for AI-extracted mutations

No AI Command (voice, OCR image/PDF, or text) may write directly to live menus, thalis, prices, availability, or coupons. Every command persists a `PendingChangeProposal` containing the detected action, structured JSON payload, before/after diff, and uncertainty flags. Live business tables mutate only when the Mess Owner explicitly approves (optionally after inline edits), and every approval atomically records an immutable `AuditLog` entry.
