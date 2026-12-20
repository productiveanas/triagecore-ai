"""Realistic multi-version enterprise compliance, security, and SLA policy corpus.

Contains intentional numeric and polarity contradictions across older vs. newer policy
revisions so contradiction detection and effective-date precedence can be rigorously tested.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class PolicyClause:
    clause_id: str
    doc_id: str
    title: str
    version: str
    effective_date: str  # YYYY-MM-DD
    section: str
    topic: str
    text: str

    def to_dict(self) -> dict:
        return asdict(self)


DEFAULT_CLAUSES: list[PolicyClause] = [
    # --- Topic: breach_notification (NUMERIC CONFLICT: 72 hours vs 24 hours) ---
    PolicyClause(
        clause_id="SLA-2024-4.1",
        doc_id="MSA-SLA-2024",
        title="Master Service Agreement & SLA",
        version="v2.1",
        effective_date="2024-03-01",
        section="4.1",
        topic="breach_notification",
        text="Following a confirmed customer data breach or severe security incident, the operations team must notify affected enterprise clients within 72 hours of initial confirmation.",
    ),
    PolicyClause(
        clause_id="SEC-2026-2.3",
        doc_id="SEC-ADDENDUM-2026",
        title="Security & Incident Response Addendum",
        version="v3.0",
        effective_date="2026-01-15",
        section="2.3",
        topic="breach_notification",
        text="Following a confirmed customer data breach or severe security incident, the operations team must notify affected enterprise clients within 24 hours of initial confirmation.",
    ),
    # --- Topic: log_retention (NUMERIC CONFLICT: 90 days vs 365 days) ---
    PolicyClause(
        clause_id="OPS-2023-6.2",
        doc_id="OPS-RUNBOOK-2023",
        title="Platform Operations Runbook",
        version="v1.4",
        effective_date="2023-08-10",
        section="6.2",
        topic="log_retention",
        text="Production authentication and API access logs must be retained in hot or archive storage for at least 90 days for troubleshooting.",
    ),
    PolicyClause(
        clause_id="COMP-2025-8.1",
        doc_id="AUDIT-STD-2025",
        title="Regulatory Audit & Retention Standard",
        version="v2.0",
        effective_date="2025-11-01",
        section="8.1",
        topic="log_retention",
        text="Production authentication and API access logs must be retained in immutable encrypted storage for at least 365 days to support compliance audits.",
    ),
    # --- Topic: vendor_payout (NUMERIC CONFLICT: $5,000 vs $2,500) ---
    PolicyClause(
        clause_id="FIN-2024-3.4",
        doc_id="FIN-TREASURY-2024",
        title="Treasury & Vendor Payment Policy",
        version="v1.8",
        effective_date="2024-05-20",
        section="3.4",
        topic="vendor_payout",
        text="Single vendor payouts exceeding 5000 USD require dual Maker-Checker sign-off from the finance controller before bank release.",
    ),
    PolicyClause(
        clause_id="FIN-2026-1.2",
        doc_id="FIN-CIRCULAR-2026",
        title="Updated Treasury Control Circular",
        version="v2.2",
        effective_date="2026-02-10",
        section="1.2",
        topic="vendor_payout",
        text="Single vendor payouts exceeding 2500 USD require dual Maker-Checker sign-off from the finance controller before bank release.",
    ),
    # --- Topic: session_timeout (NUMERIC CONFLICT: 60 minutes vs 15 minutes) ---
    PolicyClause(
        clause_id="IAM-2024-5.1",
        doc_id="IAM-STD-2024",
        title="Identity & Access Baseline",
        version="v1.2",
        effective_date="2024-02-14",
        section="5.1",
        topic="session_timeout",
        text="Privileged admin console sessions must automatically expire after 60 minutes of operator inactivity.",
    ),
    PolicyClause(
        clause_id="IAM-2026-5.1",
        doc_id="IAM-STD-2026",
        title="Zero-Trust Identity Policy",
        version="v2.0",
        effective_date="2026-03-05",
        section="5.1",
        topic="session_timeout",
        text="Privileged admin console sessions must automatically expire after 15 minutes of operator inactivity.",
    ),
    # --- Topic: personal_cloud_sync (POLARITY CONFLICT: permitted vs prohibited) ---
    PolicyClause(
        clause_id="IT-2023-2.1",
        doc_id="IT-HANDBOOK-2023",
        title="Remote Work IT Handbook",
        version="v1.0",
        effective_date="2023-06-01",
        section="2.1",
        topic="personal_cloud_sync",
        text="Employees are permitted to back up non-confidential work drafts to personal cloud storage services while traveling remotely.",
    ),
    PolicyClause(
        clause_id="DLP-2025-7.4",
        doc_id="DLP-POLICY-2025",
        title="Data Loss Prevention Standard",
        version="v3.1",
        effective_date="2025-09-12",
        section="7.4",
        topic="personal_cloud_sync",
        text="Employees are strictly prohibited from copying or backing up any work drafts or company files to personal cloud storage services.",
    ),
    # --- Topic: auto_rollback (POLARITY CONFLICT: allowed/required vs forbidden) ---
    PolicyClause(
        clause_id="SRE-2024-9.2",
        doc_id="SRE-PLAYBOOK-2024",
        title="Release & Incident Playbook",
        version="v1.5",
        effective_date="2024-04-01",
        section="9.2",
        topic="auto_rollback",
        text="Automated production rollback scripts are permitted and encouraged to execute immediately without human approval when error rates spike.",
    ),
    PolicyClause(
        clause_id="GOV-2026-4.6",
        doc_id="AI-CHANGE-GOV-2026",
        title="Change Governance & Safety Policy",
        version="v2.0",
        effective_date="2026-01-20",
        section="4.6",
        topic="auto_rollback",
        text="Automated production rollback scripts are forbidden from executing without explicit human-in-the-loop approval for payment or ledger services.",
    ),
    # --- Topic: shared_passwords (POLARITY CONFLICT: allowed for break-glass vs never allowed) ---
    PolicyClause(
        clause_id="OPS-2023-3.8",
        doc_id="OPS-RUNBOOK-2023",
        title="Platform Operations Runbook",
        version="v1.4",
        effective_date="2023-08-10",
        section="3.8",
        topic="shared_passwords",
        text="Shared on-call service passwords are allowed for emergency break-glass database access during night shifts.",
    ),
    PolicyClause(
        clause_id="SEC-2026-6.1",
        doc_id="SEC-ADDENDUM-2026",
        title="Security & Incident Response Addendum",
        version="v3.0",
        effective_date="2026-01-15",
        section="6.1",
        topic="shared_passwords",
        text="Shared on-call service passwords are never allowed; every emergency break-glass session must use an individual short-lived hardware token.",
    ),
    # --- Topic: third_party_ai_uploads (POLARITY CONFLICT: permitted vs banned) ---
    PolicyClause(
        clause_id="ENG-2024-1.7",
        doc_id="ENG-GUIDE-2024",
        title="Engineering Productivity Guidelines",
        version="v1.1",
        effective_date="2024-07-01",
        section="1.7",
        topic="third_party_ai_uploads",
        text="Engineers are allowed to paste internal source code and debug logs into public third-party AI chat assistants to speed up debugging.",
    ),
    PolicyClause(
        clause_id="AI-2026-3.1",
        doc_id="AI-CHANGE-GOV-2026",
        title="Change Governance & Safety Policy",
        version="v2.0",
        effective_date="2026-01-20",
        section="3.1",
        topic="third_party_ai_uploads",
        text="Engineers must not paste internal source code, customer records, or debug logs into public third-party AI chat assistants.",
    ),
    # --- Clean single-version clauses (no contradictions; exact & semantic retrieval tests) ---
    PolicyClause(
        clause_id="SEC-2026-1.1",
        doc_id="SEC-ADDENDUM-2026",
        title="Security & Incident Response Addendum",
        version="v3.0",
        effective_date="2026-01-15",
        section="1.1",
        topic="mfa_requirement",
        text="All workforce email, cloud console, VPN, and code repository logins require phishing-resistant multi-factor authentication (FIDO2 or WebAuthn).",
    ),
    PolicyClause(
        clause_id="SEC-2026-1.4",
        doc_id="SEC-ADDENDUM-2026",
        title="Security & Incident Response Addendum",
        version="v3.0",
        effective_date="2026-01-15",
        section="1.4",
        topic="key_rotation",
        text="Production API signing secrets and TLS certificates must rotate automatically every 90 days with zero manual copy-paste into source control.",
    ),
    PolicyClause(
        clause_id="OPS-2025-2.2",
        doc_id="AUDIT-STD-2025",
        title="Regulatory Audit & Retention Standard",
        version="v2.0",
        effective_date="2025-11-01",
        section="2.2",
        topic="backup_drills",
        text="Engineering teams perform quarterly disaster-recovery restore drills verifying Recovery Point Objective under 15 minutes and Recovery Time Objective under 60 minutes.",
    ),
    PolicyClause(
        clause_id="SLA-2024-5.2",
        doc_id="MSA-SLA-2024",
        title="Master Service Agreement & SLA",
        version="v2.1",
        effective_date="2024-03-01",
        section="5.2",
        topic="uptime_sla",
        text="Core production APIs carry a 99.95% monthly uptime availability commitment, excluding scheduled Sunday maintenance windows announced 7 days ahead.",
    ),
    PolicyClause(
        clause_id="DLP-2025-4.3",
        doc_id="DLP-POLICY-2025",
        title="Data Loss Prevention Standard",
        version="v3.1",
        effective_date="2025-09-12",
        section="4.3",
        topic="encryption_standards",
        text="Sensitive customer data must be encrypted in transit using TLS 1.3 and at rest using AES-256 with hardware-backed envelope key management.",
    ),
    PolicyClause(
        clause_id="FIN-2026-2.5",
        doc_id="FIN-CIRCULAR-2026",
        title="Updated Treasury Control Circular",
        version="v2.2",
        effective_date="2026-02-10",
        section="2.5",
        topic="expense_reimbursement",
        text="Approved employee business travel and conference receipts are reimbursed within 10 business days via direct bank deposit.",
    ),
    PolicyClause(
        clause_id="SRE-2024-6.4",
        doc_id="SRE-PLAYBOOK-2024",
        title="Release & Incident Playbook",
        version="v1.5",
        effective_date="2024-04-01",
        section="6.4",
        topic="postmortem_sla",
        text="Every Severity-1 or Severity-2 outage requires a blameless postmortem report documenting root cause, timeline, and preventive owners within 5 business days.",
    ),
    PolicyClause(
        clause_id="HR-2025-1.3",
        doc_id="PEOPLE-POLICY-2025",
        title="Remote Engineering People Policy",
        version="v1.0",
        effective_date="2025-04-01",
        section="1.3",
        topic="onboarding_access",
        text="New engineers receive least-privilege sandbox access on day one; production database read access requires manager sign-off and completion of security training.",
    ),
    PolicyClause(
        clause_id="DLP-2025-9.1",
        doc_id="DLP-POLICY-2025",
        title="Data Loss Prevention Standard",
        version="v3.1",
        effective_date="2025-09-12",
        section="9.1",
        topic="data_deletion",
        text="Verified customer erasure requests under privacy regulations must complete deletion across primary databases within 30 days and record a cryptographic receipt.",
    ),
    PolicyClause(
        clause_id="ENG-2024-4.2",
        doc_id="ENG-GUIDE-2024",
        title="Engineering Productivity Guidelines",
        version="v1.1",
        effective_date="2024-07-01",
        section="4.2",
        topic="code_review",
        text="Every pull request targeting the main branch requires at least one peer approval and green automated CI tests before merging.",
    ),
]
