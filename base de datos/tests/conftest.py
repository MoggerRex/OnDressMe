import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ONDRESSME_MODE", "worker")
os.environ.setdefault("WORKER_TOKEN", "test-token")
os.environ.setdefault("WORKER_BIND_IP", "127.0.0.1")
