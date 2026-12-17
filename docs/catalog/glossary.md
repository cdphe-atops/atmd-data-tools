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

## Monitoring Programs

| Code    | Full Name             | Description                                                            |
| ------- | --------------------- | ---------------------------------------------------------------------- |
| **SAT** | Stationary Air Toxics | Fixed-site air toxics monitoring stations.                             |
| **MAT** | Mobile Air Toxics     | Mobile laboratory and vehicle-mounted air toxics monitoring campaigns. |

_(Add additional program-level acronyms here as needed.)_

## Data Lake Hierarchy

Datasets in the ATMD catalog are organized hierarchically:

1. **`program`** — High-level monitoring program (e.g., `SAT`, `MAT`).
2. **`asset`** — Specific monitoring network, instrument suite, or platform (e.g., `coatts-metals`).
3. **`monitoring_location`** — Individual site code where measurements were collected (e.g., `cnco`, `chco`).

To browse and search the full list of programs, assets, and monitoring locations, see the [Program & Site Explorer](explorer.md) or run `atmd.list_assets()` / `atmd.list_locations()` in Python.
