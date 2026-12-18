# Glossary & Acronyms

Core acronyms and terminology used across CDPHE air toxics monitoring programs and `atmd-data-tools`.

## Agencies & Standards

| Term      | Full Name                                            | Description                                                                                                |
| --------- | ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| **CDPHE** | Colorado Department of Public Health and Environment | State public health and environmental agency.                                                              |
| **APCD**  | Air Pollution Control Division                       | Division within CDPHE responsible for air quality monitoring and regulation.                               |
| **ATMD**  | Air Toxics Monitoring Data                           | CDPHE's public air toxics monitoring data lake.                                                            |
| **AQDx**  | Air Quality Data Exchange                            | Standard tabular and metadata schema (v3) used across ATMD datasets.                                       |
| **AQS**   | Air Quality System                                   | U.S. EPA's national air quality database and code standard (parameter, unit, method, and qualifier codes). |

## CDPHE ATOPs Monitoring Programs

| Code    | Description                                                                                                                                                                                                       |
| ------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **SAT** | Fixed-site air toxics monitoring stations, including COATTS 24-hour composite canister sampling for EPA NATTS hazardous air pollutants.                                                                           |
| **MAT** | Mobile laboratory and vehicle-mounted air toxics monitoring campaigns. Regulated by [HB21-1189](https://leg.colorado.gov/bills/hb21-1189){ target="\_blank" rel="noopener" }.                                     |
| **OMM** | Mobile and stationary monitoring related to Oil and Gas activity in Colorado. Responds to [OGHIR](https://cdphe.colorado.gov/dehs/oghealth/investigations){ target="\_blank" rel="noopener" } community concerns. |

## Data Lake Hierarchy

Datasets in the ATMD catalog are organized hierarchically:

1. **`program`** — High-level monitoring program (e.g., `SAT`, `MAT`).
2. **`asset`** — Specific monitoring network, instrument suite, or platform (e.g., `coatts-metals`).
3. **`monitoring_location`** — Individual site code where measurements were collected (e.g., `cnco`, `chco`).

To browse and search the full list of programs, assets, and monitoring locations, see the [Program & Site Explorer](explorer.md) or run `atmd.list_assets()` / `atmd.list_locations()` in Python.
