# Dexted DSP Python distribution

The standard-library core verifies exact coefficient models. Install the
`camilladsp` extra to parse CamillaDSP YAML pipelines.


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

For a cascade, call the Python check with represented SOS coefficients:

    from dexted_dsp import check_sos, from_sos

    result = check_sos(from_sos([[0.25, 0.125, 0.0625, 1.0, -0.125, 0.0625]]))
    if not result.verified:
        raise SystemExit(result.reason)

The v1 verifier shares exact work across the dyadic intervals in a bounded
cover, and retains the existing independent Fraction path outside that
window. The v1 format, strict cap and signed coefficient binding are unchanged.
Use the supervised worker for untrusted jobs requiring wall-clock limits.

See the [project documentation](https://github.com/dextune/dexted-dsp/blob/main/docs/README.md)
for the supported API, certificate semantics, and optional native build.
This source distribution contains the Python package only, not the repository
benchmark data or C++ source tree.

`packaging/LICENSE` and `packaging/NOTICE` reproduce the repository license and
attribution notice so a standalone distribution preserves their exact text.
When either original changes, update the corresponding distribution copy.
