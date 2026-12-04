import subprocess
import sys
from pathlib import Path


def test_sample_shocks():
    output = subprocess.check_output(
        [
            sys.executable,
            "portfolio.py",
            "examples/sample_holdings.csv",
            "--shock",
            "AAA",
            "-20",
            "--shock",
            "BBB",
            "-10",
        ],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
    )
    assert output.splitlines() == [
        "Portfolio impact: -13.0%",
        "Symbol        Before     After   Impact (pp)",
        "AAA            50.0%     46.0%         -10.0",
        "BBB            30.0%     31.0%          -3.0",
        "CCC            20.0%     23.0%          +0.0",
    ]
