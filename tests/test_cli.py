# SPDX-License-Identifier: MIT
import json
import os

from mobile_servicing_guard.cli import main

EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "jobs.csv")


def test_cli_text(capsys):
    assert main(["audit", EXAMPLE, "--as-of", "2026-12-30"]) == 0
    out = capsys.readouterr().out
    assert "Mobile Servicing Guard" in out
    assert "READY_UNCOLLECTED" in out
    assert "01711000001" not in out  # phone masked
    assert "351111111111111" not in out  # IMEI masked


def test_cli_json(capsys):
    assert main(["audit", EXAMPLE, "--as-of", "2026-12-30", "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["total_jobs"] == 8
    assert data["summary"]["ready_uncollected"] == 1


def test_cli_csv_and_bn(capsys):
    assert main(["audit", EXAMPLE, "--as-of", "2026-12-30", "--format", "csv"]) == 0
    assert "job_id" in capsys.readouterr().out
    assert main(["audit", EXAMPLE, "--as-of", "2026-12-30", "--lang", "bn"]) == 0
    assert "জব নং" in capsys.readouterr().out


def test_cli_strict(capsys):
    assert main(["audit", EXAMPLE, "--as-of", "2026-12-30", "--strict"]) == 1
