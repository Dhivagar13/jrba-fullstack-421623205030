import os
import sys

# Make the project root importable (app.py, pricing.py) however pytest is launched.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
