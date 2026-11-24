"""The Android app's GLSL ES 3.00 shaders use no word the language keeps for itself.

pytest cannot compile GLSL, and a driver that refuses one shader used to stop the whole grid
renderer (2026-11-24: a variable called ``half``, reserved in GLSL ES, blanked every mode on the
tablet). This reads every shader in the Kotlin sources and checks its identifiers against the
reserved list of the GLSL ES 3.00 specification (section 3.7)."""
from __future__ import annotations

import re
from pathlib import Path

KOTLIN = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr"

RESERVED = set("""
attribute varying coherent volatile restrict readonly writeonly resource atomic_uint noperspective
patch sample subroutine common partition active asm class union enum typedef template this goto
inline noinline public static extern external interface long short double half fixed unsigned
superp input output hvec2 hvec3 hvec4 dvec2 dvec3 dvec4 fvec2 fvec3 fvec4 sampler3DRect filter
image1D image2D image3D imageCube iimage1D iimage2D iimage3D iimageCube uimage1D uimage2D uimage3D
uimageCube image1DArray image2DArray iimage1DArray iimage2DArray uimage1DArray uimage2DArray
imageBuffer iimageBuffer uimageBuffer sampler1D sampler1DShadow sampler1DArray
sampler1DArrayShadow isampler1D isampler1DArray usampler1D usampler1DArray sampler2DRect
sampler2DRectShadow isampler2DRect usampler2DRect samplerBuffer isamplerBuffer usamplerBuffer
sampler2DMS isampler2DMS usampler2DMS sampler2DMSArray isampler2DMSArray usampler2DMSArray
sizeof cast namespace using
""".split())


def _shaders():
    for path in sorted(KOTLIN.glob("*.kt")):
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r'"""(#version 300 es.*?)"""', text, flags=re.S):
            yield path.name, m.group(1)


def test_there_are_shaders_to_check():
    names = {name for name, _ in _shaders()}
    assert "GridRenderer.kt" in names


def test_no_shader_uses_a_reserved_word():
    found = []
    for name, src in _shaders():
        code = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
        code = re.sub(r"//[^\n]*", " ", code)
        words = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", code))
        bad = sorted(words & RESERVED)
        if bad:
            found.append((name, bad))
    assert not found, f"reserved words in shaders: {found}"
