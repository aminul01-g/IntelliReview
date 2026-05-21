import os
import sys

# Add the project root to the sys path so we can import from api
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from api.database import engine, Base
from api.models.ignored_rules import IgnoredRule

def run():
    print("Creating ignored_rules table...")
    IgnoredRule.__table__.create(bind=engine, checkfirst=True)
    print("Table ignored_rules created successfully.")

if __name__ == "__main__":
    run()
