#!/usr/bin/env python3
"""Run a NocoBase Skill Hub program on this computer.

Copied into installed skills as ``hermes_run.py``; standard library only. It mirrors NocoBase's sandbox
runtime: the package is copied to a temporary folder, ``{{field}}``, ``{{field_b64}}``, ``{{outputDir}}``,
``{{skillDir}}`` and ``{{inputFile}}`` are filled in, and the program finds its input in SKILL_INPUT_FILE
and writes files to OUTPUT_DIR. Unlike the sandbox, it runs with your account's permissions.
"""

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def render(source, values, places):
    """Fill the template the way Skill Hub does."""
    for key, value in values.items():
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        source = source.replace("{{" + key + "}}", text)
        source = source.replace("{{" + key + "_b64}}", base64.b64encode(text.encode("utf-8")).decode("ascii"))
    for key, path in places.items():
        source = source.replace("{{" + key + "}}", path.as_posix())
    return source


def command(runtime, package, values, places):
    entrypoint = package / runtime["entrypoint"]
    if runtime["kind"] == "node" and "{{" not in entrypoint.read_text(encoding="utf-8"):
        return ["node", str(entrypoint)]
    script = package / ("__skill_hub_main__" + (".py" if runtime["kind"] == "python" else ".cjs"))
    script.write_text(render(entrypoint.read_text(encoding="utf-8"), values, places), encoding="utf-8")
    return [sys.executable if runtime["kind"] == "python" else "node", str(script)]


def main():
    parser = argparse.ArgumentParser(description="Run this skill's program.")
    parser.add_argument("--input", type=Path, help="JSON file with the input fields (default: no input)")
    parser.add_argument("--output", type=Path, default=Path("output"), help="folder for created files")
    parser.add_argument("--timeout", type=float, default=600, help="seconds (default: 600)")
    options = parser.parse_args()
    values = json.loads(options.input.read_text(encoding="utf-8-sig")) if options.input else {}
    if not isinstance(values, dict):
        parser.error("the input must be a JSON object")
    skill = Path(__file__).resolve().parent
    runtime = json.loads((skill / "manifest.json").read_text(encoding="utf-8"))["runtime"]
    options.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="hermes-skill-") as folder:
        root = Path(folder).resolve()
        package = root / "skill"
        shutil.copytree(skill, package)
        places = {"outputDir": options.output.resolve(), "skillDir": package, "inputFile": root / "input.json"}
        places["inputFile"].write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
        env = {**os.environ, "OUTPUT_DIR": str(places["outputDir"]), "SKILL_DIR": str(package),
               "SKILL_INPUT_FILE": str(places["inputFile"]), "PYTHONIOENCODING": "utf-8",
               "PYTHONPATH": os.pathsep.join([str(package), str(package / "scripts")])}
        try:
            return subprocess.run(command(runtime, package, values, places), cwd=package, env=env,
                                  stdin=subprocess.DEVNULL, timeout=options.timeout, check=False).returncode
        except FileNotFoundError:
            print("Node.js is not installed or not on PATH.", file=sys.stderr)
        except subprocess.TimeoutExpired:
            print(f"The skill did not finish within {options.timeout:g} seconds.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
