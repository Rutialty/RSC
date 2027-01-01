"""Allow running SensCalc via `python -m sens_calc` on any OS."""

from .app import main

if __name__ == "__main__":
    raise SystemExit(main())
