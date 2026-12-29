# Offline installation during an image build

Run these commands at the repository root on Linux x86_64 with Python 3.12.

```sh
python -m pip download --only-binary=:all: -r requirements.txt -d wheelhouse
docker pull python:3.12-slim
docker build --network=none --build-arg PIP_NO_INDEX=1 -t sesameflow-ai:local .
```

The first two commands populate the local cache and require network access. The build itself uses the cached Python base and packages. Third-party wheels are excluded from Git. The default build can also use the package index.
