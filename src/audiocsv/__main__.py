"""Allow ``python -m audiocsv``.

The guard matters: on Windows and macOS, multiprocessing starts the speech
process by re-importing the main module. Without the guard the child process
would run the whole program again.
"""

import multiprocessing
import sys

from .cli import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
