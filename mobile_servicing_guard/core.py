# SPDX-License-Identifier: MIT
"""Offline job-card audit for Bangladesh mobile servicing / repair shops.

Reads a CSV export of repair job cards and flags the disputes that cost
shops money: estimate overruns without customer approval, advances too
small to cover ordered parts, overdue and uncollected phones, balances
still due after delivery, refunds owed on declined jobs, missing
condition notes / IMEIs, duplicate open jobs for the same phone, and
repair-warranty windows. No network, no database — CSV in, report out.
Phone numbers and IMEIs are masked in every report.
"""
from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional

OPEN_STATUSES = {"received", "checking", "waiting_part", "repairing", "ready"}
CLOSED_STATUSES = {"delivered", "declined", "returned_unrepaired"}
ALL_STATUSES = OPEN_STATUSES | CLOSED_STATUSES


def _num(value: str) -> float:
    value = (value or "").strip().replace(",", "")
    if not value:
        return 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def _date(value: str) -> Optional[date]:
    value = (value or "").strip()
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def mask_phone(phone: str) -> str:
    digits = "".join(c for c in (phone or "") if c.isdigit())
    if len(digits) < 4:
        return "***"
    return "***" + digits[-4:]


def mask_imei(imei: str) -> str:
    digits = "".join(c for c in (imei or "") if c.isdigit())
    if len(digits) < 3:
        return "***"
    return "***" + digits[-3:]


def valid_imei(imei: str) -> bool:
    digits = "".join(c for c in (imei or "") if c.isdigit())
    return len(digits) == 15


@dataclass
class Job:
    job_id: str
    customer: str = ""
    phone: str = ""
    device: str = ""
    imei: str = ""
    fault: str = ""
    technician: str = ""
    received: Optional[date] = None
    promised: Optional[date] = None
    delivered: Optional[date] = None
    status: str = "received"
    estimate: float = 0.0
    approved_max: float = 0.0
    advance: float = 0.0
    final: float = 0.0
    paid: float = 0.0
    checking_fee: float = 0.0
    parts: str = ""
    condition_noted: bool = False
    accessories: str = ""
    warranty_days: int = 0
    flags: List[str] = field(default_factory=list)

    @property
    def is_open(self) -> bool:
        return self.status in OPEN_STATUSES

    @property
    def balance_due(self) -> float:
        if self.status != "delivered":
            return 0.0
        return max(0.0, self.final - self.advance - self.paid)

    @property
    def refund_due(self) -> float:
        if self.status in ("declined", "returned_unrepaired"):
            return max(0.0, self.advance - self.checking_fee - self.paid)
        if self.status == "delivered":
            return max(0.0, self.advance + self.paid - self.final)
        return 0.0

    @property
    def approval_ceiling(self) -> float:
        return self.approved_max if self.approved_max > 0 else self.estimate

    def warranty_end(self) -> Optional[date]:
        if self.delivered and self.warranty_days > 0:
            return self.delivered + timedelta(days=self.warranty_days)
        return None


def parse_jobs(rows: Iterable[Dict[str, str]]) -> List[Job]:
    jobs = []
    for row in rows:
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        if not r.get("job_id"):
            continue
        status = r.get("status", "received").lower().replace(" ", "_") or "received"
        jobs.append(Job(
            job_id=r["job_id"],
            customer=r.get("customer", ""),
            phone=r.get("phone", ""),
            device=r.get("device", ""),
            imei=r.get("imei", ""),
            fault=r.get("fault", ""),
            technician=r.get("technician", ""),
            received=_date(r.get("received_date", "")),
            promised=_date(r.get("promised_date", "")),
            delivered=_date(r.get("delivered_date", "")),
            status=status if status in ALL_STATUSES else "received",
            estimate=_num(r.get("estimate_tk", "")),
            approved_max=_num(r.get("approved_max_tk", "")),
            advance=_num(r.get("advance_tk", "")),
            final=_num(r.get("final_tk", "")),
            paid=_num(r.get("paid_tk", "")),
            checking_fee=_num(r.get("checking_fee_tk", "")),
            parts=r.get("parts", ""),
            condition_noted=r.get("condition_noted", "").lower() in ("yes", "y", "true", "1"),
            accessories=r.get("accessories", ""),
            warranty_days=int(_num(r.get("warranty_days", ""))),
        ))
    return jobs


def load_jobs(text: str) -> List[Job]:
    return parse_jobs(csv.DictReader(io.StringIO(text)))


@dataclass
class Audit:
    as_of: date
    jobs: List[Job]
    summary: Dict[str, object]


def audit(jobs: List[Job], as_of: date, advance_ratio: float = 0.5,
          long_held_days: int = 30) -> Audit:
    id_counts = Counter(j.job_id for j in jobs)
    open_imei = Counter(
        "".join(c for c in j.imei if c.isdigit())
        for j in jobs if j.is_open and valid_imei(j.imei))

    for j in jobs:
        f = j.flags
        if id_counts[j.job_id] > 1:
            f.append("DUPLICATE_JOB_ID")
        if not j.imei:
            f.append("MISSING_IMEI")
        elif not valid_imei(j.imei):
            f.append("IMEI_INVALID")
        if j.is_open and valid_imei(j.imei) and open_imei["".join(c for c in j.imei if c.isdigit())] > 1:
            f.append("DUPLICATE_OPEN_IMEI")
        if not j.condition_noted:
            f.append("MISSING_CONDITION_NOTE")
        if j.is_open and j.estimate <= 0:
            f.append("NO_ESTIMATE")
        if j.is_open and j.promised is None:
            f.append("NO_PROMISED_DATE")
        if j.is_open and j.promised and j.promised < as_of:
            f.append("READY_UNCOLLECTED" if j.status == "ready" else "OVERDUE")
        if j.is_open and j.received and (as_of - j.received).days > long_held_days:
            f.append("LONG_HELD")
        if j.parts and j.is_open and j.estimate > 0 and j.advance < advance_ratio * j.estimate:
            f.append("ADVANCE_SHORT_FOR_PART")
        if j.final > 0 and j.approval_ceiling > 0 and j.final > j.approval_ceiling:
            f.append("ESTIMATE_OVERRUN_NO_APPROVAL")
        if j.balance_due > 0:
            f.append("BALANCE_DUE")
        if j.refund_due > 0:
            f.append("REFUND_DUE")
        if j.status in ("declined", "returned_unrepaired") and j.delivered is None \
                and j.received and (as_of - j.received).days > 7:
            f.append("DECLINED_NOT_RETURNED")
        end = j.warranty_end()
        if end is not None:
            f.append("WARRANTY_ACTIVE" if as_of <= end else "WARRANTY_EXPIRED")

    by_status = Counter(j.status for j in jobs)
    by_tech: Dict[str, Dict[str, int]] = defaultdict(lambda: {"open": 0, "overdue": 0})
    for j in jobs:
        if j.technician and j.is_open:
            by_tech[j.technician]["open"] += 1
            if "OVERDUE" in j.flags or "READY_UNCOLLECTED" in j.flags:
                by_tech[j.technician]["overdue"] += 1

    flagged = [j for j in jobs if any(not x.startswith("WARRANTY_") for x in j.flags)]
    summary = {
        "total_jobs": len(jobs),
        "open_jobs": sum(1 for j in jobs if j.is_open),
        "by_status": dict(sorted(by_status.items())),
        "overdue": sum(1 for j in jobs if "OVERDUE" in j.flags),
        "ready_uncollected": sum(1 for j in jobs if "READY_UNCOLLECTED" in j.flags),
        "long_held": sum(1 for j in jobs if "LONG_HELD" in j.flags),
        "overrun_no_approval": sum(1 for j in jobs if "ESTIMATE_OVERRUN_NO_APPROVAL" in j.flags),
        "balance_due_tk": round(sum(j.balance_due for j in jobs), 2),
        "refund_due_tk": round(sum(j.refund_due for j in jobs), 2),
        "advance_held_tk": round(sum(j.advance for j in jobs if j.is_open), 2),
        "warranty_active": sum(1 for j in jobs if "WARRANTY_ACTIVE" in j.flags),
        "flagged_jobs": len(flagged),
        "by_technician": {k: dict(v) for k, v in sorted(by_tech.items())},
    }
    return Audit(as_of=as_of, jobs=jobs, summary=summary)


def job_row(j: Job) -> Dict[str, object]:
    end = j.warranty_end()
    return {
        "job_id": j.job_id, "customer": j.customer, "phone": mask_phone(j.phone),
        "device": j.device, "imei": mask_imei(j.imei), "status": j.status,
        "technician": j.technician,
        "received_date": j.received.isoformat() if j.received else "",
        "promised_date": j.promised.isoformat() if j.promised else "",
        "estimate_tk": j.estimate, "approved_max_tk": j.approved_max,
        "advance_tk": j.advance, "final_tk": j.final, "paid_tk": j.paid,
        "balance_due_tk": round(j.balance_due, 2),
        "refund_due_tk": round(j.refund_due, 2),
        "warranty_end": end.isoformat() if end else "",
        "flags": ";".join(j.flags),
    }


def drafts(j: Job, lang: str = "en") -> List[str]:
    out = []
    name = j.customer or ("গ্রাহক" if lang == "bn" else "customer")
    if "READY_UNCOLLECTED" in j.flags:
        due = max(0.0, (j.final or j.estimate) - j.advance)
        out.append(
            f"আসসালামু আলাইকুম {name}, আপনার {j.device} সার্ভিসিং শেষ, দোকান থেকে সংগ্রহ করুন। বাকি টাকা: {due:.0f} টাকা। জব নং {j.job_id}।"
            if lang == "bn" else
            f"Hello {name}, your {j.device} repair is ready for collection. Balance to pay: Tk {due:.0f}. Job no {j.job_id}.")
    if "OVERDUE" in j.flags:
        out.append(
            f"আসসালামু আলাইকুম {name}, আপনার {j.device}-এর কাজে একটু দেরি হচ্ছে, দুঃখিত। নতুন তারিখ জানিয়ে দিচ্ছি শীঘ্রই। জব নং {j.job_id}।"
            if lang == "bn" else
            f"Hello {name}, sorry — your {j.device} repair is taking longer than promised. We will confirm a new date shortly. Job no {j.job_id}.")
    if "ESTIMATE_OVERRUN_NO_APPROVAL" in j.flags:
        out.append(
            f"আসসালামু আলাইকুম {name}, আপনার {j.device}-এ অতিরিক্ত কাজ লেগেছে, খরচ হবে {j.final:.0f} টাকা (আগের অনুমোদন {j.approval_ceiling:.0f} টাকা)। অনুমতি দিলে কাজ শেষ করব। জব নং {j.job_id}।"
            if lang == "bn" else
            f"Hello {name}, your {j.device} needs extra work; total will be Tk {j.final:.0f} (you approved up to Tk {j.approval_ceiling:.0f}). Please confirm before we proceed. Job no {j.job_id}.")
    if "REFUND_DUE" in j.flags:
        out.append(
            f"আসসালামু আলাইকুম {name}, আপনার অগ্রিমের {j.refund_due:.0f} টাকা ফেরত পাবেন। দোকানে এসে জব নং {j.job_id} বললেই হবে।"
            if lang == "bn" else
            f"Hello {name}, Tk {j.refund_due:.0f} of your advance is refundable. Please collect it from the shop quoting job no {j.job_id}.")
    return out


def render_text(a: Audit, lang: str = "en") -> str:
    s = a.summary
    lines = [
        f"Mobile Servicing Guard — audit as of {a.as_of.isoformat()}",
        f"Jobs: {s['total_jobs']} total, {s['open_jobs']} open, {s['flagged_jobs']} flagged",
        f"By status: {s['by_status']}",
        f"Overdue: {s['overdue']} | Ready uncollected: {s['ready_uncollected']} | Long held: {s['long_held']}",
        f"Estimate overruns without approval: {s['overrun_no_approval']}",
        f"Balance due: Tk {s['balance_due_tk']:.0f} | Refund due: Tk {s['refund_due_tk']:.0f} | Advance held (open): Tk {s['advance_held_tk']:.0f}",
        f"Repair warranties still active: {s['warranty_active']}",
        "",
        "Flagged jobs:",
    ]
    for j in a.jobs:
        real = [x for x in j.flags if not x.startswith("WARRANTY_")]
        if not real:
            continue
        lines.append(
            f"- {j.job_id} {j.customer} {mask_phone(j.phone)} {j.device} "
            f"IMEI {mask_imei(j.imei)} [{j.status}] {', '.join(real)}")
        for d in drafts(j, lang):
            lines.append(f"    draft: {d}")
    if s["by_technician"]:
        lines += ["", "Technicians (open/overdue):"]
        for tech, v in s["by_technician"].items():
            lines.append(f"- {tech}: {v['open']} open, {v['overdue']} overdue")
    return "\n".join(lines) + "\n"
