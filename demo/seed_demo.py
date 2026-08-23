#!/usr/bin/env python3
"""demo/seed_demo.py — populate the vault with sample data so the dashboard is explorable.

Every file this script writes is clearly marked as demo data and is prefixed `demo_`
so it can be removed cleanly. No credentials, no network calls, no API keys.

    python demo/seed_demo.py            # seed
    python demo/seed_demo.py --clean    # remove everything this script created

Then start the dashboard and open http://localhost:8765

    python dashboard/server.py

Why this exists: without sample data the dashboard renders correctly but shows
zeros and "Offline" everywhere, which tells a first-time reader nothing about what
the system does. Seeding makes the data model visible in thirty seconds.
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAULT = ROOT / "AI_Employee_Vault"
LOGS = ROOT / "logs"
DEMO_PREFIX = "demo_"

NOW = datetime.now()


def ts(minutes_ago: int) -> str:
    return (NOW - timedelta(minutes=minutes_ago)).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Sample tasks — the shape of a real item flowing through the system
# ---------------------------------------------------------------------------

NEEDS_ACTION = [
    {
        "name": "gmail_invoice_query",
        "fm": {
            "type": "email", "source": "gmail", "status": "unprocessed",
            "priority": "high", "from": "accounts@northwind.co",
            "subject": "Invoice INV-2291 — payment confirmation?",
        },
        "body": "Client is asking whether we received payment for INV-2291 ($1,850).\n"
                "Needs a check against the accounting notes before replying.",
    },
    {
        "name": "whatsapp_bulk_order",
        "fm": {
            "type": "whatsapp", "source": "whatsapp", "status": "unprocessed",
            "priority": "high", "from": "+92 300 2214xxx",
            "subject": "Bulk order — 40 units, delivery to DHA Phase 6",
        },
        "body": "Customer wants 40 units delivered Thursday. Needs stock check and a\n"
                "payment link. Conversation is in Urdu + English.",
    },
    {
        "name": "linkedin_inbound_lead",
        "fm": {
            "type": "linkedin", "source": "linkedin", "status": "unprocessed",
            "priority": "normal", "from": "Sarah Whitfield",
            "subject": "Inbound — automation for a 14-rep sales team",
        },
        "body": "Inbound enquiry about sales-agent automation. Fits the ICP.\n"
                "Qualify, then draft a reply for approval.",
    },
]

IN_PROGRESS = [
    {
        "name": "weekly_revenue_report",
        "fm": {
            "type": "task", "source": "schedule", "status": "claimed",
            "priority": "normal", "from": "orchestrator",
            "subject": "Weekly revenue report — aggregating the month",
        },
        "body": "Aggregating invoices, expenses and outstanding balances from the\n"
                "vault. Writes the summary back into Accounting/.",
    },
    {
        "name": "inbox_triage_batch",
        "fm": {
            "type": "email", "source": "gmail", "status": "claimed",
            "priority": "normal", "from": "orchestrator",
            "subject": "Inbox triage — 23 messages classified",
        },
        "body": "Classifying overnight mail into action / archive / escalate.\n"
                "18 auto-archived, 3 promoted to Needs_Action, 2 escalated.",
    },
]

PENDING_APPROVAL = [
    {
        "name": "reply_northwind_invoice",
        "fm": {
            "type": "email", "action_type": "send_email", "status": "pending_approval",
            "priority": "high", "from": "agent",
            "subject": "APPROVAL — reply to accounts@northwind.co",
        },
        "body": "Drafted reply confirming INV-2291 cleared on 19 Aug, with the receipt\n"
                "attached.\n\n"
                "**Waiting for human approval — nothing is sent until approved.**",
    },
    {
        "name": "post_linkedin_case_study",
        "fm": {
            "type": "linkedin", "action_type": "post_linkedin", "status": "pending_approval",
            "priority": "normal", "from": "agent",
            "subject": "APPROVAL — LinkedIn post: support-agent case study",
        },
        "body": "Drafted a post on the support agent resolving 80% of tickets.\n\n"
                "**Waiting for human approval — nothing is published until approved.**",
    },
]

DONE = [
    ("payment_reminder_batch", "Sent 6 payment reminders", "send_email"),
    ("q3_plan_drafted", "Q3 automation plan drafted", "create_plan"),
    ("whatsapp_order_1173", "Order #1173 confirmed by hand", "escalated"),
    ("weekly_audit_report", "Weekly audit written to Logs/", "weekly_audit"),
    ("ceo_briefing_mon", "CEO briefing delivered 08:00", "ceo_briefing"),
    ("linkedin_reply_sarah", "Replied to inbound lead", "post_linkedin"),
    ("followup_batch_aug", "12 follow-ups sent", "send_email"),
    ("linkedin_post_case_study", "Case-study post published", "post_linkedin"),
    ("inbox_zero_tuesday", "Inbox cleared — 31 messages", "process_inbox"),
    ("stock_alert_resolved", "Low-stock alert resolved", "notify"),
    ("weekly_audit_aug", "Weekly audit written to Logs/", "weekly_audit"),
    ("ceo_briefing_tue", "CEO briefing delivered 08:00", "ceo_briefing"),
    ("inbox_triage_wed", "Inbox triaged — 18 archived", "process_inbox"),
    ("plan_review_aug", "August plan reviewed and closed", "create_plan"),
]

# Matches the schema written by orchestrator/audit_logger.py:
#   timestamp · action_type · actor · target · approval_status · approved_by · result
ACTIVITY = [
    (2, "send_email", "agent", "accounts@northwind.co", "approved", "hamza", "success"),
    (5, "send_email", "agent", "APPROVAL QUEUED — northwind reply", "pending", "", ""),
    (9, "process_inbox", "gmail_watcher", "3 new · 2 deduped", "auto", "", "success"),
    (14, "create_plan", "agent", "PLAN_q3_automation.md", "auto", "", "success"),
    (21, "post_linkedin", "linkedin_mcp", "429 rate limit — backoff 8s", "auto", "", "error"),
    (23, "post_linkedin", "retry_handler", "recovered on attempt 3/5", "auto", "", "success"),
    (34, "escalated", "whatsapp_watcher", "Order #1173 — needs a human", "pending", "", ""),
    (48, "send_email", "email_mcp", "6 payment reminders", "approved", "hamza", "success"),
    (61, "weekly_audit", "audit_logger", "rotated — 90-day retention", "auto", "", "success"),
    (77, "health_check", "watchdog", "all 4 watchers healthy", "auto", "", "success"),
]

DASHBOARD_MD = """---
last_updated: "{now}"
agent_version: "1.0-silver"
vault_path: "AI_Employee_Vault"
writer: demo
---

# AI Employee — Command Dashboard

> **DEMO DATA.** Generated by `demo/seed_demo.py`. Remove with `--clean`.

---

## System Status

| Component        | Status    | Last Check |
|------------------|-----------|------------|
| Gmail Watcher    | Online    | {hhmm} |
| WhatsApp Watcher | Online    | {hhmm} |
| Finance Watcher  | Online    | {hhmm} |
| Orchestrator.py  | Online    | {hhmm} |
| Claude Code      | Online    | {hhmm} |

---

## Financial Snapshot

| Metric               | Value      | Target   | Alert If       |
|----------------------|------------|----------|----------------|
| Bank Balance         | $12,480.00 | —        | < $500         |
| Revenue MTD          | $8,650.00  | $10,000  | —              |
| Outstanding Invoices | 4          | 0        | > 5            |
| Monthly Expenses     | $3,120.00  | —        | > $5,000       |

---

## Notes

Figures above are illustrative sample data for exploring the dashboard.
"""


def write_task(folder: Path, name: str, fm: dict, body: str, age_min: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    lines = ["---"]
    lines += [f"{k}: {v}" for k, v in fm.items()]
    lines += [f"created: {ts(age_min)}", "demo: true", "---", "", body, ""]
    (folder / f"{DEMO_PREFIX}{name}.md").write_text("\n".join(lines), encoding="utf-8")


def seed() -> None:
    for i, t in enumerate(NEEDS_ACTION):
        write_task(VAULT / "Needs_Action", t["name"], t["fm"], t["body"], 4 + i * 7)
    for i, t in enumerate(IN_PROGRESS):
        write_task(VAULT / "In_Progress" / "local", t["name"], t["fm"], t["body"], 11 + i * 9)
    for i, t in enumerate(PENDING_APPROVAL):
        write_task(VAULT / "Pending_Approval", t["name"], t["fm"], t["body"], 3 + i * 6)
    for i, (name, subject, action) in enumerate(DONE):
        write_task(
            VAULT / "Done", name,
            {"type": "task", "status": "done", "action_type": action,
             "from": "agent", "subject": subject},
            f"Completed: {subject}", 90 + i * 45,
        )

    # activity log the dashboard reads
    logs_dir = VAULT / "Logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    entries = [
        {
            "timestamp": ts(m), "action_type": atype, "actor": actor,
            "target": target, "parameters": {}, "approval_status": approval,
            "approved_by": by, "result": result, "demo": True,
        }
        for m, atype, actor, target, approval, by, result in ACTIVITY
    ]
    (logs_dir / f"{NOW.strftime('%Y-%m-%d')}.json").write_text(
        json.dumps(entries, indent=2), encoding="utf-8"
    )

    # a plan and a briefing
    plans = VAULT / "Plans"
    plans.mkdir(parents=True, exist_ok=True)
    (plans / f"PLAN_{DEMO_PREFIX}q3_automation.md").write_text(
        f"---\nstatus: active\ncreated: {ts(1440)}\ndemo: true\n---\n\n"
        "# Plan — Q3 back-office automation\n\n"
        "1. Route invoicing reminders through the email skill\n"
        "2. Route all support mail through the triage skill\n"
        "3. Weekly revenue report on autopilot\n", encoding="utf-8")

    briefings = VAULT / "Briefings"
    briefings.mkdir(parents=True, exist_ok=True)
    (briefings / f"{DEMO_PREFIX}briefing_{NOW.strftime('%Y-%m-%d')}.md").write_text(
        f"---\ncreated: {ts(120)}\ndemo: true\n---\n\n"
        "# CEO Briefing\n\n"
        "- 3 items need action, 2 awaiting your approval\n"
        "- Revenue MTD $8,650 against a $10,000 target\n"
        "- One LinkedIn rate-limit, recovered automatically\n", encoding="utf-8")

    # component heartbeats — dashboard marks a component Online if its log
    # was touched in the last 5 minutes
    LOGS.mkdir(parents=True, exist_ok=True)
    for comp in ["orchestrator", "gmail-watcher", "whatsapp-watcher",
                 "filesystem-watcher", "watchdog"]:
        (LOGS / f"{comp}-out.log").write_text(
            f"[{ts(1)}] {comp} heartbeat — demo mode\n", encoding="utf-8")

    dash = VAULT / "Dashboard.md"
    backup = VAULT / "Dashboard.md.orig"
    if dash.exists() and not backup.exists():
        shutil.copy2(dash, backup)
    dash.write_text(
        DASHBOARD_MD.format(now=NOW.isoformat(timespec="seconds"),
                            hhmm=NOW.strftime("%H:%M")),
        encoding="utf-8")

    print("Seeded demo data.")
    print("  Needs Action     :", len(NEEDS_ACTION))
    print("  In Progress      :", len(IN_PROGRESS))
    print("  Pending Approval :", len(PENDING_APPROVAL))
    print("  Done             :", len(DONE))
    print("  Activity entries :", len(ACTIVITY))
    print()
    print("Next:  python dashboard/server.py   ->  http://localhost:8765")


def clean() -> None:
    removed = 0
    for p in VAULT.rglob(f"{DEMO_PREFIX}*.md"):
        p.unlink()
        removed += 1
    for p in VAULT.rglob(f"PLAN_{DEMO_PREFIX}*.md"):
        if p.exists():
            p.unlink()
            removed += 1
    log_today = VAULT / "Logs" / f"{NOW.strftime('%Y-%m-%d')}.json"
    if log_today.exists():
        log_today.unlink()
        removed += 1
    if LOGS.exists():
        for p in LOGS.glob("*-out.log"):
            p.unlink()
            removed += 1
    backup = VAULT / "Dashboard.md.orig"
    if backup.exists():
        shutil.move(str(backup), str(VAULT / "Dashboard.md"))
        print("Restored original Dashboard.md")
    print(f"Removed {removed} demo files.")


if __name__ == "__main__":
    if "--clean" in sys.argv:
        clean()
    else:
        seed()
