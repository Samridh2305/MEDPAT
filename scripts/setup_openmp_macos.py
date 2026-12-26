"""Let xgboost find an OpenMP runtime on macOS without Homebrew.

The xgboost package does not include libomp.dylib, but torch does. This links
torch's copy into xgboost's folder inside the current virtual environment and
tells xgboost's library to look there. "brew install libomp" also works.
Run it once after installing requirements. It does nothing on other systems.
"""
import subprocess
import sys
import sysconfig
from pathlib import Path


def main() -> None:
    if sys.platform != "darwin":
        print("Not macOS: nothing to do.")
        return

    packages = Path(sysconfig.get_paths()["platlib"])
    source = packages / "torch" / "lib" / "libomp.dylib"
    target = packages / "xgboost" / "lib" / "libomp.dylib"

    library = target.with_name("libxgboost.dylib")

    if target.exists():
        print("Already set up.")
        return
    if not source.exists() or not target.parent.exists():
        sys.exit("Install requirements.txt into this environment first.")

    load_commands = subprocess.run(
        ["otool", "-l", library], check=True, capture_output=True, text=True
    ).stdout
    if "path @loader_path (" not in load_commands:
        subprocess.run(
            ["install_name_tool", "-add_rpath", "@loader_path", library],
            check=True,
        )
        # Editing the file breaks its signature, so sign it again locally
        subprocess.run(["codesign", "--force", "--sign", "-", library], check=True)

    target.unlink(missing_ok=True)  # clears a dangling link
    target.symlink_to(Path("../../torch/lib/libomp.dylib"))
    print(f"Linked {target}")


if __name__ == "__main__":
    main()
