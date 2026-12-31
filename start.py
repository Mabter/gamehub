from pathlib import Path
import os, subprocess, sys, venv

root = Path(__file__).resolve().parent
os.chdir(root)
if sys.version_info < (3,12):
    sys.exit("Python 3.12+ required")
env = root / ".venv"
python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if not python.exists():
    venv.create(env, with_pip=True)
req = Path("requirements-local.txt")
stamp = env / "installed.txt"
if not stamp.exists() or stamp.read_bytes() != req.read_bytes():
    subprocess.run([python, "-m", "pip", "install", "-r", req], check=True)
    stamp.write_bytes(req.read_bytes())
os.environ["GAMEHUB_LOCAL"] = "1"
manage = [python, "backend/manage.py"]
subprocess.run(manage + ["migrate", "--noinput"], check=True)
args = sys.argv[1:] or ["runserver", "127.0.0.1:8000", "--noreload"]
if args[0] == 'test':
    os.chdir(root / 'backend')
    manage[1] = 'manage.py'
try:
    sys.exit(subprocess.call(manage + args))
except KeyboardInterrupt:
    pass

