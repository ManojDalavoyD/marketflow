# MarketFlow — Synthesised Data Snapshots (Dual RDS)

This document captures the exact structure and representative snapshots of MarketFlow's synthesised datasets across both isolated PostgreSQL 16 RDS instances (`DATABASE_URL` and `ACXIOM_DATABASE_URL`).

---

## 1. Company / LBG RDS (`DATABASE_URL`)

### 1.1 `partners` & `partner_layouts` (10 Active US Banks)
| ID | Code | Partner Name | S3 Landing Prefix | Schedule Cron |
|---|---|---|---|---|
| `6` | `JPMORGAN` | JPMorgan Chase & Co. | `partners/jpmorgan/inbox/` | `0 6 * * 1` |
| `7` | `BOFA` | Bank of America | `partners/bofa/inbox/` | `0 7 * * 2` |
| `8` | `WELLSFARGO` | Wells Fargo & Company | `partners/wellsfargo/inbox/` | `0 8 * * 3` |
| `9` | `CITIBANK` | Citibank N.A. | `partners/citibank/inbox/` | `0 9 * * 4` |
| `10` | `USBANK` | U.S. Bank National Association | `partners/usbank/inbox/` | `0 10 * * 5` |
| `11` | `CAPITALONE` | Capital One Financial | `partners/capitalone/inbox/` | `0 11 * * 1` |
| `12` | `PNC` | PNC Financial Services | `partners/pnc/inbox/` | `0 12 * * 2` |
| `13` | `TRUIST` | Truist Financial Corp. | `partners/truist/inbox/` | `0 13 * * 3` |
| `14` | `TDBANK` | TD Bank N.A. | `partners/tdbank/inbox/` | `0 14 * * 4` |
| `15` | `ALLY` | Ally Financial Inc. | `partners/ally/inbox/` | `0 15 * * 5` |

### 1.2 `users` (14 RBAC Accounts — Password: `StrongPass123!`)
| ID | Email | Role | Active | Assigned Banks (`partner_ids`) |
|---|---|---|---|---|
| `1` | `admin@lbg.com` | `Admin` | `True` | `ALL (Global)` |
| `2` | `ops@lbg.com` | `Data Operations` | `True` | `ALL (Global)` |
| `13` | `ops.lead@lbg.com` | `Data Operations` | `True` | `ALL (Global)` |
| `3` | `analyst@lbg.com` | `Analyst` | `True` | `JPMORGAN`, `BOFA` |
| `6` | `analyst.jpm@lbg.com` | `Analyst` | `True` | `JPMORGAN` |
| `7` | `analyst.bofa@lbg.com` | `Analyst` | `True` | `BOFA` |
| `8` | `analyst.west@lbg.com` | `Analyst` | `True` | `WELLSFARGO`, `CITIBANK` |
| `9` | `analyst.midwest@lbg.com` | `Analyst` | `True` | `USBANK`, `CAPITALONE`, `PNC` |
| `10` | `analyst.east@lbg.com` | `Analyst` | `True` | `TRUIST`, `TDBANK`, `ALLY` |
| `14` | `pending.analyst@lbg.com` | `Analyst` | `False` | `CAPITALONE` |
| `4` | `readonly@lbg.com` | `Read-only` | `True` | `JPMORGAN` |
| `11` | `readonly.jpm@lbg.com` | `Read-only` | `True` | `JPMORGAN`, `BOFA` |
| `12` | `readonly.all@lbg.com` | `Read-only` | `True` | All 10 Banks |

### 1.3 `crm_customer_feed` (**850+ rows**)
| list_type | product_code | std_first_name | std_last_name | std_address_line_1 | zip5 | reason_detail |
|---|---|---|---|---|---|---|
| `EXISTING_CUSTOMER` | `TERM_LIFE` | `ELENA` | `REYES` | `4200 SUNSET BLVD STE 300` | `90028` | `LBG CRM Active Policy #TL-90812` |
| `PRIOR_RESPONDER` | `TERM_LIFE` | `ROBERT` | `MILLER` | `200 WOODWARD AVE` | `48226` | `LBG CRM Quote Response (45 days)` |
| `EXISTING_CUSTOMER` | `AUTO_INSURANCE` | `OLIVIA` | `HARRIS` | `789 PINE RD` | `75201` | `BOFA AUTO_INSURANCE Customer #20001` |
| `PRIOR_RESPONDER` | `HOME_INSURANCE` | `ETHAN` | `CLARK` | `789 PINE RD` | `28202` | `WELLSFARGO HOME_INSURANCE Customer #30150` |

### 1.4 `state_product_exclusions`
| product_code | excluded_state | reason |
|---|---|---|
| `TERM_LIFE` | `NY` | Product not filed with NY Department of Financial Services |
| `AUTO_INSURANCE` | `MA` | Massachusetts state auto underwriting restriction |
| `AUTO_INSURANCE` | `MI` | Michigan no-fault statutory exclusion |
| `WHOLE_LIFE` | `CA` | California life illustration filing pending |
| `HOME_INSURANCE` | `FL` | Florida coastal windstorm moratorium |
| `HOME_INSURANCE` | `LA` | Louisiana coastal underwriting freeze |

---

## 2. Acxiom Vendor RDS (`ACXIOM_DATABASE_URL`)

### 2.1 `acxiom_suppression_feed` (**970+ rows**)
| list_type | std_first_name | std_last_name | std_address_line_1 | zip5 | reason_detail |
|---|---|---|---|---|---|
| `DO_NOT_MAIL` | `JANE` | `DOE` | `99 ELM ST` | `60601` | `Acxiom DMA Opt-Out Registry` |
| `DECEASED` | `ARTHUR` | `PENDLETON` | `1600 PENNSYLVANIA AVE NW` | `20500` | `Acxiom SSA Death Master File` |
| `DO_NOT_MAIL` | `MARCUS` | `BENNETT` | `123 N MAIN ST APT 4B` | `78701` | `Acxiom DMA Opt-Out` |

### 2.2 `address_reference` (USPS Pub 28 CASS/DPV — **310+ rows across 50 states + DC**)
| std_address_line_1 | std_city | std_state | zip5 | zip4 | is_multi_unit | valid_units |
|---|---|---|---|---|---|---|
| `123 N MAIN ST APT 4B` | `SPRINGFIELD` | `IL` | `62701` | `1001` | `True` | `["APT 4B", "APT 4A"]` |
| `789 PINE RD` | `AUSTIN` | `TX` | `78701` | `3228` | `False` | `[]` |
| `1450 LAKE SHORE DR APT 12C` | `CHICAGO` | `IL` | `60611` | `4412` | `True` | `["APT 12C", "APT 12D"]` |
| `4200 SUNSET BLVD STE 300` | `LOS ANGELES` | `CA` | `90028` | `5501` | `True` | `["STE 300", "STE 310"]` |

### 2.3 `movers_reference` (NCOALink — **155+ rows**)
| std_first_name | std_last_name | old_std_address | old_zip5 | new_address_line_1 | new_city | new_state | new_zip5 |
|---|---|---|---|---|---|---|---|
| `MARY` | `JONES` | `789 PINE RD` | `60601` | `1450 LAKE SHORE DR APT 12C` | `CHICAGO` | `IL` | `60611` |
| `ROBERT` | `MILLER` | `100 PUBLIC SQ` | `44113` | `200 WOODWARD AVE` | `DETROIT` | `MI` | `48226` |
| `DAVID` | `WILSON` | `500 BROADWAY` | `10012` | `600 CONGRESS AVE` | `AUSTIN` | `TX` | `78701` |

*(For the complete USPS Pub 28 expanded reference dataset catalog, see [US_REFERENCE_DATASETS.md](US_REFERENCE_DATASETS.md).)*
