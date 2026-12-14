# Cross-OS spawn evidence

GitHub Actions run `49215116230` on commit `a185044d`:

| Runner | Platform | Methods | Result |
|---|---|---|---|
| `ubuntu-latest` | Linux 7.0.0 | spawn, forkserver | passed |
| `windows-latest` | Windows 2025Server | spawn | passed |
| `macos-latest` | Darwin 25.6.0 | spawn, forkserver | passed |

The workflow is `.github/workflows/edge-os.yml`. Each runner imports the
repository package, starts a child with `multiprocessing`, captures a
`ValueError` and writes the event count to a result file.
