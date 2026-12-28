"""Assemble Linux dependencies off the web host. Publish only the runtime files."""
import os
from pathlib import Path
import shutil
from subprocess import check_output, run
import sys
from tempfile import TemporaryDirectory
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = ["app.py", "function_app.py", "profiles.py", "reading.py", "storage.py",
         "shelf.py", "shelf.sql", "host.json", "requirements.txt"]


def bundle(tmp):
    packages = Path(os.environ.get("FABLE_STAGE", tmp))/"linux"
    if not packages.is_dir():
        run([sys.executable, "-m", "pip", "install", "--ignore-installed",
             "--only-binary=:all:", "--platform", "manylinux2014_x86_64",
             "--platform", "manylinux_2_28_x86_64", "--python-version", "3.12",
             "--no-compile", "--implementation", "cp", "-r", str(ROOT/"requirements.txt"),
             "--target", str(packages)], check=True)
    out = tmp/"app.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
        for f in FILES:
            archive.write(ROOT/f, f)
        for folder in ("stories", "static", "templates"):
            for f in (ROOT/folder).glob("*"):
                if f.is_file():
                    archive.write(f, f.relative_to(ROOT).as_posix())
        for f in packages.rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts:
                archive.write(f, ".python_packages/lib/site-packages/"+f.relative_to(packages).as_posix())
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        for suffix in ("_duckdb.abi3.so", "azure/data/tables/__init__.py"):
            assert any(n.endswith(suffix) for n in z.namelist())
    return out


def release(archive):
    az = shutil.which("az")
    sub = os.environ["SUBSCRIPTION"]
    active = check_output([az,"account","show","--query","id","-o","tsv"], text=True)
    if active.strip().lower() != sub.lower():
        raise RuntimeError("Select the requested subscription in Azure CLI.")
    cmd = [az, "functionapp", "deployment", "source", "config-zip",
           "--subscription", sub, "-g", os.environ["STUDY_GROUP"],
           "-n", os.environ["APP_NAME"], "--src", str(archive),
           "--build-remote", "false", "--timeout", "420", "--only-show-errors", "-o", "none"]
    for delay in (30, 45, 75):
        time.sleep(delay)
        if run(cmd).returncode == 0:
            print("Published", os.environ["FABLE_BUILD"])
            return
    raise RuntimeError("Review Function App deployment logs.")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        release(bundle(Path(folder)))
