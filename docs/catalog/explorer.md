# Monitoring Sites & Assets

<div id="atmd-catalog-explorer" class="atmd-catalog-explorer">
  <div class="atmd-filter-bar">
    <input
      type="search"
      id="atmd-catalog-filter"
      class="atmd-filter-input"
      placeholder="Filter map & tables by site, city, county, asset, pollutant, or 5-digit AQS code (e.g., Cañon, Weld, CAT, benzene, 42607, 85102)..."
      aria-label="Filter monitoring sites and assets"
      autocomplete="off"
    />
    <button type="button" id="atmd-catalog-clear" class="atmd-filter-clear" hidden>Clear</button>
    <span id="atmd-catalog-status" class="atmd-filter-status" aria-live="polite"></span>
  </div>
  <div id="atmd-catalog-map" class="atmd-catalog-map" role="region" aria-label="Map of Colorado ATMD monitoring sites and survey areas"></div>
  <div class="atmd-map-legend">
    <span><i class="atmd-swatch atmd-swatch--fixed"></i> Fixed Site (<code>SAT</code> / <code>MT GOAT</code>)</span>
    <span><i class="atmd-swatch atmd-swatch--route"></i> HB21-1189 Mobile Route (<code>CAT</code> / <code>EMU</code>)</span>
    <span><i class="atmd-swatch atmd-swatch--campaign"></i> Targeted O&amp;G Survey Area (<code>OMM</code>)</span>
  </div>
</div>

Use this page to find what air toxics measurements CDPHE publishes and which filter codes to pass into `atmd.search()`, `atmd.plan()`, `atmd.query()`, and `atmd.export()`.

Every dataset in ATMD is organized around three concepts:

- **`program`** : The monitoring initiative: Stationary Air Toxics (`"SAT"`), Mobile Air Toxics (`"MAT"`), or Oil & Gas Mobile Monitoring (`"OMM"`).
- **`asset`** : The instrument suite, sampling network, or mobile platform (for example, `"coatts-metals"`, `"cat"`, `"emu"`, or `"moose"`).
- **`monitoring_location`** : The station code for fixed sites (e.g., `"cnco"`), consistent corridor code for HB21-1189 mobile routes, or survey area code / geographic bounding box (`bbox`) for targeted campaigns.

<!-- BEGIN GENERATED: MAP_DATA -->
<!-- prettier-ignore-start -->
<script type="application/json" id="atmd-catalog-data">
{
  "assets": {
    "coatts-carbonyls": {
      "search": "coatts-carbonyls coatts carbonyls carbonyls 24-hr integrated cartridge (1-in-6 day) sat cnco coco gpco jfco lsco poco cañon city fremont colorado springs el paso grand junction mesa jefferson county | wheat ridge jefferson la salle weld pueblo pueblo 43502 43503 43504 43510 43517 43518 43528 43551 43552 45501 68105 68108 formaldehyde acetaldehyde acetone acrolein ambient temperature barometric pressure"
    },
    "coatts-metals": {
      "search": "coatts-metals coatts metals particulate metals 24-hr integrated filter (1-in-6 day) sat cnco coco gpco jfco lsco poco cañon city fremont colorado springs el paso grand junction mesa jefferson county | wheat ridge jefferson la salle weld pueblo pueblo 68105 68108 85102 85103 85105 85110 85112 85113 85128 85132 85136 85154 ambient temperature barometric pressure antimony arsenic beryllium cadmium chromium cobalt lead manganese nickel selenium"
    },
    "coatts-pahs": {
      "search": "coatts-pahs coatts pahs polycyclic aromatic hydrocarbons 24-hr integrated puf/filter (1-in-6 day) sat adco cnco coco gpco jfco lsco poco commerce city | birch st adams cañon city fremont colorado springs el paso grand junction mesa jefferson county | wheat ridge jefferson la salle weld pueblo pueblo 17141 17147 17148 17149 17150 17151 17201 17204 17208 17211 17212 17215 17220 17223 17224 17231 17237 17242 17243 68105 68108 naphthalene benzo[a]anthracene chrysene fluoranthene fluorene phenanthrene pyrene benzo[a]pyrene ambient temperature barometric pressure"
    },
    "coatts-vocs": {
      "search": "coatts-vocs coatts vocs volatile organic compounds 24-hr composite canister (1-in-6 day) sat adco cnco coco gpco jfco lsco poco commerce city | birch st adams cañon city fremont colorado springs el paso grand junction mesa jefferson county | wheat ridge jefferson la salle weld pueblo pueblo 42153 43208 43218 43233 43372 43373 43396 43438 43441 43502 43503 43504 43509 43510 43517 43518 43528 43551 43552 43560 43601 43702 43704 43801 43802 43803 43804 43806 43811 43812 43813 43814 43815 43817 43818 43819 43820 43821 43823 43824 43826 43828 43829 43830 43831 43832 43835 43836 43838 43839 43843 43844 43860 45109 45201 45202 45203 45204 45207 45208 45220 45501 45801 45805 45806 45807 45810 68105 68108 1,3-butadiene formaldehyde acetaldehyde acetone chloromethane dichloromethane carbon tetrachloride tetrachloroethylene trichloroethylene vinyl chloride benzene toluene ethylbenzene o-xylene styrene acrolein ambient temperature barometric pressure"
    },
    "cat": {
      "search": "cat cat mobile air toxics high-time-resolution mobile lab (3–4 hr route drives & targeted deployments) mat special-deployment north front range special deployments multi-county 42607 hydrogen cyanide"
    },
    "emu": {
      "search": "emu emu mobile air toxics high-time-resolution mobile lab (3–4 hr route drives & targeted deployments) mat special-deployment north front range special deployments multi-county 42607 hydrogen cyanide"
    },
    "mtgoat-adams": {
      "search": "mtgoat-adams mt goat continuous community air toxics & meteorology high-time-resolution fixed community shelter mat adams commerce city | birch st (mt goat) adams 42402 45201 61101 hydrogen sulfide benzene wind speed"
    },
    "moose": {
      "search": "moose moose oil & gas plume & meteorological measurements targeted mobile & stationary oghir deployments omm ews-14 ews-3 ews-6 ngl-c6 ews-14 o&g survey area weld ews-3 o&g survey area weld ews-6 o&g survey area weld ngl-c6 o&g survey area weld 61101 wind speed"
    },
    "coops-carbonyls": {
      "search": "coops-carbonyls coops carbonyls carbonyls integrated cartridge sat chco pvco littleton | chatfield douglas platteville weld 43502 43503 43504 43510 43517 43518 43528 43551 43552 45501 formaldehyde acetaldehyde acetone acrolein"
    },
    "coops-methane": {
      "search": "coops-methane coops methane methane integrated whole-air sample sat bfco chco mpco pvco brighton | todd creek fire adams littleton | chatfield douglas greeley | missile park weld platteville weld 43201 methane"
    },
    "coops-snmocs": {
      "search": "coops-snmocs coops snmocs speciated non-methane organic compounds speciated hydrocarbon canister sat bfco chco mpco pvco brighton | todd creek fire adams littleton | chatfield douglas greeley | missile park weld platteville weld 43102 43103 43132 43141 43142 43143 43144 43145 43201 43202 43203 43204 43205 43206 43212 43214 43216 43217 43218 43220 43221 43224 43225 43226 43227 43228 43230 43231 43232 43233 43234 43235 43236 43238 43242 43243 43244 43245 43246 43247 43248 43249 43250 43252 43253 43256 43257 43261 43262 43263 43270 43279 43280 43282 43283 43284 43285 43289 43290 43291 43292 43299 43328 43330 43954 43960 45109 45201 45202 45203 45204 45207 45208 45209 45210 45211 45212 45213 45218 45219 45220 45225 methane ethane ethylene propane 1,3-butadiene benzene toluene ethylbenzene o-xylene styrene"
    }
  },
  "locations": [
    {
      "code": "adams",
      "name": "Commerce City | Birch St (MT GOAT)",
      "county": "Adams",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "MAT"
      ],
      "assets": [
        "mtgoat-adams"
      ],
      "date_coverage": "2025-10 to 2026-07",
      "lat": 39.8281,
      "lon": -104.9364,
      "plot_lat": 39.8281,
      "plot_lon": -104.9371,
      "bbox": [
        -104.9364,
        39.8281,
        -104.9364,
        39.8281
      ],
      "colocated_with": [
        "adco"
      ],
      "search": "adams commerce city | birch st (mt goat) adams fixed mat mtgoat-adams mt goat 42402 45201 61101 hydrogen sulfide benzene wind speed"
    },
    {
      "code": "adco",
      "name": "Commerce City | Birch St",
      "county": "Adams",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coatts-pahs",
        "coatts-vocs"
      ],
      "date_coverage": "2025-01 to 2025-12",
      "lat": 39.8281,
      "lon": -104.9365,
      "plot_lat": 39.8281,
      "plot_lon": -104.9358,
      "bbox": [
        -104.9365,
        39.8281,
        -104.9365,
        39.8281
      ],
      "colocated_with": [
        "adams"
      ],
      "search": "adco commerce city | birch st adams fixed sat coatts-pahs coatts-vocs coatts pahs coatts vocs 17141 17147 17148 17149 17150 17151 17201 17204 17208 17211 17212 17215 17220 17223 17224 17231 17237 17242 17243 42153 43208 43218 43233 43372 43373 43396 43438 43441 43502 43503 43504 43509 43510 43517 43518 43528 43551 43552 43560 43601 43704 43801 43802 43803 43804 43806 43811 43812 43813 43814 43815 43817 43818 43819 43820 43821 43823 43824 43826 43828 43829 43830 43831 43832 43835 43836 43838 43839 43843 43844 43860 45109 45201 45202 45203 45204 45207 45208 45220 45501 45801 45805 45806 45807 45810 68105 68108 naphthalene benzo[a]anthracene chrysene fluoranthene fluorene phenanthrene pyrene benzo[a]pyrene 1,3-butadiene formaldehyde acetaldehyde acetone chloromethane dichloromethane carbon tetrachloride tetrachloroethylene trichloroethylene vinyl chloride benzene toluene ethylbenzene o-xylene styrene acrolein ambient temperature barometric pressure"
    },
    {
      "code": "bfco",
      "name": "Brighton | Todd Creek Fire",
      "county": "Adams",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coops-methane",
        "coops-snmocs"
      ],
      "date_coverage": "2025-01 to 2025-12",
      "lat": 39.9851,
      "lon": -104.8667,
      "plot_lat": 39.9851,
      "plot_lon": -104.8667,
      "bbox": [
        -104.8667,
        39.9851,
        -104.8667,
        39.9851
      ],
      "colocated_with": [],
      "search": "bfco brighton | todd creek fire adams fixed sat coops-methane coops-snmocs coops methane coops snmocs 43102 43103 43132 43141 43144 43145 43201 43202 43203 43204 43205 43206 43212 43214 43216 43217 43218 43220 43221 43224 43225 43226 43227 43228 43230 43231 43232 43233 43234 43235 43236 43238 43242 43243 43244 43245 43246 43247 43248 43249 43250 43252 43253 43256 43257 43261 43262 43263 43270 43279 43280 43282 43283 43284 43285 43289 43290 43291 43292 43299 43328 43330 43954 43960 45109 45201 45202 45203 45204 45207 45208 45209 45210 45211 45212 45213 45218 45219 45220 45225 methane ethane ethylene propane 1,3-butadiene benzene toluene ethylbenzene o-xylene styrene"
    },
    {
      "code": "chco",
      "name": "Littleton | Chatfield",
      "county": "Douglas",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coops-carbonyls",
        "coops-methane",
        "coops-snmocs"
      ],
      "date_coverage": "2025-01 to 2025-12",
      "lat": 39.5345,
      "lon": -105.0704,
      "plot_lat": 39.5345,
      "plot_lon": -105.0704,
      "bbox": [
        -105.0704,
        39.5345,
        -105.0704,
        39.5345
      ],
      "colocated_with": [],
      "search": "chco littleton | chatfield douglas fixed sat coops-carbonyls coops-methane coops-snmocs coops carbonyls coops methane coops snmocs 43102 43103 43132 43141 43142 43143 43144 43145 43201 43202 43203 43204 43205 43206 43212 43214 43216 43217 43218 43220 43221 43224 43225 43226 43227 43228 43230 43231 43232 43233 43234 43235 43236 43238 43242 43243 43244 43245 43246 43247 43248 43249 43250 43252 43253 43256 43257 43261 43262 43263 43270 43279 43280 43282 43283 43284 43285 43289 43290 43291 43292 43299 43328 43330 43502 43503 43504 43510 43517 43518 43528 43551 43552 43954 43960 45109 45201 45202 45203 45204 45207 45208 45209 45210 45211 45212 45213 45218 45219 45220 45225 45501 methane ethane ethylene propane 1,3-butadiene formaldehyde acetaldehyde acetone benzene toluene ethylbenzene o-xylene styrene acrolein"
    },
    {
      "code": "cnco",
      "name": "Cañon City",
      "county": "Fremont",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coatts-carbonyls",
        "coatts-metals",
        "coatts-pahs",
        "coatts-vocs"
      ],
      "date_coverage": "2025-07 to 2025-12",
      "lat": 38.4695,
      "lon": -105.2083,
      "plot_lat": 38.4695,
      "plot_lon": -105.2083,
      "bbox": [
        -105.2083,
        38.4695,
        -105.2083,
        38.4695
      ],
      "colocated_with": [],
      "search": "cnco cañon city fremont fixed sat coatts-carbonyls coatts-metals coatts-pahs coatts-vocs coatts carbonyls coatts metals coatts pahs coatts vocs 17141 17147 17148 17149 17150 17151 17201 17204 17208 17211 17212 17215 17220 17223 17224 17231 17237 17242 17243 42153 43208 43218 43233 43372 43373 43396 43438 43441 43502 43503 43504 43509 43510 43517 43518 43528 43551 43552 43560 43601 43704 43801 43802 43803 43804 43806 43811 43812 43813 43814 43815 43817 43818 43819 43820 43821 43823 43824 43826 43828 43829 43830 43831 43832 43835 43836 43838 43839 43843 43844 43860 45109 45201 45202 45203 45204 45207 45208 45220 45501 45801 45805 45806 45807 45810 68105 68108 85102 85103 85105 85110 85112 85113 85128 85132 85136 85154 naphthalene benzo[a]anthracene chrysene fluoranthene fluorene phenanthrene pyrene benzo[a]pyrene 1,3-butadiene formaldehyde acetaldehyde acetone chloromethane dichloromethane carbon tetrachloride tetrachloroethylene trichloroethylene vinyl chloride benzene toluene ethylbenzene o-xylene styrene acrolein ambient temperature barometric pressure antimony arsenic beryllium cadmium chromium cobalt lead manganese nickel selenium"
    },
    {
      "code": "coco",
      "name": "Colorado Springs",
      "county": "El Paso",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coatts-carbonyls",
        "coatts-metals",
        "coatts-pahs",
        "coatts-vocs"
      ],
      "date_coverage": "2025-07 to 2025-12",
      "lat": 38.848,
      "lon": -104.8286,
      "plot_lat": 38.848,
      "plot_lon": -104.8286,
      "bbox": [
        -104.8286,
        38.848,
        -104.8286,
        38.848
      ],
      "colocated_with": [],
      "search": "coco colorado springs el paso fixed sat coatts-carbonyls coatts-metals coatts-pahs coatts-vocs coatts carbonyls coatts metals coatts pahs coatts vocs 17141 17147 17148 17149 17150 17151 17201 17204 17208 17211 17212 17215 17220 17223 17224 17231 17237 17242 17243 42153 43208 43218 43233 43372 43373 43396 43438 43441 43502 43503 43504 43509 43510 43517 43518 43528 43551 43552 43560 43601 43704 43801 43802 43803 43804 43806 43811 43812 43813 43814 43815 43817 43818 43819 43820 43821 43823 43824 43826 43828 43829 43830 43831 43832 43835 43836 43838 43839 43843 43844 43860 45109 45201 45202 45203 45204 45207 45208 45220 45501 45801 45805 45806 45807 45810 68105 68108 85102 85103 85105 85110 85112 85113 85128 85132 85136 85154 naphthalene benzo[a]anthracene chrysene fluoranthene fluorene phenanthrene pyrene benzo[a]pyrene 1,3-butadiene formaldehyde acetaldehyde acetone chloromethane dichloromethane carbon tetrachloride tetrachloroethylene trichloroethylene vinyl chloride benzene toluene ethylbenzene o-xylene styrene acrolein ambient temperature barometric pressure antimony arsenic beryllium cadmium chromium cobalt lead manganese nickel selenium"
    },
    {
      "code": "ews-14",
      "name": "EWS-14 O&G Survey Area",
      "county": "Weld",
      "category": "campaign",
      "map_display": "area",
      "programs": [
        "OMM"
      ],
      "assets": [
        "moose"
      ],
      "date_coverage": "2021-08 to 2025-12",
      "lat": 40.2124,
      "lon": -104.715,
      "plot_lat": 40.2124,
      "plot_lon": -104.715,
      "bbox": [
        -104.73,
        40.2065,
        -104.7,
        40.2182
      ],
      "colocated_with": [],
      "search": "ews-14 ews-14 o&g survey area weld campaign omm moose moose 61101 wind speed"
    },
    {
      "code": "ews-3",
      "name": "EWS-3 O&G Survey Area",
      "county": "Weld",
      "category": "campaign",
      "map_display": "area",
      "programs": [
        "OMM"
      ],
      "assets": [
        "moose"
      ],
      "date_coverage": "2026-02 to 2026-08",
      "lat": 40.3013,
      "lon": -104.75,
      "plot_lat": 40.3013,
      "plot_lon": -104.75,
      "bbox": [
        -104.754,
        40.2996,
        -104.746,
        40.303
      ],
      "colocated_with": [],
      "search": "ews-3 ews-3 o&g survey area weld campaign omm moose moose 61101 wind speed"
    },
    {
      "code": "ews-6",
      "name": "EWS-6 O&G Survey Area",
      "county": "Weld",
      "category": "campaign",
      "map_display": "area",
      "programs": [
        "OMM"
      ],
      "assets": [
        "moose"
      ],
      "date_coverage": "2021-10 to 2026-09",
      "lat": 40.1249,
      "lon": -104.88,
      "plot_lat": 40.1249,
      "plot_lon": -104.88,
      "bbox": [
        -104.89,
        40.119,
        -104.87,
        40.1309
      ],
      "colocated_with": [],
      "search": "ews-6 ews-6 o&g survey area weld campaign omm moose moose 61101 wind speed"
    },
    {
      "code": "gpco",
      "name": "Grand Junction",
      "county": "Mesa",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coatts-carbonyls",
        "coatts-metals",
        "coatts-pahs",
        "coatts-vocs"
      ],
      "date_coverage": "2025-01 to 2025-12",
      "lat": 39.064,
      "lon": -108.5614,
      "plot_lat": 39.064,
      "plot_lon": -108.5614,
      "bbox": [
        -108.5615,
        39.0638,
        -108.5612,
        39.0643
      ],
      "colocated_with": [],
      "search": "gpco grand junction mesa fixed sat coatts-carbonyls coatts-metals coatts-pahs coatts-vocs coatts carbonyls coatts metals coatts pahs coatts vocs 17141 17147 17148 17149 17150 17151 17201 17204 17208 17211 17212 17215 17220 17223 17224 17231 17237 17242 17243 42153 43208 43218 43233 43372 43373 43396 43438 43441 43502 43503 43504 43509 43510 43517 43518 43528 43551 43552 43560 43601 43704 43801 43802 43803 43804 43806 43811 43812 43813 43814 43815 43817 43818 43819 43820 43821 43823 43824 43826 43828 43829 43830 43831 43832 43835 43836 43838 43839 43843 43844 43860 45109 45201 45202 45203 45204 45207 45208 45220 45501 45801 45805 45806 45807 45810 68105 68108 85102 85103 85105 85110 85112 85113 85128 85132 85136 85154 naphthalene benzo[a]anthracene chrysene fluoranthene fluorene phenanthrene pyrene benzo[a]pyrene 1,3-butadiene formaldehyde acetaldehyde acetone chloromethane dichloromethane carbon tetrachloride tetrachloroethylene trichloroethylene vinyl chloride benzene toluene ethylbenzene o-xylene styrene acrolein ambient temperature barometric pressure antimony arsenic beryllium cadmium chromium cobalt lead manganese nickel selenium"
    },
    {
      "code": "jfco",
      "name": "Jefferson County | Wheat Ridge",
      "county": "Jefferson",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coatts-carbonyls",
        "coatts-metals",
        "coatts-pahs",
        "coatts-vocs"
      ],
      "date_coverage": "2025-07 to 2025-12",
      "lat": 39.7811,
      "lon": -105.1076,
      "plot_lat": 39.7811,
      "plot_lon": -105.1076,
      "bbox": [
        -105.1076,
        39.7811,
        -105.1076,
        39.7811
      ],
      "colocated_with": [],
      "search": "jfco jefferson county | wheat ridge jefferson fixed sat coatts-carbonyls coatts-metals coatts-pahs coatts-vocs coatts carbonyls coatts metals coatts pahs coatts vocs 17141 17147 17148 17149 17150 17151 17201 17204 17208 17211 17212 17215 17220 17223 17224 17231 17237 17242 17243 42153 43208 43218 43233 43372 43373 43396 43438 43441 43502 43503 43504 43509 43510 43517 43518 43528 43551 43552 43560 43601 43702 43704 43801 43802 43803 43804 43806 43811 43812 43813 43814 43815 43817 43818 43819 43820 43821 43823 43824 43826 43828 43829 43830 43831 43832 43835 43836 43838 43839 43843 43844 43860 45109 45201 45202 45203 45204 45207 45208 45220 45501 45801 45805 45806 45807 45810 68105 68108 85102 85103 85105 85110 85112 85113 85128 85132 85136 85154 naphthalene benzo[a]anthracene chrysene fluoranthene fluorene phenanthrene pyrene benzo[a]pyrene 1,3-butadiene formaldehyde acetaldehyde acetone chloromethane dichloromethane carbon tetrachloride tetrachloroethylene trichloroethylene vinyl chloride benzene toluene ethylbenzene o-xylene styrene acrolein ambient temperature barometric pressure antimony arsenic beryllium cadmium chromium cobalt lead manganese nickel selenium"
    },
    {
      "code": "lsco",
      "name": "La Salle",
      "county": "Weld",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coatts-carbonyls",
        "coatts-metals",
        "coatts-pahs",
        "coatts-vocs"
      ],
      "date_coverage": "2025-01 to 2025-12",
      "lat": 40.2614,
      "lon": -104.7065,
      "plot_lat": 40.2614,
      "plot_lon": -104.7065,
      "bbox": [
        -104.7065,
        40.2614,
        -104.7065,
        40.2614
      ],
      "colocated_with": [],
      "search": "lsco la salle weld fixed sat coatts-carbonyls coatts-metals coatts-pahs coatts-vocs coatts carbonyls coatts metals coatts pahs coatts vocs 17141 17147 17148 17149 17150 17151 17201 17204 17208 17211 17212 17215 17220 17223 17224 17231 17237 17242 17243 42153 43208 43218 43233 43372 43373 43396 43438 43441 43502 43503 43504 43509 43510 43517 43518 43528 43551 43552 43560 43601 43704 43801 43802 43803 43804 43806 43811 43812 43813 43814 43815 43817 43818 43819 43820 43821 43823 43824 43826 43828 43829 43830 43831 43832 43835 43836 43838 43839 43843 43844 43860 45109 45201 45202 45203 45204 45207 45208 45220 45501 45801 45805 45806 45807 45810 68105 68108 85102 85103 85105 85110 85112 85113 85128 85132 85136 85154 naphthalene benzo[a]anthracene chrysene fluoranthene fluorene phenanthrene pyrene benzo[a]pyrene 1,3-butadiene formaldehyde acetaldehyde acetone chloromethane dichloromethane carbon tetrachloride tetrachloroethylene trichloroethylene vinyl chloride benzene toluene ethylbenzene o-xylene styrene acrolein ambient temperature barometric pressure antimony arsenic beryllium cadmium chromium cobalt lead manganese nickel selenium"
    },
    {
      "code": "mpco",
      "name": "Greeley | Missile Park",
      "county": "Weld",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coops-methane",
        "coops-snmocs"
      ],
      "date_coverage": "2025-01 to 2025-12",
      "lat": 40.4289,
      "lon": -104.8615,
      "plot_lat": 40.4289,
      "plot_lon": -104.8615,
      "bbox": [
        -104.8615,
        40.4289,
        -104.8615,
        40.4289
      ],
      "colocated_with": [],
      "search": "mpco greeley | missile park weld fixed sat coops-methane coops-snmocs coops methane coops snmocs 43102 43103 43132 43141 43142 43143 43144 43145 43201 43202 43203 43204 43205 43206 43212 43214 43216 43217 43218 43220 43221 43224 43225 43226 43227 43228 43230 43231 43232 43233 43234 43235 43236 43238 43242 43243 43244 43245 43246 43247 43248 43249 43250 43252 43253 43256 43257 43261 43262 43263 43270 43279 43280 43282 43283 43284 43285 43289 43290 43291 43292 43299 43328 43330 43954 43960 45109 45201 45202 45203 45204 45207 45208 45209 45210 45211 45212 45213 45218 45219 45220 45225 methane ethane ethylene propane 1,3-butadiene benzene toluene ethylbenzene o-xylene styrene"
    },
    {
      "code": "ngl-c6",
      "name": "NGL-C6 O&G Survey Area",
      "county": "Weld",
      "category": "campaign",
      "map_display": "area",
      "programs": [
        "OMM"
      ],
      "assets": [
        "moose"
      ],
      "date_coverage": "2022-12 to 2026-05",
      "lat": 40.1945,
      "lon": -104.6985,
      "plot_lat": 40.1945,
      "plot_lon": -104.6985,
      "bbox": [
        -104.7,
        40.1883,
        -104.697,
        40.2007
      ],
      "colocated_with": [],
      "search": "ngl-c6 ngl-c6 o&g survey area weld campaign omm moose moose 61101 wind speed"
    },
    {
      "code": "poco",
      "name": "Pueblo",
      "county": "Pueblo",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coatts-carbonyls",
        "coatts-metals",
        "coatts-pahs",
        "coatts-vocs"
      ],
      "date_coverage": "2025-07 to 2025-12",
      "lat": 38.2362,
      "lon": -104.5814,
      "plot_lat": 38.2362,
      "plot_lon": -104.5814,
      "bbox": [
        -104.5814,
        38.2362,
        -104.5814,
        38.2362
      ],
      "colocated_with": [],
      "search": "poco pueblo pueblo fixed sat coatts-carbonyls coatts-metals coatts-pahs coatts-vocs coatts carbonyls coatts metals coatts pahs coatts vocs 17141 17147 17148 17149 17150 17151 17201 17204 17208 17211 17212 17215 17220 17223 17224 17231 17237 17242 17243 42153 43208 43218 43233 43372 43373 43396 43438 43441 43502 43503 43504 43509 43510 43517 43518 43528 43551 43552 43560 43601 43704 43801 43802 43803 43804 43806 43811 43812 43813 43814 43815 43817 43818 43819 43820 43821 43823 43824 43826 43828 43829 43830 43831 43832 43835 43836 43838 43839 43843 43844 43860 45109 45201 45202 45203 45204 45207 45208 45220 45501 45801 45805 45806 45807 45810 68105 68108 85102 85103 85105 85110 85112 85113 85128 85132 85136 85154 naphthalene benzo[a]anthracene chrysene fluoranthene fluorene phenanthrene pyrene benzo[a]pyrene 1,3-butadiene formaldehyde acetaldehyde acetone chloromethane dichloromethane carbon tetrachloride tetrachloroethylene trichloroethylene vinyl chloride benzene toluene ethylbenzene o-xylene styrene acrolein ambient temperature barometric pressure antimony arsenic beryllium cadmium chromium cobalt lead manganese nickel selenium"
    },
    {
      "code": "pvco",
      "name": "Platteville",
      "county": "Weld",
      "category": "fixed",
      "map_display": "pin",
      "programs": [
        "SAT"
      ],
      "assets": [
        "coops-carbonyls",
        "coops-methane",
        "coops-snmocs"
      ],
      "date_coverage": "2025-01 to 2025-12",
      "lat": 40.2094,
      "lon": -104.824,
      "plot_lat": 40.2094,
      "plot_lon": -104.824,
      "bbox": [
        -104.824,
        40.2094,
        -104.824,
        40.2094
      ],
      "colocated_with": [],
      "search": "pvco platteville weld fixed sat coops-carbonyls coops-methane coops-snmocs coops carbonyls coops methane coops snmocs 43102 43103 43132 43141 43142 43143 43144 43145 43201 43202 43203 43204 43205 43206 43212 43214 43216 43217 43218 43220 43221 43224 43225 43226 43227 43228 43230 43231 43232 43233 43234 43235 43236 43238 43242 43243 43244 43245 43246 43247 43248 43249 43250 43252 43253 43256 43257 43261 43262 43263 43270 43279 43280 43282 43283 43284 43285 43289 43290 43291 43292 43299 43328 43330 43502 43503 43504 43510 43517 43518 43528 43551 43552 43954 43960 45109 45201 45202 45203 45204 45207 45208 45209 45210 45211 45212 45213 45218 45219 45220 45225 45501 methane ethane ethylene propane 1,3-butadiene formaldehyde acetaldehyde acetone benzene toluene ethylbenzene o-xylene styrene acrolein"
    },
    {
      "code": "special-deployment",
      "name": "North Front Range Special Deployments",
      "county": "Multi-county",
      "category": "campaign",
      "map_display": "none",
      "programs": [
        "MAT"
      ],
      "assets": [
        "cat",
        "emu"
      ],
      "date_coverage": "2024-10 to 2026-06",
      "lat": 40.0397,
      "lon": -104.8374,
      "plot_lat": 40.0397,
      "plot_lon": -104.8374,
      "bbox": [
        -105.1096,
        39.7743,
        -104.5652,
        40.3052
      ],
      "colocated_with": [],
      "search": "special-deployment north front range special deployments multi-county campaign mat cat emu cat emu 42607 hydrogen cyanide"
    }
  ]
}
</script>
<!-- prettier-ignore-end -->
<!-- END GENERATED: MAP_DATA -->

---

## Monitoring Locations & Mobile Routes (`monitoring_location`)

<!-- BEGIN GENERATED: LOCATIONS_TABS -->
<!-- prettier-ignore-start -->
=== "Fixed Monitoring Sites"

    Pass any code in the first column as `monitoring_location="..."`:

    | `monitoring_location` | Site / City | County | Latitude, Longitude | Published Assets | Date Coverage |
    | --------------------- | ----------- | ------ | ------------------- | ---------------- | ------------- |
    | `"adams"` | Commerce City \| Birch St (MT GOAT) | Adams | `39.8281, -104.9364` | `mtgoat-adams` | `2025-10 to 2026-07` |
    | `"adco"` | Commerce City \| Birch St | Adams | `39.8281, -104.9365` | `coatts-pahs`, `coatts-vocs` | `2025-01 to 2025-12` |
    | `"bfco"` | Brighton \| Todd Creek Fire | Adams | `39.9851, -104.8667` | `coops-methane`, `coops-snmocs` | `2025-01 to 2025-12` |
    | `"chco"` | Littleton \| Chatfield | Douglas | `39.5345, -105.0704` | `coops-carbonyls`, `coops-methane`, `coops-snmocs` | `2025-01 to 2025-12` |
    | `"cnco"` | Cañon City | Fremont | `38.4695, -105.2083` | `coatts-carbonyls`, `coatts-metals`, `coatts-pahs`, `coatts-vocs` | `2025-07 to 2025-12` |
    | `"coco"` | Colorado Springs | El Paso | `38.8480, -104.8286` | `coatts-carbonyls`, `coatts-metals`, `coatts-pahs`, `coatts-vocs` | `2025-07 to 2025-12` |
    | `"gpco"` | Grand Junction | Mesa | `39.0640, -108.5614` | `coatts-carbonyls`, `coatts-metals`, `coatts-pahs`, `coatts-vocs` | `2025-01 to 2025-12` |
    | `"jfco"` | Jefferson County \| Wheat Ridge | Jefferson | `39.7811, -105.1076` | `coatts-carbonyls`, `coatts-metals`, `coatts-pahs`, `coatts-vocs` | `2025-07 to 2025-12` |
    | `"lsco"` | La Salle | Weld | `40.2614, -104.7065` | `coatts-carbonyls`, `coatts-metals`, `coatts-pahs`, `coatts-vocs` | `2025-01 to 2025-12` |
    | `"mpco"` | Greeley \| Missile Park | Weld | `40.4289, -104.8615` | `coops-methane`, `coops-snmocs` | `2025-01 to 2025-12` |
    | `"poco"` | Pueblo | Pueblo | `38.2362, -104.5814` | `coatts-carbonyls`, `coatts-metals`, `coatts-pahs`, `coatts-vocs` | `2025-07 to 2025-12` |
    | `"pvco"` | Platteville | Weld | `40.2094, -104.8240` | `coops-carbonyls`, `coops-methane`, `coops-snmocs` | `2025-01 to 2025-12` |

=== "HB21-1189 Mobile Monitoring"

    Under Colorado HB21-1189, CDPHE's CAT and EMU mobile laboratories drive recurring
    3-4 hour road-sampling routes (~30 mobile route drives per quarter split evenly
    across 3 consistent corridors), targeting Hydrogen Cyanide (`42607`), Hydrogen
    Sulfide (`42402`), and Benzene (`45201`).

    !!! info "Route Backfill in Progress"
        Named HB21-1189 mobile route slices (such as `"suncor"` and
        `"collins-aerospace"`) are currently being backfilled into ATMD and will
        appear in this table and on the map automatically once published.
        Currently published CAT and EMU special-study drives can be queried today
        via `asset=["cat", "emu"]`, `monitoring_location="special-deployment"`,
        or a geographic bounding box (`bbox`).

=== "Targeted Campaigns"

    Targeted community deployments and OGHIR oil-and-gas investigations. Pass a
    `monitoring_location` code below or filter any study area spatially with `bbox`:

    | `monitoring_location` | Campaign / Survey Area | County | Bounding Box (`min_lon, min_lat, max_lon, max_lat`) | Published Assets | Date Coverage |
    | --------------------- | ---------------------- | ------ | --------------------------------------------------- | ---------------- | ------------- |
    | `"ews-14"` | EWS-14 O&G Survey Area | Weld | `(-104.7300, 40.2065, -104.7000, 40.2182)` | `moose` | `2021-08 to 2025-12` |
    | `"ews-3"` | EWS-3 O&G Survey Area | Weld | `(-104.7540, 40.2996, -104.7460, 40.3030)` | `moose` | `2026-02 to 2026-08` |
    | `"ews-6"` | EWS-6 O&G Survey Area | Weld | `(-104.8900, 40.1190, -104.8700, 40.1309)` | `moose` | `2021-10 to 2026-09` |
    | `"ngl-c6"` | NGL-C6 O&G Survey Area | Weld | `(-104.7000, 40.1883, -104.6970, 40.2007)` | `moose` | `2022-12 to 2026-05` |
    | `"special-deployment"` | North Front Range Special Deployments | Multi-county | `(-105.1096, 39.7743, -104.5652, 40.3052)` | `cat`, `emu` | `2024-10 to 2026-06` |

    *Note: If a mobile dataset is published without an assigned location code, its*
    *`monitoring_location` appears as `None` / `NaN` in `pandas` (discoverable via*
    *`atmd.search(program=["MAT", "OMM"])` or `atmd.search(bbox=...)`).*
<!-- prettier-ignore-end -->
<!-- END GENERATED: LOCATIONS_TABS -->

---

## Instrument Suites & Mobile Platforms (`asset`)

Pass any code in the first column as `asset="..."` in Python:

<!-- BEGIN GENERATED: ASSETS_TABLE -->

| `asset` Code         | Program | Suite / Platform | Currently Published Parameters                                                                                   | Sampling & Time Resolution                                                   | Active Locations                                       | Date Coverage        |
| -------------------- | ------- | ---------------- | ---------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- | ------------------------------------------------------ | -------------------- |
| `"coatts-carbonyls"` | `SAT`   | COATTS Carbonyls | Carbonyls: 12 parameters (e.g., Formaldehyde `43502`, Acetaldehyde `43503`, Acrolein `45501`)                    | 24-hr integrated cartridge (1-in-6 day)                                      | `cnco`, `coco`, `gpco`, `jfco`, `lsco`, `poco`         | `2025-01 to 2025-12` |
| `"coatts-metals"`    | `SAT`   | COATTS Metals    | Particulate metals: 12 parameters (e.g., Antimony `85102`, Arsenic `85103`, Lead `85128`, Manganese `85132`)     | 24-hr integrated filter (1-in-6 day)                                         | `cnco`, `coco`, `gpco`, `jfco`, `lsco`, `poco`         | `2025-01 to 2025-12` |
| `"coatts-pahs"`      | `SAT`   | COATTS PAHs      | Polycyclic aromatic hydrocarbons: 21 parameters (e.g., Naphthalene `17141`, Benzo[a]pyrene `17242`)              | 24-hr integrated PUF/filter (1-in-6 day)                                     | `adco`, `cnco`, `coco`, `gpco`, `jfco`, `lsco`, `poco` | `2025-01 to 2025-12` |
| `"coatts-vocs"`      | `SAT`   | COATTS VOCs      | Volatile organic compounds: 69 parameters (e.g., Benzene `45201`, Toluene `45202`, Formaldehyde `43502`)         | 24-hr composite canister (1-in-6 day)                                        | `adco`, `cnco`, `coco`, `gpco`, `jfco`, `lsco`, `poco` | `2025-01 to 2025-12` |
| `"cat"`              | `MAT`   | CAT              | Hydrogen Cyanide (`42607`)                                                                                       | High-time-resolution mobile lab (3–4 hr route drives & targeted deployments) | `special-deployment`                                   | `2024-10 to 2026-03` |
| `"emu"`              | `MAT`   | EMU              | Hydrogen Cyanide (`42607`)                                                                                       | High-time-resolution mobile lab (3–4 hr route drives & targeted deployments) | `special-deployment`                                   | `2024-12 to 2026-06` |
| `"mtgoat-adams"`     | `MAT`   | MT GOAT          | Hydrogen Sulfide (`42402`), Benzene (`45201`), Wind Speed (`61101`)                                              | High-time-resolution fixed community shelter                                 | `adams`                                                | `2025-10 to 2026-07` |
| `"moose"`            | `OMM`   | MOOSE            | Wind Speed (`61101`)                                                                                             | Targeted mobile & stationary OGHIR deployments                               | `ews-14`, `ews-3`, `ews-6`, `ngl-c6`                   | `2021-08 to 2026-09` |
| `"coops-carbonyls"`  | `SAT`   | COOPS Carbonyls  | Carbonyls: 10 parameters (e.g., Formaldehyde `43502`, Acetaldehyde `43503`, Acrolein `45501`)                    | Integrated cartridge                                                         | `chco`, `pvco`                                         | `2025-01 to 2025-12` |
| `"coops-methane"`    | `SAT`   | COOPS Methane    | Methane (`43201`)                                                                                                | Integrated whole-air sample                                                  | `bfco`, `chco`, `mpco`, `pvco`                         | `2025-01 to 2025-12` |
| `"coops-snmocs"`     | `SAT`   | COOPS SNMOCs     | Speciated non-methane organic compounds: 82 parameters (e.g., Methane `43201`, Benzene `45201`, Toluene `45202`) | Speciated hydrocarbon canister                                               | `bfco`, `chco`, `mpco`, `pvco`                         | `2025-01 to 2025-12` |

<!-- END GENERATED: ASSETS_TABLE -->

<!-- prettier-ignore-start -->
!!! tip "Checking Exact Pollutants (`parameter_code`)"
    Measurements use standard 5-digit EPA AQS parameter codes (such as `"85102"` for Antimony, `"42607"` for Hydrogen Cyanide, or `"45201"` for Benzene). To see every parameter code currently published for an asset or site, run `atmd.list_parameters(asset="coatts-metals")` or look up definitions in the [AQDx Parameter Code Table](https://cdphe-atops.github.io/aqdx-documentation/code-lookup-tables/parameter-codes/){ target="_blank" rel="noopener" }.
<!-- prettier-ignore-end -->

---

## Copy-Paste `pandas` Starters

<!-- prettier-ignore-start -->
=== "Pull a Fixed Site"

    ```python
    import atmd_data_tools as atmd

    # Check date coverage and record counts first (instant, no data download)
    print(atmd.search(asset="coatts-metals", monitoring_location="cnco"))

    # Load core measurement columns + quality-control flags into pandas
    df = atmd.query(
        asset="coatts-metals",
        monitoring_location="cnco",
        start_date="2025",
        end_date="2025",
        columns=[*atmd.CORE_COLUMNS, "validity_code", "qualifier_codes"],
    )
    df.head()
    ```

=== "Mobile Lab Drives (CAT & EMU)"

    ```python
    import atmd_data_tools as atmd

    # List published CAT and EMU mobile drives, dates, and spatial bounds
    drives = atmd.search(asset=["cat", "emu"])
    print(
        drives[
            [
                "asset",
                "monitoring_location",
                "min_sample_datetime",
                "record_count",
                "dataset_id",
            ]
        ].head()
    )

    # Check size before loading a mobile window or single drive (dataset_id) into pandas
    plan = atmd.plan(asset="emu", start_date="2026-01", end_date="2026-01")
    print(plan)
    df = atmd.query(plan=plan, columns="core")
    ```

=== "Search a Region (`bbox`)"

    ```python
    import atmd_data_tools as atmd

    # Find all stationary + mobile datasets overlapping a (min_lon, min_lat, max_lon, max_lat) box
    # Common presets:
    #   North Denver / Commerce City: (-105.05, 39.77, -104.88, 39.88)
    #   Weld County O&G Basin:        (-104.92, 40.10, -104.65, 40.35)
    matches = atmd.search(
        bbox=(-105.05, 39.77, -104.88, 39.88),
        start_date="2025-10",
        end_date="2025-12",
    )
    matches[["program", "asset", "monitoring_location", "min_sample_datetime", "record_count"]]
    ```

=== "High-Frequency Shelters (`plan` first)"

    ```python
    import atmd_data_tools as atmd

    # Continuous platforms like mtgoat-adams record millions of rows per month.
    # Always inspect size with plan() and slice by date or stream to disk with export().
    plan = atmd.plan(
        asset="mtgoat-adams",
        monitoring_location="adams",
        start_date="2026-06-01",
        end_date="2026-06-07",
    )
    print(plan)

    df = atmd.query(plan=plan, columns="core")
    ```

=== "See Live Catalog Updates"

    ```python
    import atmd_data_tools as atmd

    # New monthly datasets and backfilled HB21-1189 routes appear automatically
    print("Programs:", atmd.list_programs())
    print("Assets:", atmd.list_assets())
    print("Locations:", atmd.list_locations())
    ```
<!-- prettier-ignore-end -->
