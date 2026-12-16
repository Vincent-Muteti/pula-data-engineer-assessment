# Data Quality Report

Generated: 2026-12-16 22:23:03 UTC

## 1. Overall results

- Records evaluated: 246,091
- Quality rules executed: 9
- Rules with zero failures: 6
- Blocking failures: 0
- Warning failures: 8,222
- Overall status: PASSED

BLOCK failures indicate critical structural or calculation problems that should prevent a trusted analytical load.

WARN failures are retained and reported for investigation.

## 2. Rule results

| Rule | Severity | Failure count | Result |
|---|---|---:|---|
| DQ01 - Required identifiers | BLOCK | 0 | PASS |
| DQ02 - Duplicate business keys | BLOCK | 0 | PASS |
| DQ03 - Invalid crop years | BLOCK | 0 | PASS |
| DQ04 - Invalid crop area | BLOCK | 0 | PASS |
| DQ05 - Negative production | BLOCK | 0 | PASS |
| DQ06 - Missing production | WARN | 3,730 | FAIL |
| DQ07 - Zero production | WARN | 3,523 | FAIL |
| DQ08 - Extreme crop yields | WARN | 969 | FAIL |
| DQ09 - Yield calculation consistency | BLOCK | 0 | PASS |

### DQ01 - Required identifiers

**Severity:** BLOCK

Checks for missing state, district, year, season, or crop identifiers.

**Failure count:** 0

**Sample failed records (maximum 5):**

No failed records.

### DQ02 - Duplicate business keys

**Severity:** BLOCK

Checks uniqueness of state, district, year, season, and crop combinations.

**Failure count:** 0

**Sample failed records (maximum 5):**

No failed records.

### DQ03 - Invalid crop years

**Severity:** BLOCK

Checks that crop years fall within the source period of 1997 to 2015.

**Failure count:** 0

**Sample failed records (maximum 5):**

No failed records.

### DQ04 - Invalid crop area

**Severity:** BLOCK

Checks for missing, zero, or negative crop area.

**Failure count:** 0

**Sample failed records (maximum 5):**

No failed records.

### DQ05 - Negative production

**Severity:** BLOCK

Checks for physically invalid negative production values.

**Failure count:** 0

**Sample failed records (maximum 5):**

No failed records.

### DQ06 - Missing production

**Severity:** WARN

Identifies records with unavailable production values.

**Failure count:** 3,730

**Sample failed records (maximum 5):**

| state_name | district_name | crop_year | season | crop | area_hectares | production_tonnes |
|---|---|---|---|---|---|---|
| ANDAMAN AND NICOBAR ISLANDS | NICOBARS | 2005 | WHOLE YEAR | ARECANUT | 795.67 | NULL |
| ANDAMAN AND NICOBAR ISLANDS | NICOBARS | 2005 | WHOLE YEAR | DRY CHILLIES | 17.0 | NULL |
| ANDHRA PRADESH | ANANTAPUR | 2007 | KHARIF | MOONG(GREEN GRAM) | 1000.0 | NULL |
| ANDHRA PRADESH | ANANTAPUR | 2007 | RABI | HORSE-GRAM | 1000.0 | NULL |
| ANDHRA PRADESH | ANANTAPUR | 2009 | RABI | RAPESEED &MUSTARD | 8.0 | NULL |

### DQ07 - Zero production

**Severity:** WARN

Identifies records reporting zero production.

**Failure count:** 3,523

**Sample failed records (maximum 5):**

| state_name | district_name | crop_year | season | crop | area_hectares | production_tonnes |
|---|---|---|---|---|---|---|
| ANDHRA PRADESH | ANANTAPUR | 2002 | KHARIF | SOYABEAN | 51.0 | 0.0 |
| ANDHRA PRADESH | ANANTAPUR | 2002 | WHOLE YEAR | CUCUMBER | 18.0 | 0.0 |
| ANDHRA PRADESH | ANANTAPUR | 2002 | WHOLE YEAR | OTHER FIBRES | 132.0 | 0.0 |
| ANDHRA PRADESH | ANANTAPUR | 2002 | WHOLE YEAR | OTHER VEGETABLES | 1767.0 | 0.0 |
| ANDHRA PRADESH | ANANTAPUR | 2003 | WHOLE YEAR | CUCUMBER | 51.0 | 0.0 |

### DQ08 - Extreme crop yields

**Severity:** WARN

Flags yields above 1,000 tonnes per hectare for further investigation.

**Failure count:** 969

**Sample failed records (maximum 5):**

| state_name | district_name | crop_year | season | crop | area_hectares | production_tonnes | yield_tonnes_per_hectare |
|---|---|---|---|---|---|---|---|
| ANDAMAN AND NICOBAR ISLANDS | NICOBARS | 2000 | WHOLE YEAR | COCONUT | 18168.0 | 65100000.0 | 3583.223249669749 |
| ANDAMAN AND NICOBAR ISLANDS | NICOBARS | 2001 | WHOLE YEAR | COCONUT | 18190.0 | 64430000.0 | 3542.0560747663553 |
| ANDAMAN AND NICOBAR ISLANDS | NICOBARS | 2002 | WHOLE YEAR | COCONUT | 18240.0 | 67490000.0 | 3700.1096491228072 |
| ANDAMAN AND NICOBAR ISLANDS | NICOBARS | 2003 | WHOLE YEAR | COCONUT | 18284.74 | 68580000.0 | 3750.6685903108273 |
| ANDAMAN AND NICOBAR ISLANDS | NICOBARS | 2004 | WHOLE YEAR | COCONUT | 18394.7 | 52380000.0 | 2847.5593513348954 |

### DQ09 - Yield calculation consistency

**Severity:** BLOCK

Checks whether stored yields agree with production divided by area.

**Failure count:** 0

**Sample failed records (maximum 5):**

No failed records.

## 3. Three issues most likely to distort insurance yield analysis

### 1. Missing production values

The exploratory analysis identified 3,730 records with missing production. These records cannot produce valid yield values. Excluding them without monitoring their distribution could bias historical yield estimates, particularly in states and districts with high missingness.

**Treatment:** Retain the original records, represent missing production as NULL, flag them, and exclude them from yield calculations until validated.

### 2. Extreme reported crop yields

The exploratory analysis identified 969 records with yields above 1,000 tonnes per hectare. Such values can distort averages, historical loss estimates, and insurance pricing if accepted without validation.

**Treatment:** Retain and flag the records, investigate their underlying area and production values, and exclude unverified extreme yields from trusted analytical summaries.

### 3. Zero production values

The exploratory analysis identified 3,523 records reporting zero production. These may represent genuine crop failure, reporting gaps, or other data issues. Treating all of them as ordinary observations without investigation could distort yield distributions and risk estimates.

**Treatment:** Retain and flag zero-production records. Do not automatically replace them with missing values. Investigate their context and perform sensitivity analysis.

## 4. Quality handling principles

- Preserve source records rather than silently deleting them.
- Block records that violate critical structural or calculation rules.
- Retain warning-level records with explicit quality flags.
- Do not impute missing production without supporting evidence.
- Investigate extreme values before using them in insurance models.
