/* The dot-field kernels every dot mode runs each frame, in C: render/render.py's pack_braille,
 * cell_max and _noise_bits without numpy's passes over memory.
 *
 * Each one gives the same values as its numpy version, bit for bit (tests/test_dots_c.py):
 * - pack_braille: a C-contiguous bool (h*4, w*2) grid into an int32 (h, w) of braille code points.
 * - cell_max: a C-contiguous float32 or float64 (h*4, w*2) field into the max of each 4x2 block,
 *   taken in numpy's order with numpy's rule (a >= b or a is NaN ? a : b), so NaN wins as there.
 * - noise_bits: the 24-bit hash of render._noise_bits, into a uint32 (rows, cols) the caller made.
 *
 * At 380x100 cells (190x50 at double detail) numpy walks the field once per dot position: eight
 * strided passes for pack_braille and seven for cell_max, five whole-array passes for the hash.
 * Here each is one pass. Built when a compiler is there (setup.py, optional); else numpy. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <math.h>
#include <stdint.h>

#define BRAILLE 0x2800

static int take(PyObject *obj, Py_buffer *buf, int writable)
{
    int flags = PyBUF_C_CONTIGUOUS | PyBUF_FORMAT | (writable ? PyBUF_WRITABLE : 0);
    if (PyObject_GetBuffer(obj, buf, flags) < 0)
        return -1;
    if (buf->ndim != 2) {
        PyBuffer_Release(buf);
        PyErr_SetString(PyExc_ValueError, "need a 2-d array");
        return -1;
    }
    return 0;
}

static PyObject *pack_braille(PyObject *self, PyObject *args)
{
    PyObject *o_dots, *o_out;
    if (!PyArg_ParseTuple(args, "OO", &o_dots, &o_out))
        return NULL;
    Py_buffer d, o;
    if (take(o_dots, &d, 0) < 0)
        return NULL;
    if (take(o_out, &o, 1) < 0) {
        PyBuffer_Release(&d);
        return NULL;
    }
    Py_ssize_t h = o.shape[0], w = o.shape[1], cols = d.shape[1];
    if (d.itemsize != 1 || o.itemsize != 4 || d.shape[0] < h * 4 || cols < w * 2) {
        PyBuffer_Release(&d);
        PyBuffer_Release(&o);
        PyErr_SetString(PyExc_ValueError, "shapes or types do not agree");
        return NULL;
    }
    const uint8_t *src = d.buf;
    int32_t *dst = o.buf;
    for (Py_ssize_t y = 0; y < h; y++) {
        const uint8_t *r0 = src + (y * 4) * cols, *r1 = r0 + cols, *r2 = r1 + cols, *r3 = r2 + cols;
        int32_t *out = dst + y * w;
        for (Py_ssize_t x = 0; x < w; x++) {
            Py_ssize_t c = x * 2;
            int v = (r0[c] != 0) | (r1[c] != 0) << 1 | (r2[c] != 0) << 2 | (r3[c] != 0) << 6
                  | (r0[c + 1] != 0) << 3 | (r1[c + 1] != 0) << 4 | (r2[c + 1] != 0) << 5
                  | (r3[c + 1] != 0) << 7;
            out[x] = BRAILLE + v;
        }
    }
    PyBuffer_Release(&d);
    PyBuffer_Release(&o);
    Py_RETURN_NONE;
}

#define NPMAX(a, b) (((a) >= (b) || isnan(a)) ? (a) : (b))

#define CELL_MAX(T)                                                                            \
    {                                                                                          \
        const T *src = f.buf;                                                                  \
        T *dst = o.buf;                                                                        \
        for (Py_ssize_t y = 0; y < h; y++) {                                                   \
            const T *r0 = src + (y * 4) * cols, *r1 = r0 + cols, *r2 = r1 + cols, *r3 = r2 + cols; \
            T *out = dst + y * w;                                                              \
            for (Py_ssize_t x = 0; x < w; x++) {                                               \
                Py_ssize_t c = x * 2;                                                          \
                T m = NPMAX(r0[c], r1[c]);                                                     \
                m = NPMAX(m, r2[c]);                                                           \
                m = NPMAX(m, r3[c]);                                                           \
                m = NPMAX(m, r0[c + 1]);                                                       \
                m = NPMAX(m, r1[c + 1]);                                                       \
                m = NPMAX(m, r2[c + 1]);                                                       \
                m = NPMAX(m, r3[c + 1]);                                                       \
                out[x] = m;                                                                    \
            }                                                                                  \
        }                                                                                      \
    }

static PyObject *cell_max(PyObject *self, PyObject *args)
{
    PyObject *o_field, *o_out;
    if (!PyArg_ParseTuple(args, "OO", &o_field, &o_out))
        return NULL;
    Py_buffer f, o;
    if (take(o_field, &f, 0) < 0)
        return NULL;
    if (take(o_out, &o, 1) < 0) {
        PyBuffer_Release(&f);
        return NULL;
    }
    Py_ssize_t h = o.shape[0], w = o.shape[1], cols = f.shape[1];
    int ok = f.itemsize == o.itemsize && (f.itemsize == 4 || f.itemsize == 8)
             && f.format && o.format && f.format[0] == o.format[0]
             && (f.format[0] == 'f' || f.format[0] == 'd')
             && f.shape[0] >= h * 4 && cols >= w * 2;
    if (!ok) {
        PyBuffer_Release(&f);
        PyBuffer_Release(&o);
        PyErr_SetString(PyExc_ValueError, "shapes or types do not agree");
        return NULL;
    }
    if (f.format[0] == 'f')
        CELL_MAX(float)
    else
        CELL_MAX(double)
    PyBuffer_Release(&f);
    PyBuffer_Release(&o);
    Py_RETURN_NONE;
}

static PyObject *noise_bits(PyObject *self, PyObject *args)
{
    PyObject *o_out;
    unsigned long long seed_mix;
    if (!PyArg_ParseTuple(args, "OK", &o_out, &seed_mix))
        return NULL;
    Py_buffer o;
    if (take(o_out, &o, 1) < 0)
        return NULL;
    if (o.itemsize != 4) {
        PyBuffer_Release(&o);
        PyErr_SetString(PyExc_ValueError, "need uint32");
        return NULL;
    }
    Py_ssize_t rows = o.shape[0], cols = o.shape[1];
    uint32_t *dst = o.buf;
    uint32_t s = (uint32_t)seed_mix;
    for (Py_ssize_t r = 0; r < rows; r++) {
        uint32_t base = (uint32_t)r * 6271u + s;
        uint32_t *out = dst + r * cols;
        for (Py_ssize_t c = 0; c < cols; c++) {
            uint32_t v = base + (uint32_t)c * 3037u;
            v ^= v >> 16;
            v *= 0x45D9F3Bu;
            v ^= v >> 16;
            out[c] = v & 0xFFFFFFu;
        }
    }
    PyBuffer_Release(&o);
    Py_RETURN_NONE;
}

static PyMethodDef methods[] = {
    {"pack_braille", pack_braille, METH_VARARGS, "pack_braille(dots_u8, out_i32): braille codes into out"},
    {"cell_max", cell_max, METH_VARARGS, "cell_max(field, out): the max of every 4x2 block into out"},
    {"noise_bits", noise_bits, METH_VARARGS, "noise_bits(out_u32, seed_mix): the 24-bit hash into out"},
    {NULL, NULL, 0, NULL},
};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_dots", NULL, -1, methods};

PyMODINIT_FUNC PyInit__dots(void) { return PyModule_Create(&module); }
