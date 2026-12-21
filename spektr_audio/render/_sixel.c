/* The sixel image body of a dot frame, in C: render/sixel.py's encoder without numpy's passes.
 *
 * In: the frame's braille codes and colour indices (rows x cols), the pixel span of every dot row
 * and dot column (sixel._spans, so the geometry lives in one place), the image's pixel size.
 * Out: the body, from the first band to the last "-", as bytes. The same bytes as the numpy
 * encoder (tests/test_sixel.py holds them to it).
 *
 * Per band of six pixel rows: every lit dot in the dot rows that reach into the band ORs its bits
 * into its colour's byte row over its pixel columns; then each colour present, lowest register
 * first, is written as "#n" and its bytes run-length coded ("!n" past three), up to its last
 * non-empty column; "$" between colours, "-" after the band.
 *
 * Speed (2026-11-24): each colour also keeps its first lit column, and the scan starts there with
 * the empty lead written as one run, and runs of empty bytes are skipped eight at a time. The same
 * bytes come out; the scan no longer walks every pixel of a band for a colour seen at its end. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define BRAILLE 0x2800
#define REGS 257

/* The bit a braille dot (row 0-3, column 0-1) lights. */
static const int DOTBIT[4][2] = {{0, 3}, {1, 4}, {2, 5}, {6, 7}};

typedef struct {
    char *p;
    Py_ssize_t n, cap;
} Out;

static int grow(Out *o, Py_ssize_t more)
{
    if (o->n + more <= o->cap)
        return 0;
    Py_ssize_t cap = o->cap ? o->cap : 65536;
    while (cap < o->n + more)
        cap *= 2;
    char *p = PyMem_Realloc(o->p, cap);
    if (!p) {
        PyErr_NoMemory();
        return -1;
    }
    o->p = p;
    o->cap = cap;
    return 0;
}

static int put(Out *o, char c)
{
    if (grow(o, 1) < 0)
        return -1;
    o->p[o->n++] = c;
    return 0;
}

static int run(Out *o, Py_ssize_t count, char c)
{
    if (count <= 0)
        return 0;
    if (count <= 3) {
        if (grow(o, count) < 0)
            return -1;
        for (Py_ssize_t i = 0; i < count; i++)
            o->p[o->n++] = c;
        return 0;
    }
    if (grow(o, 24) < 0)
        return -1;
    o->n += snprintf(o->p + o->n, 24, "!%lld%c", (long long)count, c);
    return 0;
}

static int take(PyObject *obj, Py_buffer *buf, int ndim)
{
    if (PyObject_GetBuffer(obj, buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) < 0)
        return -1;
    if (buf->ndim != ndim || (buf->itemsize != 4 && buf->itemsize != 8)) {
        PyBuffer_Release(buf);
        PyErr_SetString(PyExc_ValueError, "expected contiguous int32 or int64 arrays");
        return -1;
    }
    return 0;
}

static inline long long at(const Py_buffer *b, Py_ssize_t i)
{
    return b->itemsize == 8 ? ((const long long *)b->buf)[i] : ((const int *)b->buf)[i];
}

static PyObject *encode(PyObject *self, PyObject *args)
{
    PyObject *o_codes, *o_cidx, *o_y0, *o_y1, *o_x0, *o_x1;
    Py_ssize_t h, w;
    if (!PyArg_ParseTuple(args, "OOOOOOnn", &o_codes, &o_cidx, &o_y0, &o_y1, &o_x0, &o_x1, &h, &w))
        return NULL;
    Py_buffer codes, cidx, y0, y1, x0, x1;
    Py_buffer *all[6] = {&codes, &cidx, &y0, &y1, &x0, &x1};
    PyObject *objs[6] = {o_codes, o_cidx, o_y0, o_y1, o_x0, o_x1};
    int got = 0;
    for (; got < 6; got++)
        if (take(objs[got], all[got], got < 2 ? 2 : 1) < 0)
            goto fail_buffers;

    Py_ssize_t rows = codes.shape[0], cols = codes.shape[1];
    Py_ssize_t ndr = y0.len / y0.itemsize, ndc = x0.len / x0.itemsize;
    if (cidx.shape[0] != rows || cidx.shape[1] != cols || ndr != rows * 4 || ndc != cols * 2
            || y1.len / y1.itemsize != ndr || x1.len / x1.itemsize != ndc || h <= 0 || w <= 0) {
        PyErr_SetString(PyExc_ValueError, "shapes do not agree");
        goto fail_buffers;
    }

    unsigned char *bits = PyMem_Calloc((size_t)REGS * (size_t)w, 1);
    Py_ssize_t *last = PyMem_Calloc(REGS, sizeof(Py_ssize_t));
    Py_ssize_t *head = PyMem_Calloc(REGS, sizeof(Py_ssize_t));
    int *used = PyMem_Calloc(REGS, sizeof(int));
    int *list = PyMem_Calloc(REGS, sizeof(int));
    Out out = {NULL, 0, 0};
    if (!bits || !last || !head || !used || !list) {
        PyErr_NoMemory();
        goto fail_all;
    }

    Py_ssize_t n_bands = (h + 5) / 6, first = 0;
    for (Py_ssize_t b = 0; b < n_bands; b++) {
        long long lo = b * 6, hi = b * 6 + 6 < h ? b * 6 + 6 : h;
        int n_used = 0;
        while (first < ndr && at(&y1, first) <= lo)
            first++;
        for (Py_ssize_t r = first; r < ndr && at(&y0, r) < hi; r++) {
            long long a = at(&y0, r) > lo ? at(&y0, r) : lo;
            long long z = at(&y1, r) < hi ? at(&y1, r) : hi;
            if (a >= z)
                continue;
            unsigned char mask = (unsigned char)((((1u << (z - a)) - 1u) << (a - lo)) & 63u);
            Py_ssize_t cr = r / 4, dr = r % 4;
            for (Py_ssize_t cc = 0; cc < cols; cc++) {
                long long code = at(&codes, cr * cols + cc);
                if (code <= BRAILLE || code > BRAILLE + 0xFF)
                    continue;
                int v = (int)(code - BRAILLE);
                for (int dc = 0; dc < 2; dc++) {
                    if (!((v >> DOTBIT[dr][dc]) & 1))
                        continue;
                    long long reg = at(&cidx, cr * cols + cc) + 1;
                    if (reg < 0 || reg >= REGS) {
                        PyErr_SetString(PyExc_ValueError, "colour index out of range");
                        goto fail_all;
                    }
                    Py_ssize_t c = cc * 2 + dc;
                    long long p0 = at(&x0, c), p1 = at(&x1, c);
                    if (p0 < 0 || p1 > w) {
                        PyErr_SetString(PyExc_ValueError, "dot outside the image");
                        goto fail_all;
                    }
                    unsigned char *row = bits + (size_t)reg * (size_t)w;
                    for (long long x = p0; x < p1; x++)
                        row[x] |= mask;
                    if (!used[reg]) {
                        used[reg] = 1;
                        list[n_used++] = (int)reg;
                        last[reg] = 0;
                        head[reg] = (Py_ssize_t)p0;
                    }
                    if (p1 > last[reg])
                        last[reg] = (Py_ssize_t)p1;
                    if (p0 < head[reg])
                        head[reg] = (Py_ssize_t)p0;
                }
            }
        }
        /* lowest register first, as the numpy encoder sorts them */
        for (int i = 1; i < n_used; i++) {
            int k = list[i], j = i - 1;
            while (j >= 0 && list[j] > k) {
                list[j + 1] = list[j];
                j--;
            }
            list[j + 1] = k;
        }
        for (int i = 0; i < n_used; i++) {
            int reg = list[i];
            unsigned char *row = bits + (size_t)reg * (size_t)w;
            if (i && put(&out, '$') < 0)
                goto fail_all;
            if (grow(&out, 8) < 0)
                goto fail_all;
            out.n += snprintf(out.p + out.n, 8, "#%d", reg);
            Py_ssize_t x = head[reg], end = last[reg];
            /* Everything before the first lit column is empty: one run, not a scan. */
            Py_ssize_t lead = x;
            while (x < end && row[x] == 0)
                x++;
            if (run(&out, x, (char)63) < 0)
                goto fail_all;
            while (x < end) {
                unsigned char v = row[x];
                Py_ssize_t y = x + 1;
                if (v == 0) {
                    unsigned long long word;
                    while (y + 8 <= end && (memcpy(&word, row + y, 8), word == 0))
                        y += 8;
                }
                while (y < end && row[y] == v)
                    y++;
                if (run(&out, y - x, (char)(63 + v)) < 0)
                    goto fail_all;
                x = y;
            }
            memset(row + lead, 0, (size_t)(end - lead));
            used[reg] = 0;
        }
        if (put(&out, '-') < 0)
            goto fail_all;
    }

    PyObject *res = PyBytes_FromStringAndSize(out.p ? out.p : "", out.n);
    PyMem_Free(out.p);
    PyMem_Free(bits);
    PyMem_Free(last);
    PyMem_Free(head);
    PyMem_Free(used);
    PyMem_Free(list);
    for (int i = 0; i < 6; i++)
        PyBuffer_Release(all[i]);
    return res;

fail_all:
    PyMem_Free(out.p);
    PyMem_Free(bits);
    PyMem_Free(last);
    PyMem_Free(head);
    PyMem_Free(used);
    PyMem_Free(list);
fail_buffers:
    for (int i = 0; i < got; i++)
        PyBuffer_Release(all[i]);
    return NULL;
}

/* An indexed picture (h x w bytes, 0 the background) as a sixel body: sixel.indexed's bands, "-"
 * between them. For real text (render/stage.py): 19 ms a picture of big letters in numpy at
 * 1900x980, about 1 here (2026-12-21). The same bytes as the numpy way (tests/test_sixel.py). */
static PyObject *index_body(PyObject *self, PyObject *args)
{
    PyObject *o_img;
    Py_buffer img;
    if (!PyArg_ParseTuple(args, "O", &o_img))
        return NULL;
    if (PyObject_GetBuffer(o_img, &img, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) < 0)
        return NULL;
    if (img.ndim != 2 || img.itemsize != 1) {
        PyBuffer_Release(&img);
        PyErr_SetString(PyExc_ValueError, "expected a contiguous 2-d uint8 array");
        return NULL;
    }
    Py_ssize_t h = img.shape[0], w = img.shape[1];
    const unsigned char *px = img.buf;
    unsigned char *bits = PyMem_Calloc((size_t)REGS * (size_t)(w ? w : 1), 1);
    Out out = {NULL, 0, 0};
    PyObject *res = NULL;
    if (!bits) {
        PyErr_NoMemory();
        goto done;
    }
    for (Py_ssize_t y0 = 0; y0 < h; y0 += 6) {
        Py_ssize_t head[REGS], last[REGS];
        unsigned char used[REGS] = {0};
        if (y0 && put(&out, '-') < 0)
            goto done;
        for (Py_ssize_t y = y0; y < h && y < y0 + 6; y++) {
            const unsigned char *row = px + y * w;
            unsigned char mask = (unsigned char)(1u << (y - y0));
            for (Py_ssize_t x = 0; x < w; x++) {
                unsigned long long word;
                while (x + 8 <= w && (memcpy(&word, row + x, 8), word == 0))
                    x += 8;                         /* the background, eight at a time */
                if (x >= w)
                    break;
                int reg = row[x];
                if (!reg)
                    continue;
                bits[(size_t)reg * (size_t)w + x] |= mask;
                if (!used[reg]) {
                    used[reg] = 1;
                    head[reg] = x;
                    last[reg] = x + 1;
                } else {
                    if (x < head[reg])
                        head[reg] = x;
                    if (x + 1 > last[reg])
                        last[reg] = x + 1;
                }
            }
        }
        int n = 0;
        for (int reg = 1; reg < REGS; reg++) {
            if (!used[reg])
                continue;
            unsigned char *row = bits + (size_t)reg * (size_t)w;
            if (n++ && put(&out, '$') < 0)
                goto done;
            if (grow(&out, 8) < 0)
                goto done;
            out.n += snprintf(out.p + out.n, 8, "#%d", reg);
            Py_ssize_t x = head[reg], end = last[reg];
            if (run(&out, x, (char)63) < 0)
                goto done;
            while (x < end) {
                Py_ssize_t y = x + 1;
                while (y < end && row[y] == row[x])
                    y++;
                if (run(&out, y - x, (char)(63 + row[x])) < 0)
                    goto done;
                x = y;
            }
            memset(row + head[reg], 0, (size_t)(end - head[reg]));
        }
    }
    res = PyBytes_FromStringAndSize(out.p ? out.p : "", out.n);
done:
    PyMem_Free(out.p);
    PyMem_Free(bits);
    PyBuffer_Release(&img);
    return res;
}

static PyMethodDef methods[] = {
    {"index_body", index_body, METH_VARARGS, "index_body(img) -> the sixel bands of an indexed picture"},
    {"encode", encode, METH_VARARGS,
     "encode(codes, cidx, y0, y1, x0, x1, h, w) -> the sixel body (bands to the last '-')"},
    {NULL, NULL, 0, NULL},
};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_sixel", NULL, -1, methods};

PyMODINIT_FUNC PyInit__sixel(void)
{
    return PyModule_Create(&module);
}
