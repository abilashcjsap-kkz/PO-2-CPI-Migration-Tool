# PO to CPI Migration Tool (Standalone)

This standalone desktop application provides a guided SAP PO to SAP CPI migration flow:

1. Enter PO and CPI details, including **CPI Token URL**.
2. Validate PO details + CPI tenant connectivity + token generation.
3. Save details locally.
4. Display PO interfaces.
5. Convert selected interfaces to CPI artifacts:
   - Integration Flow (iFlow)
   - Value Mapping
   - Message Mapping
6. Update converted artifacts to CPI using bearer token authentication.
7. If any CPI updates fail, select a local folder and download failed artifacts as JSON.

## Run

```bash
python3 app.py
```

## Data persistence

- Connection details are saved in `config.json` (created after clicking **Save Details**).
- Failed CPI artifact updates are exported as JSON files in the folder you choose at runtime.

## CPI endpoints used

- Token URL: entered in UI as `CPI Token URL` (OAuth client_credentials).
- `POST CPI_URL/api/v1/iflows`
- `POST CPI_URL/api/v1/valueMappings`
- `POST CPI_URL/api/v1/messageMappings`

## Notes

- The PO interface list is currently generated sample data based on the provided PO host.
- In headless environments, automatic folder opening may be unavailable, but files are still exported.
