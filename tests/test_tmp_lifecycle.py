import subprocess
import tempfile
from pathlib import Path

from .common import install_test_addons, dropdb, make_addons_dir

# Alert marker: when it shows up in the CI log, a human or an agent must
# verify that temporary files are being released correctly.
ALERT_TMP = "ALERT-TMP: temporary files not released, verification required"


def _snapshot_tmp():
    """Top-level entries in the tmp dir, excluding pytest's own basetemp."""
    return {
        p.name
        for p in Path(tempfile.gettempdir()).iterdir()
        if not p.name.startswith("pytest-of-")
    }


def test_tmp_dir_is_used_and_released():
    """The addons staging flow uses /tmp and releases it afterwards.

    Uses make_addons_dir (the same helper the pipeline uses): the temporary
    directory must exist while in use and must be gone after the context
    manager exits. If it is not released, fail with ALERT_TMP so the leftover
    gets verified.
    """
    tmp_root = Path(tempfile.gettempdir())
    with make_addons_dir(["addon_success"]) as addons_dir:
        addons_path = Path(addons_dir)
        # tmp is actually used for the addons staging
        assert addons_path.exists()
        assert tmp_root in addons_path.parents
        assert (addons_path / "addon_success" / "__manifest__.py").exists()
    assert not addons_path.exists(), f"{ALERT_TMP}: {addons_path} still exists"


def test_tmp_no_leaks_after_flow():
    """Snapshot /tmp before and after the full OCA flow.

    Runs install_test_addons + oca_init_test_database + oca_run_tests. Any new
    top-level entry left in /tmp afterwards means something was not released:
    fail with ALERT_TMP so the leftover paths get verified.
    """
    before = _snapshot_tmp()
    with install_test_addons(["addon_success"]) as addons_dir:
        dropdb()
        subprocess.check_call(["oca_init_test_database"], cwd=addons_dir)
        subprocess.check_call(["oca_run_tests"], cwd=addons_dir)
    leaked = _snapshot_tmp() - before
    assert not leaked, f"{ALERT_TMP}: {sorted(leaked)}"
