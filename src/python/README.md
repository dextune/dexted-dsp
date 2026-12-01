# Dexted DSP Python distribution

Dexted DSP checks represented IIR filter coefficients and emits independently
verifiable certificates for the supported gain bounds. An undecided check is
not a certificate. The Python package has no required third-party dependencies
and does not need the optional C++ library for its Python checks.

Install from the repository root:

```sh
python -m pip install ./src/python
```

For an unpacked Python source distribution, run `python -m pip install .` from
the extracted directory. Run `dexted-dsp --help` or
`python -m dexted_dsp --help` after installation.

See the [project documentation](https://github.com/dextune/dexted-dsp/blob/main/docs/README.md)
for the supported API, certificate semantics, and optional native build.
This source distribution contains the Python package only, not the repository
benchmark data or C++ source tree.

`packaging/LICENSE` and `packaging/NOTICE` reproduce the repository license and
attribution notice so a standalone distribution preserves their exact text.
When either original changes, update the corresponding distribution copy.
