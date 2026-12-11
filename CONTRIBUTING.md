# Contributing

Thanks for your interest in Aqua Rivals 3D. This is a small, dependency-light
Python game project.

## Run it

```bash
python -m pip install -r requirements.txt
python main.py
```

## Before opening a PR

```bash
python -m py_compile *.py
python main.py   # quick manual smoke check of menu -> gameplay -> pause
```

## Guidelines

1. Keep dependencies minimal (see `requirements.txt`); discuss new ones in an issue first.
2. Match the existing style; avoid unrelated reformatting.
3. Never commit save files, caches, or build outputs.
4. Update the README when behaviour or controls change.
