"""Entry point of the built render engine (kiasecut.spec): kiasecut.engine, started by the
editor (client.py) with the environment mltlib.env() gives it."""
from kiasecut import mltlib

mltlib.no_boxes()
mltlib.preload_openssl()        # Windows: Kdenlive's OpenSSL before Python's (mltlib.preload_openssl)

import multiprocessing  # noqa: E402
import runpy  # noqa: E402

if __name__ == "__main__":
    multiprocessing.freeze_support()
    runpy.run_module("kiasecut.engine", run_name="__main__", alter_sys=True)
