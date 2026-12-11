import os
import tempfile

# Never touch the developer's ugentix.db: tests get a throw-away database (so they can be re-run).
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(prefix="ugentix-test-"), "test.db")
# Run checkpoints too: a checkpoint left in the repository would be resumed by the next test run.
os.environ["UGENTIX_CHECKPOINT_DIR"] = tempfile.mkdtemp(prefix="ugentix-test-checkpoints-")
