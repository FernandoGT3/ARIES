"""Versioned, dry-run-by-default entrypoint for protected S43-P maintenance."""

from .operational import main

if __name__ == "__main__":
    main()
