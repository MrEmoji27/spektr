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

/* zoom_braille: a braille picture with every dot read from another place, dot for dot: output dot
 * (row R, column C) is source dot (rows[R], cols[C]). The wild slam's punch and jolt: moving
 * whole cells broke one-dot lines into stair-steps (Crosscurrent's spokes); numpy, eight passes
 * over an unpacked dot grid, took 8-10 ms a frame at fine detail. A space or any non-braille
 * cell reads as no dots. */
static const int DOT_BIT[4][2] = {{0, 3}, {1, 4}, {2, 5}, {6, 7}};

static PyObject *zoom_braille(PyObject *self, PyObject *args)
{
    PyObject *o_src, *o_rows, *o_cols, *o_out;
    if (!PyArg_ParseTuple(args, "OOOO", &o_src, &o_rows, &o_cols, &o_out))
        return NULL;
    Py_buffer s, r, c, o;
    if (take(o_src, &s, 0) < 0)
        return NULL;
    if (take(o_rows, &r, 0) < 0) {
        PyBuffer_Release(&s);
        return NULL;
    }
    if (take(o_cols, &c, 0) < 0) {
        PyBuffer_Release(&s);
        PyBuffer_Release(&r);
        return NULL;
    }
    if (take(o_out, &o, 1) < 0) {
        PyBuffer_Release(&s);
        PyBuffer_Release(&r);
        PyBuffer_Release(&c);
        return NULL;
    }
    Py_ssize_t h = s.shape[0], w = s.shape[1];
    int ok = s.itemsize == 4 && o.itemsize == 4 && r.itemsize == 8 && c.itemsize == 8
             && o.shape[0] == h && o.shape[1] == w && r.shape[0] * r.shape[1] == h * 4
             && c.shape[0] * c.shape[1] == w * 2;
    if (ok) {
        const int64_t *rows = r.buf, *cols = c.buf;
        for (Py_ssize_t i = 0; i < h * 4 && ok; i++)
            ok = rows[i] >= 0 && rows[i] < h * 4;
        for (Py_ssize_t i = 0; i < w * 2 && ok; i++)
            ok = cols[i] >= 0 && cols[i] < w * 2;
    }
    if (!ok) {
        PyBuffer_Release(&s);
        PyBuffer_Release(&r);
        PyBuffer_Release(&c);
        PyBuffer_Release(&o);
        PyErr_SetString(PyExc_ValueError, "shapes, types or maps do not agree");
        return NULL;
    }
    const int32_t *src = s.buf;
    const int64_t *rows = r.buf, *cols = c.buf;
    int32_t *dst = o.buf;
    /* The source as dot bytes once, so the inner loop is a load and a mask. */
    uint8_t *bits = PyMem_Malloc((size_t)(h * w));
    if (bits == NULL) {
        PyBuffer_Release(&s);
        PyBuffer_Release(&r);
        PyBuffer_Release(&c);
        PyBuffer_Release(&o);
        return PyErr_NoMemory();
    }
    for (Py_ssize_t i = 0; i < h * w; i++) {
        int32_t code = src[i];
        bits[i] = (code > BRAILLE && code <= BRAILLE + 0xFF) ? (uint8_t)(code - BRAILLE) : 0;
    }
    for (Py_ssize_t y = 0; y < h; y++) {
        const uint8_t *line[4];
        int rb[4];
        for (int dr = 0; dr < 4; dr++) {
            int64_t sr = rows[y * 4 + dr];
            line[dr] = bits + (sr >> 2) * w;
            rb[dr] = (int)(sr & 3);
        }
        int32_t *out = dst + y * w;
        for (Py_ssize_t x = 0; x < w; x++) {
            int64_t s0 = cols[x * 2], s1 = cols[x * 2 + 1];
            Py_ssize_t c0 = (Py_ssize_t)(s0 >> 1), c1 = (Py_ssize_t)(s1 >> 1);
            int k0 = (int)(s0 & 1), k1 = (int)(s1 & 1);
            int v = 0;
            for (int dr = 0; dr < 4; dr++) {
                if (line[dr][c0] >> DOT_BIT[rb[dr]][k0] & 1)
                    v |= 1 << DOT_BIT[dr][0];
                if (line[dr][c1] >> DOT_BIT[rb[dr]][k1] & 1)
                    v |= 1 << DOT_BIT[dr][1];
            }
            out[x] = BRAILLE + v;
        }
    }
    PyMem_Free(bits);
    PyBuffer_Release(&s);
    PyBuffer_Release(&r);
    PyBuffer_Release(&c);
    PyBuffer_Release(&o);
    Py_RETURN_NONE;
}

/* table_cells: dots that each look their light up in a table of 65536 floats (one for every uint16,
 * so no number can read outside it): the braille of the dots above the floor and each cell's
 * brightest light, in one pass, with no field of floats written between. */
static PyObject *table_cells(PyObject *self, PyObject *args)
{
    PyObject *o_num, *o_table, *o_codes, *o_light;
    double floor_;
    if (!PyArg_ParseTuple(args, "OOdOO", &o_num, &o_table, &floor_, &o_codes, &o_light))
        return NULL;
    PyObject *objs[4] = {o_num, o_table, o_codes, o_light};
    Py_buffer b[4];
    for (int i = 0; i < 4; i++) {
        if (take(objs[i], &b[i], i >= 2) < 0) {
            while (i-- > 0)
                PyBuffer_Release(&b[i]);
            return NULL;
        }
    }
    Py_ssize_t h = b[2].shape[0], w = b[2].shape[1], cols = b[0].shape[1];
    int ok = b[0].itemsize == 2 && b[1].itemsize == 4 && b[2].itemsize == 4 && b[3].itemsize == 4
             && b[1].format && b[1].format[0] == 'f' && b[3].format && b[3].format[0] == 'f'
             && b[1].shape[0] * b[1].shape[1] == 65536 && b[0].shape[0] >= h * 4 && cols >= w * 2
             && b[3].shape[0] == h && b[3].shape[1] == w;
    if (ok) {
        const uint16_t *num = b[0].buf;
        const float *table = b[1].buf, lim = (float)floor_;
        int32_t *codes = b[2].buf;
        float *light = b[3].buf;
        for (Py_ssize_t y = 0; y < h; y++) {
            const uint16_t *r[4];
            for (int k = 0; k < 4; k++)
                r[k] = num + (y * 4 + k) * cols;
            for (Py_ssize_t x = 0; x < w; x++) {
                float m = table[r[0][x * 2]];
                int v = 0;
                for (int k = 0; k < 4; k++) {
                    float p = table[r[k][x * 2]], q = table[r[k][x * 2 + 1]];
                    v |= (p > lim) << DOT_BIT[k][0] | (q > lim) << DOT_BIT[k][1];
                    m = p > m ? p : m;
                    m = q > m ? q : m;
                }
                codes[y * w + x] = BRAILLE + v;
                light[y * w + x] = m;
            }
        }
    }
    for (int i = 0; i < 4; i++)
        PyBuffer_Release(&b[i]);
    if (!ok) {
        PyErr_SetString(PyExc_ValueError, "shapes or types do not agree");
        return NULL;
    }
    Py_RETURN_NONE;
}

static PyMethodDef methods[] = {
    {"table_cells", table_cells, METH_VARARGS, "table_cells(num_u16, table_f32, floor, codes_i32, light_f32): dots lit by a table"},
    {"zoom_braille", zoom_braille, METH_VARARGS, "zoom_braille(src_i32, rows_i64, cols_i64, out_i32): dots remapped"},
    {"pack_braille", pack_braille, METH_VARARGS, "pack_braille(dots_u8, out_i32): braille codes into out"},
    {"cell_max", cell_max, METH_VARARGS, "cell_max(field, out): the max of every 4x2 block into out"},
    {"noise_bits", noise_bits, METH_VARARGS, "noise_bits(out_u32, seed_mix): the 24-bit hash into out"},
    {NULL, NULL, 0, NULL},
};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_dots", NULL, -1, methods};

PyMODINIT_FUNC PyInit__dots(void) { return PyModule_Create(&module); }
