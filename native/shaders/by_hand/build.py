"""Compiles the programs of this folder: python -I build.py <dxc.exe> <folder to write to> [hash ...]

They are bound what the pack's own program of that name is, so they fit packs made by this translator alone: README.md."""
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ALSO = {"4ee6e34d8e008c63": ["-Gis"], "940c2635dc1312f4": ["-enable-16bit-types"], "f0c91b4d2578f5bf": ["-enable-16bit-types"]}


def main():
    dxc, to, only = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3:]
    to.mkdir(parents=True, exist_ok=True)
    failed = 0
    for source in sorted(HERE.glob("*/*.hlsl")):
        name, stage = source.name.split(".")[:2]
        if only and name not in only:
            continue
        profile = {"compute": "cs_6_6", "mesh": "ms_6_6"}[stage]
        flags = ["-nologo", "-T", profile, "-E", "main", "-HV", "2021", "-O3", "-Qstrip_reflect", *ALSO.get(name, [])]
        done = subprocess.run([dxc, *flags, "-Fo", str(to / f"{name}.{stage}.dxil"), str(source)], capture_output=True, text=True, errors="replace")
        print(name, stage, "made" if done.returncode == 0 else done.stderr.strip())
        failed += done.returncode != 0
    return failed


if __name__ == "__main__":
    sys.exit(min(main(), 1))
