"""Tests never write to the person's own job-time history (~/.sfcp/history.jsonl): it drives the plan's estimates."""
import os
import tempfile

os.environ["SFCP_HISTORY"] = os.path.join(tempfile.mkdtemp(prefix="sfcp_hist_"), "history.jsonl")