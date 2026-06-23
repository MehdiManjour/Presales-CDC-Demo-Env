# Import error files

Drop the RFO import rejection files here after copying them from the server `APP_DIR`:

- `5448B8A2ECBF54BEE063DA272C0A80D1.CSV.LOG`
- `5448B8A2ECBF54BEE063DA272C0A80D1.CSV.BAD`

## Likely server location

When the `Z:` share is available:

```
\\ADC-WXRAYCAS104.ad.regbanking.net\C$\webserver\maui\external
```

Search under `APP_DIR`, `import`, or `staging` subfolders.

## PowerShell (once Z: is mapped)

```powershell
Get-ChildItem Z:\ -Filter "5448B8A2ECBF54BEE063DA272C0A80D1.CSV.*" -Recurse -ErrorAction SilentlyContinue
```

Copy results into this folder, then ask the agent to analyze them.
