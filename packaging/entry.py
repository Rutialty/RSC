"""Frozen PyInstaller entry point for RSC (Rutial Sensitivity Calculator)."""

from sens_calc.app import main

if __name__ == "__main__":
    raise SystemExit(main())
