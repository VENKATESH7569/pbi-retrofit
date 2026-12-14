"""`python -m pbi_retrofit` (on Windows: `py -m pbi_retrofit`) works when the command is not on PATH."""
import sys

from .cli import main

sys.exit(main())
