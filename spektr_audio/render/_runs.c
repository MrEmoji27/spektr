/* Join a frame's runs into one string: the direct writer's inner loop, in C. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdio.h>
#include <string.h>

static int take(PyObject *obj, Py_buffer *buf, Py_ssize_t *n)
{
    if (PyObject_GetBuffer(obj, buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) < 0)
        return -1;
    if (buf->itemsize != 8 || buf->ndim != 1) {
        PyBuffer_Release(buf);
        PyErr_SetString(PyExc_ValueError, "expected 1-D int64 arrays");
        return -1;
    }
    if (*n < 0)
        *n = buf->len / 8;
    else if (buf->len / 8 != *n) {
        PyBuffer_Release(buf);
        PyErr_SetString(PyExc_ValueError, "arrays differ in length");
        return -1;
    }
    return 0;
}

static PyObject *assemble(PyObject *self, PyObject *args)
{
    PyObject *text, *escapes, *arrays[5];
    if (!PyArg_ParseTuple(args, "UO!OOOOO", &text, &PyList_Type, &escapes,
                          &arrays[0], &arrays[1], &arrays[2], &arrays[3], &arrays[4]))
        return NULL;

    Py_buffer bufs[5];
    Py_ssize_t n = -1;
    int got = 0;
    for (; got < 5; got++)
        if (take(arrays[got], &bufs[got], &n) < 0)
            goto fail;

    const long long *esc = bufs[0].buf, *start = bufs[1].buf, *len = bufs[2].buf;
    const long long *row = bufs[3].buf, *col = bufs[4].buf;
    Py_ssize_t nesc = PyList_GET_SIZE(escapes), ntext = PyUnicode_GET_LENGTH(text);
    char move[48];

    Py_ssize_t total = 0;
    for (Py_ssize_t i = 0; i < n; i++) {
        if (esc[i] < 0 || esc[i] >= nesc || start[i] < 0 || len[i] < 0
                || start[i] + len[i] > ntext) {
            PyErr_SetString(PyExc_IndexError, "run out of range");
            goto fail;
        }
        PyObject *e = PyList_GET_ITEM(escapes, esc[i]);
        if (!PyUnicode_Check(e)) {
            PyErr_SetString(PyExc_TypeError, "escapes must be str");
            goto fail;
        }
        if (row[i] >= 0)
            total += snprintf(move, sizeof move, "\x1b[%lld;%lldH", row[i], col[i]);
        total += PyUnicode_GET_LENGTH(e) + len[i];
    }

    Py_UCS4 maxchar = PyUnicode_MAX_CHAR_VALUE(text);
    for (Py_ssize_t k = 0; k < nesc; k++) {
        PyObject *e = PyList_GET_ITEM(escapes, k);
        if (PyUnicode_Check(e) && PyUnicode_MAX_CHAR_VALUE(e) > maxchar)
            maxchar = PyUnicode_MAX_CHAR_VALUE(e);
    }
    PyObject *out = PyUnicode_New(total, maxchar);
    if (out == NULL)
        goto fail;
    int kind = PyUnicode_KIND(out);
    void *data = PyUnicode_DATA(out);

    Py_ssize_t at = 0;
    for (Py_ssize_t i = 0; i < n; i++) {
        if (row[i] >= 0) {
            int m = snprintf(move, sizeof move, "\x1b[%lld;%lldH", row[i], col[i]);
            for (int j = 0; j < m; j++)
                PyUnicode_WRITE(kind, data, at + j, (Py_UCS4)(unsigned char)move[j]);
            at += m;
        }
        PyObject *e = PyList_GET_ITEM(escapes, esc[i]);
        Py_ssize_t el = PyUnicode_GET_LENGTH(e);
        if (PyUnicode_CopyCharacters(out, at, e, 0, el) < 0) {
            Py_DECREF(out);
            goto fail;
        }
        at += el;
        if (len[i] && PyUnicode_CopyCharacters(out, at, text, start[i], len[i]) < 0) {
            Py_DECREF(out);
            goto fail;
        }
        at += len[i];
    }
    for (int k = 0; k < 5; k++)
        PyBuffer_Release(&bufs[k]);
    return out;

fail:
    while (got-- > 0)
        PyBuffer_Release(&bufs[got]);
    return NULL;
}

static PyMethodDef methods[] = {
    {"assemble", assemble, METH_VARARGS,
     "assemble(text, escapes, esc, start, length, row, col) -> str"},
    {NULL, NULL, 0, NULL},
};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_runs", NULL, -1, methods};

PyMODINIT_FUNC PyInit__runs(void) { return PyModule_Create(&module); }
