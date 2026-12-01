# Hidden-peak example installation smoke test

The [example guide](../../../../dev/examples/hidden_peak/README.md) used the
obsolete root install path. Source and packaging match public revision
`23ddfa019bb3751af1aad9b62ea337d922c3dbb5`; only the guide was patched before
execution. From the checkout root and a fresh Python 3.12.14 virtual environment
with no inherited `PYTHONPATH`, the documented commands were:

```sh
python -m pip install ./src/python
dexted-dsp demo hidden-peak
```

Both exited 0. The 1,024-point grid estimated 0.03974321221336768 and passed
the gain-1 check, while exact certification returned `gain_limit_not_met`.
The analytical peak is 2.0. The demonstration command returns zero because
it successfully shows the contradiction, not because the filter passed.
No timing, production change, or new research checkpoint.

[Unmodified demo output](demo.json) · [Install log (temporary paths redacted)](install.log) · [Manifest](manifest.json).
