"""Optional compiled search accelerator; final validation uses Python DOP853.

The compiler and its build output are not runtime dependencies of the saved
trajectory or its verification. The shared library is cached by source hash
in the operating system's temporary directory.
"""

import ctypes
import hashlib
import subprocess
import tempfile
import threading
from pathlib import Path

import numpy as np

_LIBRARY = None
_BUILD_LOCK = threading.Lock()


def _load_library():
    global _LIBRARY
    if _LIBRARY is None:
        source = Path(__file__).with_name("_profile_integrator.cpp")
        folder = Path(tempfile.gettempdir()) / "scoop_dance_profile_build"
        folder.mkdir(exist_ok=True)
        binary = folder / (hashlib.sha256(source.read_bytes()).hexdigest()[:16] + ".so")
        if not binary.exists():
            # Separate processes may explore different shots concurrently. Publish
            # only a complete binary, and never load another process's partial link.
            with tempfile.TemporaryDirectory(dir=folder) as build:
                temporary = Path(build) / "integrator.so"
                subprocess.run(
                    [
                        "g++",
                        "-O3",
                        "-std=c++17",
                        "-shared",
                        "-fPIC",
                        str(source),
                        "-o",
                        str(temporary),
                    ],
                    check=True,
                    capture_output=True,
                )
                temporary.replace(binary)
        loaded = ctypes.CDLL(str(binary))
        array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
        loaded.flow.argtypes = [
            array,
            array,
            array,
            ctypes.c_double,
            ctypes.c_int,
            ctypes.c_int,
            array,
            array,
        ]
        loaded.flow.restype = ctypes.c_int
        loaded.flow_grid.argtypes = [
            array,
            array,
            array,
            ctypes.c_double,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            array,
            array,
        ]
        loaded.flow_grid.restype = ctypes.c_int
        loaded.gravity_flow_grid.argtypes = [
            array,
            array,
            array,
            ctypes.c_double,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_double,
            ctypes.c_int,
            array,
            array,
        ]
        loaded.gravity_flow_grid.restype = ctypes.c_int
        loaded.hybrid_flow_grid.argtypes = [
            array,
            array,
            array,
            ctypes.c_double,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            array,
            array,
        ]
        loaded.hybrid_flow_grid.restype = ctypes.c_int
        loaded.collector.argtypes = [
            array,
            ctypes.c_double,
            array,
            ctypes.c_double,
            array,
            array,
        ]
        loaded.collector.restype = ctypes.c_int
        _LIBRARY = loaded
    return _LIBRARY


def library():
    """Load a complete cached build, once per process and safely across threads."""
    if _LIBRARY is None:
        with _BUILD_LOCK:
            return _load_library()
    return _LIBRARY
