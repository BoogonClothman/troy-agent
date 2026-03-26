"""Troy Agent - Natural language controlled PC control center.

Thin wrapper that delegates to troy.cli.main().
Kept for convenience: `python main.py` still works from the project root.
"""

from troy.cli import main

if __name__ == "__main__":
    main()
