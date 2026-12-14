"""Ejecuta la suite en procesos nuevos para verificar el efecto de la semilla de hash."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    for seed in (None, "0", "12345"):
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        env.pop("PYTHONHASHSEED", None)
        if seed is not None:
            env["PYTHONHASHSEED"] = seed
        print(f"PYTHONHASHSEED={seed or 'predeterminada'} · python -m pytest -q", flush=True)
        result = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, env=env)
        if result.returncode:
            return result.returncode
    print("Las tres ejecuciones de la suite terminaron correctamente.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
