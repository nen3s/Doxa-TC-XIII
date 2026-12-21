import os
import tempfile
from pathlib import Path


os.environ["MOCK_BACKEND"] = "true"
os.environ["HITL_STATE_PATH"] = str(
    Path(tempfile.mkdtemp(prefix="doxa-ai-tests-")) / "hitl_actions.json"
)
