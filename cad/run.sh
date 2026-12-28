#!/bin/sh
# The .venv lost its base Python (Store 3.13 removed); Blender ships the same 3.13, so borrow it.
cd "$(dirname "$0")"
PYTHONUTF8=1 PYTHONPATH='D:\Claude\TVCRocket\cad\.venv\Lib\site-packages' "/c/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe" "$@"
