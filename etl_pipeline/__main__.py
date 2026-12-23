"""Allow ``python -m etl_pipeline ...``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
