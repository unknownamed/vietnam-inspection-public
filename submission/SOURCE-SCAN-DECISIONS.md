# Source-only package review boundary

`source-private-location-scan.json` scans 256 text files among the 257 source/brand candidates. It records relative filename, line and column only, never matched credentials or private paths. Pattern totals overlap: Windows user paths also match the Unix `/Users/` detector. No literal credential assignment matched the bounded patterns; vocabulary matches are not actual secrets and are not a credential clearance.

29 files require review because they reference private paths, literal identities or private runtime/registration dependencies. The other 227 text files and one approved logo have no target pattern match; they still need the final package exclusion/license/secret review. Source files remain untouched.

## Concrete host-specific entries

- `product_codex_report_api_v3.py` lines 31–32, `product_codex_report_api_v4.py` lines 31–32 and `product_codex_report_api_v6.py` lines 32–33 contain an actual host-specific Codex executable path and authentication-home path. Do not ship those absolute path values. Any sanitized **package copy** must preserve the upstream source hash in audit metadata and be clearly identified as non-executable archival code; replacing values changes executable pins. Do not change the active originals or invent a new installation registration.
- `casting_A512_mean_query1_verifier_v1.py` lines 16/21, `Surface_resident_contract_v1.py` line 5, and `thread_context25_type_query_verifier_v1.py` plus `v3.py` lines 10/13 contain hardware/execution identity literals. They include a GPU identifier or historical result identity, not authentication secrets. They must be redacted or excluded from the public source copy under the requested identity exclusion.
- 22 relative runtime/registration reference occurrences are separately located in the JSON scan. They do not authorize copying any referenced registration, proof, environment, data, report or model asset. Preserve a concise compatibility-dependency explanation in the source inventory rather than including the private files.

The current registration closure includes historical compatibility layers, not 257 independently running components. The source archive is for actual harness code and audit; execution remains attachment to the already configured host. The new `Start.cmd/Start.ps1` verifies fixed local UI and public asset pins only, without installing or launching any backend/model.

## Public launcher settings

The final archive may include a public `settings.json` with these exact keys:

- `schema_version`: `1`
- `mode`: `attach_existing_local_ui_only`
- `entry_url`: fixed `http://127.0.0.1:8912/product-start`
- `presentation_build`: final three-digit immutable build
- `expected_assets`: exactly five `{name, sha256, bytes}` rows for `operator.css`, `operator.js`, `report.css`, `report.js`, `logo.png`

Populate those values from the final frozen build manifest. No private paths, owner UUIDs, account settings or tokens belong in this JSON. The placeholder example intentionally fails validation. `Start.ps1 -CheckOnly` does not open a browser and performs only bounded fixed GETs; normal Start opens the matching existing screen. Missing UI or a mismatching build is an explicit error, never an automatic server/model start or a silent success.
