# cuda_env.sh - source this before running rldeck on the GPU.
# TensorFlow 2.16.1 does not find the CUDA libraries pip installs, so their lib folders go on LD_LIBRARY_PATH.
_RLDECK_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_RLDECK_NV="$("$_RLDECK_ROOT/.venv/bin/python" -c "import os, site; d = os.path.join(site.getsitepackages()[0], 'nvidia'); print(':'.join(os.path.join(d, x, 'lib') for x in sorted(os.listdir(d)) if os.path.isdir(os.path.join(d, x, 'lib'))) if os.path.isdir(d) else '')")"
[ -n "$_RLDECK_NV" ] && export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$_RLDECK_NV"
unset _RLDECK_ROOT _RLDECK_NV
