# PO to CPI Migration Tool (Standalone)

This repository now contains a standalone desktop application that helps with a guided SAP PO to SAP CPI migration flow:

1. Enter PO and CPI connection details.
2. Check the connection.
3. Save details locally.
4. Display interfaces from PO.
5. Select interfaces to convert from PO to CPI format.
6. Update converted interfaces to CPI.
7. If CPI update fails, choose a local folder and download failed converted interfaces for manual use.

## Run

```bash
python3 app.py
```

## Data persistence

- Connection details are saved in `config.json` (created after clicking **Save Details**).
- Failed CPI updates are exported as JSON files in the folder you choose at runtime.

## Notes

- The PO interface list is currently generated sample data based on the provided PO host.
- CPI update performs HTTP POST to: `CPI_URL/api/v1/interfaces`.
- In headless environments, automatic folder opening may be unavailable, but files are still exported.
