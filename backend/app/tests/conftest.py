import os, sys

# Make backend/app importable (models, services, ...) however pytest is launched.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
