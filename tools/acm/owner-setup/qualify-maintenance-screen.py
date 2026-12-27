"""Exercise the ARM bootstatus poll loop with a slow simulated job."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm_loop_fixture", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        state = Path(directory) / "state"
        pending = Path(directory) / "pending"

        def update(value):
            pending.write_text(value + "\n")
            pending.replace(state)

        update("dump-4 3")
        base = ["qemu-arm-static", str(args.arm_loop_fixture.resolve()), str(state)]
        with subprocess.Popen(base, stdout=subprocess.PIPE, text=True) as normal, \
                subprocess.Popen(base + ["--maintenance"], stdout=subprocess.PIPE, text=True) as maintenance:
            try:
                assert normal.wait(timeout=48) == 0
                assert maintenance.poll() is None
                time.sleep(2)
                update("maint-done 120")
                assert maintenance.communicate(timeout=3)[0].splitlines() == ["dump-4", "maint-done"]
                print("PASS normal 45-second limit and maintenance DONE after 45 seconds")
            finally:
                if maintenance.poll() is None:
                    maintenance.kill()
        for code in (14, 20, 21):
            update(f"err-{code} 30")
            result = subprocess.run(base + ["--maintenance"], capture_output=True, text=True, timeout=3)
            assert result.returncode == 0 and result.stdout.strip() == f"err-{code}"
        print("PASS maintenance failure codes 14, 20 and 21")


if __name__ == "__main__":
    main()
