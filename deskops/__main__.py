"""Entry point for ``python -m deskops``: dispatch to the same CLI as the ``deskops`` script."""

from .cli.thin import main

if __name__ == "__main__":
    raise SystemExit(main())
