# Third-party software and data

Licences below were read from each package's own metadata or LICENSE file on 2026-12-11. Re-check them when you upgrade.
Code licence of PepScout: MIT (see `LICENSE`).

## Software

| Package | Used for | Version checked | Licence | Notes |
|---|---|---|---|---|
| PyYAML | configuration (required) | 6.0.3 | MIT | |
| Gradio | web app (optional extra `app`) | 6.33.0 | Apache-2.0 | |
| Macrel | optional activity and haemolysis predictor, called as a separate program | 1.6.1 | MIT | Copyright (c) 2021 BigDataBiology Research Group, ISTBI/Fudan University; Celio D. Santos Junior, Luis Pedro Coelho. Full text: the `LICENSE` file inside the installed package (`macrel-1.6.1.dist-info/licenses/LICENSE`). Keep that notice if you redistribute Macrel. |
| modlAMP | optional descriptor cross-check in the report | 4.3.3 | BSD-3-Clause | |
| scikit-learn, pytest, Biopython | tests and cross-checks only (dev/validate extras) | see requirements | BSD / MIT / BSD | Not shipped with PepScout. |
| AMPidentifier, PyAMPA, AMPSeek | named in the manual | not used | not checked | Not wired in. Read each licence before wrapping. |

## Data

PepScout ships no real experimental data. Do not redistribute exports from DBAASP or APD3 unless their terms allow it.
Commit instead: the query description, the record IDs, the retrieval date and the cleaning script (the app's report records these).
Cite APD3 or DBAASP in any output that uses them, and confirm each database's current terms of use before sharing derived data.

| Source | Terms (to VERIFY on the site before use) | Redistribute? |
|---|---|---|
| DBAASP (dbaasp.org) | VERIFY | not until verified |
| APD3 (aps.unmc.edu) | VERIFY; cite APD3 or APD6 | not until verified |
| UniProt reference proteomes (human UP000005640, cattle UP000009136, chicken UP000000539, pig UP000008227) | VERIFY the IDs and the UniProt licence before download | VERIFY |
