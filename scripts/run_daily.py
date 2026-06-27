#!/usr/bin/env python
"""Entry point for a daily scheduled run (e.g. cron at 3:45pm IST)."""
import sys

from algotrader.cli import main

if __name__ == "__main__":
    sys.exit(main(["run"]))
