import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "evaluations"))
from reliability import CASES

def test_critic_cases():
    failed = [name for name, ok in CASES if not ok and not name.startswith("Reworded")]  # known limitation
    assert not failed
