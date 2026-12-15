"""Frozen entry point. The smoke path is isolated from a user's real profile."""
import sys
import time

started = time.perf_counter()

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--packaging-smoke":
        from smoke import run_smoke

        output = sys.argv[2]
        del sys.argv[1:]
        run_smoke(output, started)
    else:
        from gui.main_window import run

        run()
