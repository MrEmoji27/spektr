# `spektr_audio/__init__.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

*Line 5, above `for _var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):`:*

One thread for NumPy's linear algebra, set before NumPy is first imported --
which is why it is here, the first thing any spektr import runs. The OpenBLAS
bundled with NumPy starts a worker per core and commits a buffer for each: on
a sixteen-core machine, importing NumPy alone committed 499 MB of private
memory against 17 MB with one thread, and the idle workers spin. spektr's
matrix work is a handful of twelve-by-twelve products that gain nothing from
threads. ``setdefault``, so anyone who has set these themselves keeps theirs.
