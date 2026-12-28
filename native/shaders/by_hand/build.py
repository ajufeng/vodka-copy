"""Makes the finished programs again: python -I build.py <folder of dxc.exe> <folder to write to> [--pack <folder>] [hash ...]

All 24 come out: those with a source in this folder, one from `shaders/replace` of this repository, and the seven that `by_rule.py` changes. For those
seven `--pack` names a pack taken apart (`packtool unpack <render.pack> <folder>`); without it they are left out, and said to be. Each is compared
with the one in `crates/hustler-pc/shaders/by_hand`. They are bound what the pack's own program of that name is, so they fit packs made by this
translator alone: README.md. The folder of dxc.exe also has dxcompiler.dll and dxil.dll (the Windows SDK has all three)."""
import argparse
import ctypes
import os
import pathlib
import re
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
SHIPPED = HERE.parents[1] / "crates/hustler-pc/shaders/by_hand"
REPLACE = HERE.parents[2] / "shaders/replace"
ALSO = {"4ee6e34d8e008c63": ["-Gis"], "940c2635dc1312f4": ["-enable-16bit-types"], "f0c91b4d2578f5bf": ["-enable-16bit-types"]}
# What is done to the pack's own program. (Two of them have a source here as well: the changed one is faster.)
RULES = {
    "17e736204a05a105": "halfsafe",
    "24da8a76ee9d2bda": "half",
    "2da4beb386509b77": "safe",
    "34992f2b65a789a5": "halfsafe",
    "5964b734c70b91eb": "half",
    "6529806404cec985": "halfsafe",
    "982f3cccd5c04294": "safe",
}
# `shaders/replace` is written for the registers of the other renderer: here are those of the pack, by the names in the source.
PLACES = {
    "2dc364df5d3278b8": (
        {
            "camBuf": "t131", "giBuf": "t128", "envBuf": "t129", "expBuf": "t130", "tileListBuf": "t14", "depthTex": "t4", "tileMaskTex": "t9",
            "altDepthTex": "t5", "gbufNormRoughTex": "t15", "gbufMatTex": "t10", "noiseBuf": "t7", "hfTexA": "t8", "hfTexB": "t12",
            "bentNormTex": "t2", "skyMapTex": "t11", "probeAgeBuf": "t6", "giFlagsTex": "t16", "probeAtlasTex": "t3", "gbufSpecNormTex": "t17",
            "probeColorBuf": "t13", "uavTab1_352": "u3", "uavTab1_384": "u2", "uavTab1_416": "u4", "uavTab1_448": "u0", "uavTab1_480": "u1",
        },
        {"srv_bias(0u)": "srv_bias(3u)", "srv_bias(1u)": "srv_bias(0u)", "srv_bias(2u)": "srv_bias(1u)", "srv_bias(3u)": "srv_bias(2u)"},
    )
}


def compiled(dxc, source, name, stage, to, text=None):
    profile = {"compute": "cs_6_6", "mesh": "ms_6_6"}[stage]
    # (The one from `shaders/replace` was made with nothing left out.)
    flags = ["-HV", "2021", "-O3", "-Qstrip_reflect", *ALSO.get(name, [])] if text is None else []
    flags = ["-nologo", "-T", profile, "-E", "main", *flags]
    if text is not None:
        source = to.with_suffix(".hlsl")
        source.write_text(text, encoding="utf8", newline="\n")
    done = subprocess.run([dxc, *flags, "-Fo", str(to), str(source)], capture_output=True, text=True, errors="replace")
    return done.stderr.strip() if done.returncode else None


def placed(name):
    names, shifts = PLACES[name]
    text = (REPLACE / f"{name}.compute.hlsl").read_text(encoding="utf8")
    for what, register in names.items():
        text, n = re.subn(rf"(\b{what}\s*:\s*register\()\w+", rf"\g<1>{register}", text)
        if n != 1:
            raise SystemExit(f"{name}: {what} is there {n} times")
    return re.sub(r"(?<![\w])srv_bias\(\du\)", lambda m: shifts[m[0]], text)


class Tools:
    """The assembler and the validator, which dxc.exe does not offer."""

    def __init__(self, folder):
        self.keeps = [os.add_dll_directory(str(folder))]
        self.compiler, self.dxil = (ctypes.WinDLL(str(folder / n)) for n in ("dxcompiler.dll", "dxil.dll"))
        self.library = self.made(self.compiler, "6245d6af-66e0-48fd-80b4-4d271796748c", "e5204dc7-d18c-4c3c-bdfb-851673980fe7")
        self.assembler = self.made(self.compiler, "d728db68-f903-4f80-94cd-dccf76ec7151", "091f7a26-1c1f-4948-904b-e6e3a8a771d5")
        self.validator = self.made(self.dxil, "8ca3e215-f728-4cf3-8cdd-88af917587a1", "a6e82bd2-1fd7-4826-9811-2857e797f49a")

    @staticmethod
    def made(dll, what, kind):
        out = ctypes.c_void_p()
        ids = [(ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(i).bytes_le) for i in (what, kind)]
        made = dll.DxcCreateInstance
        made.restype = ctypes.c_long
        if made(ctypes.byref(ids[0]), ctypes.byref(ids[1]), ctypes.byref(out)) < 0:
            raise SystemExit("the tools of dxc do not come")
        return out

    @staticmethod
    def call(this, n, *args, gives=ctypes.c_long):
        kinds = [type(a) if isinstance(a, ctypes._SimpleCData) else ctypes.c_void_p for a in args]
        table = ctypes.cast(this, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        return ctypes.WINFUNCTYPE(gives, ctypes.c_void_p, *kinds)(table[n])(this, *args)

    def bytes(self, blob):
        at, n = self.call(blob, 3, gives=ctypes.c_void_p), self.call(blob, 4, gives=ctypes.c_size_t)
        return ctypes.string_at(at, n) if at and n else b""

    def result(self, op):
        status, blob = ctypes.c_long(), ctypes.c_void_p()
        self.call(op, 3, ctypes.byref(status))
        if status.value < 0:
            self.call(op, 5, ctypes.byref(blob))
            raise ValueError(self.bytes(blob).decode("utf8", "replace")[:2000])
        self.call(op, 4, ctypes.byref(blob))
        return blob

    def together(self, text):
        data, blob, op, checked = text.encode(), ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        # IDxcLibrary::CreateBlobWithEncodingOnHeapCopy, IDxcAssembler::AssembleToContainer, IDxcValidator::Validate (1: signed in place).
        if self.call(self.library, 6, data, ctypes.c_uint32(len(data)), ctypes.c_uint32(65001), ctypes.byref(blob)) < 0:
            raise ValueError("no memory for the text")
        if self.call(self.assembler, 3, blob, ctypes.byref(op)) < 0:
            raise ValueError("it cannot be put together")
        program = self.result(op)
        if self.call(self.validator, 3, program, ctypes.c_uint32(1), ctypes.byref(checked)) < 0:
            raise ValueError("it cannot be checked")
        again = self.result(checked)
        return (self.bytes(again) if again else b"") or self.bytes(program)


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("dxc", type=pathlib.Path)
    ask.add_argument("to", type=pathlib.Path)
    ask.add_argument("--pack", type=pathlib.Path)
    ask.add_argument("only", nargs="*")
    said = ask.parse_args()
    folder = said.dxc.parent if said.dxc.suffix == ".exe" else said.dxc
    dxc = str(folder / "dxc.exe")
    said.to.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(HERE))
    import by_rule

    work = []
    for shipped in sorted(SHIPPED.glob("*.dxil")):
        name, stage = shipped.name.split(".")[:2]
        if not said.only or name in said.only:
            work.append((name, stage, said.to / shipped.name))

    def one(item):
        name, stage, to = item
        if name in RULES:
            if said.pack is None:
                return "left out: it needs --pack"
            of = next((p for p in (said.pack / stage / to.name, said.pack / to.name) if p.exists()), None)
            if of is None:
                return "WRONG: the pack does not have it"
            shown = subprocess.run([dxc, "-dumpbin", str(of)], capture_output=True)
            if shown.returncode:
                return f"WRONG: {shown.stderr.decode('utf8', 'replace').strip()}"
            text = by_rule.unused(by_rule.RULES[RULES[name]](shown.stdout.decode("utf8").replace("\r\n", "\n")))
            return text
        if name in PLACES:
            return compiled(dxc, None, name, stage, to, placed(name))
        source = next(HERE.glob(f"*/{name}.{stage}.hlsl"), None)
        return compiled(dxc, source, name, stage, to) if source else "WRONG: it has no source"

    with ThreadPoolExecutor(os.cpu_count()) as pool:
        said_of = list(pool.map(one, work))
    tools = None
    counts = {"the same bytes": 0, "OTHER BYTES": 0, "left out": 0, "WRONG": 0}
    for (name, stage, to), why in zip(work, said_of):
        if why is not None and name in RULES and not why.startswith(("left out", "WRONG")):
            tools = tools or Tools(folder)
            try:
                to.write_bytes(tools.together(why))
                why = None
            except ValueError as e:
                why = f"WRONG: {e}"
        if why is None:
            why = "the same bytes" if to.read_bytes() == (SHIPPED / to.name).read_bytes() else "OTHER BYTES"
        elif not why.startswith("left out"):
            why = why if why.startswith("WRONG") else f"WRONG: {why}"
        counts[why.split(":")[0]] += 1
        print(name, stage, why)
    print(", ".join(f"{n} {what}" for what, n in counts.items() if n))
    return int(counts["OTHER BYTES"] + counts["WRONG"] != 0)


if __name__ == "__main__":
    sys.exit(main())
