"""Path-friendly wrapper for the main evaluation CLI."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from run_eval import main

if __name__ == "__main__":
    main()
