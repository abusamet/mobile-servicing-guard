# SPDX-License-Identifier: MIT
from datetime import date

from mobile_servicing_guard.core import (
    audit, drafts, job_row, load_jobs, mask_imei, mask_phone, valid_imei,
)

HEADER = ("job_id,customer,phone,device,imei,fault,technician,received_date,"
          "promised_date,status,estimate_tk,approved_max_tk,advance_tk,final_tk,"
          "paid_tk,checking_fee_tk,parts,condition_noted,accessories,"
          "delivered_date,warranty_days\n")
AS_OF = date(2026, 12, 30)


def run(rows, **kw):
    return audit(load_jobs(HEADER + rows), AS_OF, **kw)


def flags(a, job_id="JC-1"):
    return next(j.flags for j in a.jobs if j.job_id == job_id)


def test_masking():
    assert mask_phone("01711000001") == "***0001"
    assert mask_imei("351111111111111") == "***111"
    assert mask_phone("") == "***"


def test_valid_imei():
    assert valid_imei("351111111111111")
    assert not valid_imei("12345")
    assert not valid_imei("")


def test_overdue_open_job():
    a = run("JC-1,A,01711000001,Galaxy,351111111111111,Display,Rasel,2026-12-20,2026-12-23,repairing,4500,4500,3000,0,0,200,display,yes,SIM,,30\n")
    assert "OVERDUE" in flags(a)


def test_ready_uncollected_not_overdue():
    a = run("JC-1,A,01711000001,Redmi,352222222222222,Battery,Rasel,2026-12-20,2026-12-23,ready,1800,1800,1000,1800,0,200,battery,yes,cover,,30\n")
    assert "READY_UNCOLLECTED" in flags(a)
    assert "OVERDUE" not in flags(a)


def test_long_held():
    a = run("JC-1,A,01711000001,iPhone,353333333333333,Port,Kamal,2026-11-15,2027-01-20,waiting_part,6500,6500,4000,0,0,300,board,yes,charger,,0\n")
    assert "LONG_HELD" in flags(a)


def test_advance_short_for_part():
    a = run("JC-1,A,01711000001,iPhone,353333333333333,Port,Kamal,2026-12-28,2027-01-02,repairing,6500,6500,1000,0,0,300,board,yes,charger,,0\n")
    assert "ADVANCE_SHORT_FOR_PART" in flags(a)


def test_no_part_no_advance_flag():
    a = run("JC-1,A,01711000001,Vivo,354444444444444,Software,Rasel,2026-12-28,2027-01-02,checking,800,800,0,0,0,200,,yes,,,0\n")
    assert "ADVANCE_SHORT_FOR_PART" not in flags(a)


def test_estimate_overrun_no_approval():
    a = run("JC-1,A,01711000001,Realme,354444444444444,Water,Kamal,2026-12-26,2026-12-29,delivered,3000,3000,1500,4200,2700,300,board,yes,SIM,2026-12-29,7\n")
    assert "ESTIMATE_OVERRUN_NO_APPROVAL" in flags(a)


def test_overrun_within_approved_max_ok():
    a = run("JC-1,A,01711000001,Oppo,358888888888888,Camera,Kamal,2026-12-10,2026-12-14,delivered,2200,2500,2200,2400,200,200,camera,yes,cover,2026-12-14,30\n")
    assert "ESTIMATE_OVERRUN_NO_APPROVAL" not in flags(a)


def test_balance_due_after_delivery():
    a = run("JC-1,A,01711000001,Realme,354444444444444,Water,Kamal,2026-12-26,2026-12-29,delivered,3000,4500,1500,4200,1000,300,board,yes,SIM,2026-12-29,7\n")
    assert "BALANCE_DUE" in flags(a)
    assert a.summary["balance_due_tk"] == 1700


def test_refund_due_on_declined():
    a = run("JC-1,A,01711000001,Infinix,355555555555555,Speaker,Rasel,2026-12-18,2026-12-21,declined,1200,1200,1000,0,0,200,,yes,cover,2026-12-22,0\n")
    assert "REFUND_DUE" in flags(a)
    assert a.summary["refund_due_tk"] == 800


def test_declined_not_returned():
    a = run("JC-1,A,01711000001,Infinix,355555555555555,Speaker,Rasel,2026-12-18,2026-12-21,declined,1200,1200,200,0,0,200,,yes,cover,,0\n")
    assert "DECLINED_NOT_RETURNED" in flags(a)


def test_missing_imei_and_condition():
    a = run("JC-1,A,01711000001,Vivo,,Software,Rasel,2026-12-29,,checking,800,800,0,0,0,200,,no,,,0\n")
    f = flags(a)
    assert "MISSING_IMEI" in f and "MISSING_CONDITION_NOTE" in f
    assert "NO_PROMISED_DATE" in f


def test_invalid_imei():
    a = run("JC-1,A,01711000001,Vivo,12345,Software,Rasel,2026-12-29,2027-01-02,checking,800,800,0,0,0,200,,yes,,,0\n")
    assert "IMEI_INVALID" in flags(a)


def test_duplicate_open_imei():
    rows = ("JC-1,A,01711000001,Galaxy,351111111111111,Display,Rasel,2026-12-28,2027-01-02,repairing,4500,4500,3000,0,0,200,display,yes,SIM,,30\n"
            "JC-2,B,01822000002,Galaxy,351111111111111,Touch,Kamal,2026-12-29,2027-01-03,received,4500,4500,3000,0,0,200,display,yes,SIM,,30\n")
    a = run(rows)
    assert "DUPLICATE_OPEN_IMEI" in flags(a, "JC-1")
    assert "DUPLICATE_OPEN_IMEI" in flags(a, "JC-2")


def test_duplicate_job_id():
    rows = ("JC-1,A,01711000001,Galaxy,351111111111111,Display,Rasel,2026-12-28,2027-01-02,repairing,4500,4500,3000,0,0,200,display,yes,SIM,,30\n"
            "JC-1,B,01822000002,Redmi,352222222222222,Battery,Kamal,2026-12-29,2027-01-03,received,1800,1800,1000,0,0,200,battery,yes,cover,,30\n")
    a = run(rows)
    assert all("DUPLICATE_JOB_ID" in j.flags for j in a.jobs)


def test_warranty_active_and_expired():
    rows = ("JC-1,A,01711000001,Oppo,358888888888888,Camera,Kamal,2026-12-10,2026-12-14,delivered,2200,2500,2200,2200,0,200,camera,yes,cover,2026-12-14,30\n"
            "JC-2,B,01822000002,Redmi,352222222222222,Battery,Rasel,2026-11-01,2026-11-05,delivered,1800,1800,1800,1800,0,200,battery,yes,cover,2026-11-05,7\n")
    a = run(rows)
    assert "WARRANTY_ACTIVE" in flags(a, "JC-1")
    assert "WARRANTY_EXPIRED" in flags(a, "JC-2")
    assert a.summary["warranty_active"] == 1
    assert a.summary["flagged_jobs"] == 0  # warranty alone is not a flag


def test_summary_and_technician():
    a = run("JC-1,A,01711000001,Galaxy,351111111111111,Display,Rasel,2026-12-20,2026-12-23,repairing,4500,4500,3000,0,0,200,display,yes,SIM,,30\n")
    assert a.summary["open_jobs"] == 1
    assert a.summary["advance_held_tk"] == 3000
    assert a.summary["by_technician"]["Rasel"] == {"open": 1, "overdue": 1}


def test_job_row_masks_identifiers():
    a = run("JC-1,A,01711000001,Galaxy,351111111111111,Display,Rasel,2026-12-28,2027-01-02,repairing,4500,4500,3000,0,0,200,display,yes,SIM,,30\n")
    row = job_row(a.jobs[0])
    assert row["phone"] == "***0001" and row["imei"] == "***111"


def test_drafts_en_and_bn():
    a = run("JC-1,Sharmin,01822000002,Redmi,352222222222222,Battery,Rasel,2026-12-20,2026-12-23,ready,1800,1800,1000,1800,0,200,battery,yes,cover,,30\n")
    en = drafts(a.jobs[0], "en")
    bn = drafts(a.jobs[0], "bn")
    assert en and "800" in en[0] and "JC-1" in en[0]
    assert bn and "JC-1" in bn[0]
