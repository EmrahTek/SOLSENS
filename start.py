"""Launch a source checkout even when the current directory is elsewhere."""
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from solsens.main import main

    main()
