# US Reference & Vendor Compliance Datasets (USPS Publication 28 & Acxiom)

This document lists the **US-standard reference datasets** used across MarketFlow's isolated **Acxiom Vendor RDS** (`address_reference`, `movers_reference`, `acxiom_suppression_feed`), generated deterministically by `backend/scripts/seed_cass_ncoa_acxiom_100plus.py`.

- **CASS / DPV (`address_reference`):** 150 rows across all 50 US states + DC (USPS Pub 28 uppercase street suffixes, 5-digit ZIP + 4-digit ZIP+4, multi-unit DPV flags)
- **NCOALink (`movers_reference`):** 120 rows (18/48-month forwarding windows with standardized old -> new USPS addresses)
- **Acxiom Global Compliance (`acxiom_suppression_feed`):** 120 rows (60 `DO_NOT_MAIL` DMA opt-outs + 60 `DECEASED` SSA Death Master records)

---

## 1. CASS / DPV Address Reference (`address_reference` — 150 Rows)

| # | `std_address_line_1` | `std_city` | `std_state` | `zip5` | `zip4` | `is_multi_unit` | `valid_units` |
|---|---|---|---|---|---|---|---|
| 1 | `100 N MICHIGAN AVE STE 400` | `BIRMINGHAM` | `AL` | `35203` | `2001` | `True` | `STE 400, STE 410` |
| 2 | `117 PARK AVE` | `ANCHORAGE` | `AK` | `99501` | `1102` | `False` | `—` |
| 3 | `134 S TRYON ST APT 2B` | `PHOENIX` | `AZ` | `85004` | `2203` | `True` | `APT 2B, APT 2C` |
| 4 | `151 CALIFORNIA ST` | `LITTLE ROCK` | `AR` | `72201` | `3304` | `False` | `—` |
| 5 | `168 CONGRESS AVE` | `LOS ANGELES` | `CA` | `90028` | `5501` | `False` | `—` |
| 6 | `185 LOUISIANA ST STE 1200` | `SAN FRANCISCO` | `CA` | `94105` | `4102` | `True` | `STE 1200, STE 1210` |
| 7 | `202 MAIN ST` | `DENVER` | `CO` | `80202` | `1905` | `False` | `—` |
| 8 | `219 PEACHTREE ST NE` | `HARTFORD` | `CT` | `06103` | `2106` | `False` | `—` |
| 9 | `236 LAKE SHORE DR APT 12C` | `WILMINGTON` | `DE` | `19801` | `3007` | `True` | `APT 12C, APT 12D` |
| 10 | `253 MARKET ST` | `WASHINGTON` | `DC` | `20500` | `0003` | `False` | `—` |
| 11 | `270 ROSS AVE` | `MIAMI` | `FL` | `33131` | `3310` | `False` | `—` |
| 12 | `287 SUNSET BLVD STE 300` | `ORLANDO` | `FL` | `32801` | `1408` | `True` | `STE 300, STE 310` |
| 13 | `304 N MICHIGAN AVE STE 400` | `ATLANTA` | `GA` | `30303` | `1802` | `True` | `STE 400, STE 410` |
| 14 | `321 PARK AVE` | `HONOLULU` | `HI` | `96813` | `2509` | `False` | `—` |
| 15 | `338 S TRYON ST APT 2B` | `BOISE` | `ID` | `83702` | `3610` | `True` | `APT 2B, APT 2C` |
| 16 | `355 CALIFORNIA ST` | `CHICAGO` | `IL` | `60601` | `2204` | `False` | `—` |
| 17 | `372 CONGRESS AVE` | `CHICAGO` | `IL` | `60611` | `4412` | `False` | `—` |
| 18 | `389 LOUISIANA ST STE 1200` | `INDIANAPOLIS` | `IN` | `46204` | `1711` | `True` | `STE 1200, STE 1210` |
| 19 | `406 MAIN ST` | `DES MOINES` | `IA` | `50309` | `2812` | `False` | `—` |
| 20 | `423 PEACHTREE ST NE` | `WICHITA` | `KS` | `67202` | `3913` | `False` | `—` |
| 21 | `440 LAKE SHORE DR APT 12C` | `LOUISVILLE` | `KY` | `40202` | `4114` | `True` | `APT 12C, APT 12D` |
| 22 | `457 MARKET ST` | `NEW ORLEANS` | `LA` | `70112` | `5215` | `False` | `—` |
| 23 | `474 ROSS AVE` | `PORTLAND` | `ME` | `04101` | `6316` | `False` | `—` |
| 24 | `491 SUNSET BLVD STE 300` | `BALTIMORE` | `MD` | `21201` | `7417` | `True` | `STE 300, STE 310` |
| 25 | `508 N MICHIGAN AVE STE 400` | `BOSTON` | `MA` | `02108` | `8518` | `True` | `STE 400, STE 410` |
| 26 | `525 PARK AVE` | `DETROIT` | `MI` | `48226` | `3402` | `False` | `—` |
| 27 | `542 S TRYON ST APT 2B` | `MINNEAPOLIS` | `MN` | `55401` | `9619` | `True` | `APT 2B, APT 2C` |
| 28 | `559 CALIFORNIA ST` | `JACKSON` | `MS` | `39201` | `1020` | `False` | `—` |
| 29 | `576 CONGRESS AVE` | `ST LOUIS` | `MO` | `63101` | `2121` | `False` | `—` |
| 30 | `593 LOUISIANA ST STE 1200` | `BILLINGS` | `MT` | `59101` | `3222` | `True` | `STE 1200, STE 1210` |
| 31 | `610 MAIN ST` | `OMAHA` | `NE` | `68102` | `4323` | `False` | `—` |
| 32 | `627 PEACHTREE ST NE` | `LAS VEGAS` | `NV` | `89101` | `5424` | `False` | `—` |
| 33 | `644 LAKE SHORE DR APT 12C` | `MANCHESTER` | `NH` | `03101` | `6525` | `True` | `APT 12C, APT 12D` |
| 34 | `661 MARKET ST` | `NEWARK` | `NJ` | `07102` | `7626` | `False` | `—` |
| 35 | `678 ROSS AVE` | `ALBUQUERQUE` | `NM` | `87102` | `8727` | `False` | `—` |
| 36 | `695 SUNSET BLVD STE 300` | `NEW YORK` | `NY` | `10012` | `3301` | `True` | `STE 300, STE 310` |
| 37 | `712 N MICHIGAN AVE STE 400` | `CHARLOTTE` | `NC` | `28202` | `1929` | `True` | `STE 400, STE 410` |
| 38 | `729 PARK AVE` | `FARGO` | `ND` | `58102` | `2030` | `False` | `—` |
| 39 | `746 S TRYON ST APT 2B` | `COLUMBUS` | `OH` | `43215` | `3131` | `True` | `APT 2B, APT 2C` |
| 40 | `763 CALIFORNIA ST` | `OKLAHOMA CITY` | `OK` | `73102` | `4232` | `False` | `—` |
| 41 | `780 CONGRESS AVE` | `PORTLAND` | `OR` | `97204` | `5333` | `False` | `—` |
| 42 | `797 LOUISIANA ST STE 1200` | `PHILADELPHIA` | `PA` | `19102` | `2100` | `True` | `STE 1200, STE 1210` |
| 43 | `814 MAIN ST` | `PROVIDENCE` | `RI` | `02903` | `6434` | `False` | `—` |
| 44 | `831 PEACHTREE ST NE` | `COLUMBIA` | `SC` | `29201` | `7535` | `False` | `—` |
| 45 | `848 LAKE SHORE DR APT 12C` | `SIOUX FALLS` | `SD` | `57104` | `8636` | `True` | `APT 12C, APT 12D` |
| 46 | `865 MARKET ST` | `NASHVILLE` | `TN` | `37219` | `9737` | `False` | `—` |
| 47 | `882 ROSS AVE` | `AUSTIN` | `TX` | `78701` | `3228` | `False` | `—` |
| 48 | `899 SUNSET BLVD STE 300` | `DALLAS` | `TX` | `75201` | `1838` | `True` | `STE 300, STE 310` |
| 49 | `916 N MICHIGAN AVE STE 400` | `SALT LAKE CITY` | `UT` | `84111` | `2939` | `True` | `STE 400, STE 410` |
| 50 | `933 PARK AVE` | `BURLINGTON` | `VT` | `05401` | `3040` | `False` | `—` |
| 51 | `950 S TRYON ST APT 2B` | `RICHMOND` | `VA` | `23219` | `4141` | `True` | `APT 2B, APT 2C` |
| 52 | `967 CALIFORNIA ST` | `SEATTLE` | `WA` | `98101` | `1604` | `False` | `—` |
| 53 | `984 CONGRESS AVE` | `CHARLESTON` | `WV` | `25301` | `5242` | `False` | `—` |
| 54 | `1001 LOUISIANA ST STE 1200` | `MILWAUKEE` | `WI` | `53202` | `6343` | `True` | `STE 1200, STE 1210` |
| 55 | `1018 MAIN ST` | `CHEYENNE` | `WY` | `82001` | `7444` | `False` | `—` |
| 56 | `1035 PEACHTREE ST NE` | `BIRMINGHAM` | `AL` | `35203` | `2001` | `False` | `—` |
| 57 | `1052 LAKE SHORE DR APT 12C` | `ANCHORAGE` | `AK` | `99501` | `1102` | `True` | `APT 12C, APT 12D` |
| 58 | `1069 MARKET ST` | `PHOENIX` | `AZ` | `85004` | `2203` | `False` | `—` |
| 59 | `1086 ROSS AVE` | `LITTLE ROCK` | `AR` | `72201` | `3304` | `False` | `—` |
| 60 | `1103 SUNSET BLVD STE 300` | `LOS ANGELES` | `CA` | `90028` | `5501` | `True` | `STE 300, STE 310` |
| 61 | `1120 N MICHIGAN AVE STE 400` | `SAN FRANCISCO` | `CA` | `94105` | `4102` | `True` | `STE 400, STE 410` |
| 62 | `1137 PARK AVE` | `DENVER` | `CO` | `80202` | `1905` | `False` | `—` |
| 63 | `1154 S TRYON ST APT 2B` | `HARTFORD` | `CT` | `06103` | `2106` | `True` | `APT 2B, APT 2C` |
| 64 | `1171 CALIFORNIA ST` | `WILMINGTON` | `DE` | `19801` | `3007` | `False` | `—` |
| 65 | `1188 CONGRESS AVE` | `WASHINGTON` | `DC` | `20500` | `0003` | `False` | `—` |
| 66 | `1205 LOUISIANA ST STE 1200` | `MIAMI` | `FL` | `33131` | `3310` | `True` | `STE 1200, STE 1210` |
| 67 | `1222 MAIN ST` | `ORLANDO` | `FL` | `32801` | `1408` | `False` | `—` |
| 68 | `1239 PEACHTREE ST NE` | `ATLANTA` | `GA` | `30303` | `1802` | `False` | `—` |
| 69 | `1256 LAKE SHORE DR APT 12C` | `HONOLULU` | `HI` | `96813` | `2509` | `True` | `APT 12C, APT 12D` |
| 70 | `1273 MARKET ST` | `BOISE` | `ID` | `83702` | `3610` | `False` | `—` |
| 71 | `1290 ROSS AVE` | `CHICAGO` | `IL` | `60601` | `2204` | `False` | `—` |
| 72 | `1307 SUNSET BLVD STE 300` | `CHICAGO` | `IL` | `60611` | `4412` | `True` | `STE 300, STE 310` |
| 73 | `1324 N MICHIGAN AVE STE 400` | `INDIANAPOLIS` | `IN` | `46204` | `1711` | `True` | `STE 400, STE 410` |
| 74 | `1341 PARK AVE` | `DES MOINES` | `IA` | `50309` | `2812` | `False` | `—` |
| 75 | `1358 S TRYON ST APT 2B` | `WICHITA` | `KS` | `67202` | `3913` | `True` | `APT 2B, APT 2C` |
| 76 | `1375 CALIFORNIA ST` | `LOUISVILLE` | `KY` | `40202` | `4114` | `False` | `—` |
| 77 | `1392 CONGRESS AVE` | `NEW ORLEANS` | `LA` | `70112` | `5215` | `False` | `—` |
| 78 | `1409 LOUISIANA ST STE 1200` | `PORTLAND` | `ME` | `04101` | `6316` | `True` | `STE 1200, STE 1210` |
| 79 | `1426 MAIN ST` | `BALTIMORE` | `MD` | `21201` | `7417` | `False` | `—` |
| 80 | `1443 PEACHTREE ST NE` | `BOSTON` | `MA` | `02108` | `8518` | `False` | `—` |
| 81 | `1460 LAKE SHORE DR APT 12C` | `DETROIT` | `MI` | `48226` | `3402` | `True` | `APT 12C, APT 12D` |
| 82 | `1477 MARKET ST` | `MINNEAPOLIS` | `MN` | `55401` | `9619` | `False` | `—` |
| 83 | `1494 ROSS AVE` | `JACKSON` | `MS` | `39201` | `1020` | `False` | `—` |
| 84 | `1511 SUNSET BLVD STE 300` | `ST LOUIS` | `MO` | `63101` | `2121` | `True` | `STE 300, STE 310` |
| 85 | `1528 N MICHIGAN AVE STE 400` | `BILLINGS` | `MT` | `59101` | `3222` | `True` | `STE 400, STE 410` |
| 86 | `1545 PARK AVE` | `OMAHA` | `NE` | `68102` | `4323` | `False` | `—` |
| 87 | `1562 S TRYON ST APT 2B` | `LAS VEGAS` | `NV` | `89101` | `5424` | `True` | `APT 2B, APT 2C` |
| 88 | `1579 CALIFORNIA ST` | `MANCHESTER` | `NH` | `03101` | `6525` | `False` | `—` |
| 89 | `1596 CONGRESS AVE` | `NEWARK` | `NJ` | `07102` | `7626` | `False` | `—` |
| 90 | `1613 LOUISIANA ST STE 1200` | `ALBUQUERQUE` | `NM` | `87102` | `8727` | `True` | `STE 1200, STE 1210` |
| 91 | `1630 MAIN ST` | `NEW YORK` | `NY` | `10012` | `3301` | `False` | `—` |
| 92 | `1647 PEACHTREE ST NE` | `CHARLOTTE` | `NC` | `28202` | `1929` | `False` | `—` |
| 93 | `1664 LAKE SHORE DR APT 12C` | `FARGO` | `ND` | `58102` | `2030` | `True` | `APT 12C, APT 12D` |
| 94 | `1681 MARKET ST` | `COLUMBUS` | `OH` | `43215` | `3131` | `False` | `—` |
| 95 | `1698 ROSS AVE` | `OKLAHOMA CITY` | `OK` | `73102` | `4232` | `False` | `—` |
| 96 | `1715 SUNSET BLVD STE 300` | `PORTLAND` | `OR` | `97204` | `5333` | `True` | `STE 300, STE 310` |
| 97 | `1732 N MICHIGAN AVE STE 400` | `PHILADELPHIA` | `PA` | `19102` | `2100` | `True` | `STE 400, STE 410` |
| 98 | `1749 PARK AVE` | `PROVIDENCE` | `RI` | `02903` | `6434` | `False` | `—` |
| 99 | `1766 S TRYON ST APT 2B` | `COLUMBIA` | `SC` | `29201` | `7535` | `True` | `APT 2B, APT 2C` |
| 100 | `1783 CALIFORNIA ST` | `SIOUX FALLS` | `SD` | `57104` | `8636` | `False` | `—` |
| 101 | `1800 CONGRESS AVE` | `NASHVILLE` | `TN` | `37219` | `9737` | `False` | `—` |
| 102 | `1817 LOUISIANA ST STE 1200` | `AUSTIN` | `TX` | `78701` | `3228` | `True` | `STE 1200, STE 1210` |
| 103 | `1834 MAIN ST` | `DALLAS` | `TX` | `75201` | `1838` | `False` | `—` |
| 104 | `1851 PEACHTREE ST NE` | `SALT LAKE CITY` | `UT` | `84111` | `2939` | `False` | `—` |
| 105 | `1868 LAKE SHORE DR APT 12C` | `BURLINGTON` | `VT` | `05401` | `3040` | `True` | `APT 12C, APT 12D` |
| 106 | `1885 MARKET ST` | `RICHMOND` | `VA` | `23219` | `4141` | `False` | `—` |
| 107 | `1902 ROSS AVE` | `SEATTLE` | `WA` | `98101` | `1604` | `False` | `—` |
| 108 | `1919 SUNSET BLVD STE 300` | `CHARLESTON` | `WV` | `25301` | `5242` | `True` | `STE 300, STE 310` |
| 109 | `1936 N MICHIGAN AVE STE 400` | `MILWAUKEE` | `WI` | `53202` | `6343` | `True` | `STE 400, STE 410` |
| 110 | `1953 PARK AVE` | `CHEYENNE` | `WY` | `82001` | `7444` | `False` | `—` |
| 111 | `1970 S TRYON ST APT 2B` | `BIRMINGHAM` | `AL` | `35203` | `2001` | `True` | `APT 2B, APT 2C` |
| 112 | `1987 CALIFORNIA ST` | `ANCHORAGE` | `AK` | `99501` | `1102` | `False` | `—` |
| 113 | `2004 CONGRESS AVE` | `PHOENIX` | `AZ` | `85004` | `2203` | `False` | `—` |
| 114 | `2021 LOUISIANA ST STE 1200` | `LITTLE ROCK` | `AR` | `72201` | `3304` | `True` | `STE 1200, STE 1210` |
| 115 | `2038 MAIN ST` | `LOS ANGELES` | `CA` | `90028` | `5501` | `False` | `—` |
| 116 | `2055 PEACHTREE ST NE` | `SAN FRANCISCO` | `CA` | `94105` | `4102` | `False` | `—` |
| 117 | `2072 LAKE SHORE DR APT 12C` | `DENVER` | `CO` | `80202` | `1905` | `True` | `APT 12C, APT 12D` |
| 118 | `2089 MARKET ST` | `HARTFORD` | `CT` | `06103` | `2106` | `False` | `—` |
| 119 | `2106 ROSS AVE` | `WILMINGTON` | `DE` | `19801` | `3007` | `False` | `—` |
| 120 | `2123 SUNSET BLVD STE 300` | `WASHINGTON` | `DC` | `20500` | `0003` | `True` | `STE 300, STE 310` |
| 121 | `2140 N MICHIGAN AVE STE 400` | `MIAMI` | `FL` | `33131` | `3310` | `True` | `STE 400, STE 410` |
| 122 | `2157 PARK AVE` | `ORLANDO` | `FL` | `32801` | `1408` | `False` | `—` |
| 123 | `2174 S TRYON ST APT 2B` | `ATLANTA` | `GA` | `30303` | `1802` | `True` | `APT 2B, APT 2C` |
| 124 | `2191 CALIFORNIA ST` | `HONOLULU` | `HI` | `96813` | `2509` | `False` | `—` |
| 125 | `2208 CONGRESS AVE` | `BOISE` | `ID` | `83702` | `3610` | `False` | `—` |
| 126 | `2225 LOUISIANA ST STE 1200` | `CHICAGO` | `IL` | `60601` | `2204` | `True` | `STE 1200, STE 1210` |
| 127 | `2242 MAIN ST` | `CHICAGO` | `IL` | `60611` | `4412` | `False` | `—` |
| 128 | `2259 PEACHTREE ST NE` | `INDIANAPOLIS` | `IN` | `46204` | `1711` | `False` | `—` |
| 129 | `2276 LAKE SHORE DR APT 12C` | `DES MOINES` | `IA` | `50309` | `2812` | `True` | `APT 12C, APT 12D` |
| 130 | `2293 MARKET ST` | `WICHITA` | `KS` | `67202` | `3913` | `False` | `—` |
| 131 | `2310 ROSS AVE` | `LOUISVILLE` | `KY` | `40202` | `4114` | `False` | `—` |
| 132 | `2327 SUNSET BLVD STE 300` | `NEW ORLEANS` | `LA` | `70112` | `5215` | `True` | `STE 300, STE 310` |
| 133 | `2344 N MICHIGAN AVE STE 400` | `PORTLAND` | `ME` | `04101` | `6316` | `True` | `STE 400, STE 410` |
| 134 | `2361 PARK AVE` | `BALTIMORE` | `MD` | `21201` | `7417` | `False` | `—` |
| 135 | `2378 S TRYON ST APT 2B` | `BOSTON` | `MA` | `02108` | `8518` | `True` | `APT 2B, APT 2C` |
| 136 | `2395 CALIFORNIA ST` | `DETROIT` | `MI` | `48226` | `3402` | `False` | `—` |
| 137 | `2412 CONGRESS AVE` | `MINNEAPOLIS` | `MN` | `55401` | `9619` | `False` | `—` |
| 138 | `2429 LOUISIANA ST STE 1200` | `JACKSON` | `MS` | `39201` | `1020` | `True` | `STE 1200, STE 1210` |
| 139 | `2446 MAIN ST` | `ST LOUIS` | `MO` | `63101` | `2121` | `False` | `—` |
| 140 | `2463 PEACHTREE ST NE` | `BILLINGS` | `MT` | `59101` | `3222` | `False` | `—` |
| 141 | `2480 LAKE SHORE DR APT 12C` | `OMAHA` | `NE` | `68102` | `4323` | `True` | `APT 12C, APT 12D` |
| 142 | `2497 MARKET ST` | `LAS VEGAS` | `NV` | `89101` | `5424` | `False` | `—` |
| 143 | `2514 ROSS AVE` | `MANCHESTER` | `NH` | `03101` | `6525` | `False` | `—` |
| 144 | `2531 SUNSET BLVD STE 300` | `NEWARK` | `NJ` | `07102` | `7626` | `True` | `STE 300, STE 310` |
| 145 | `2548 N MICHIGAN AVE STE 400` | `ALBUQUERQUE` | `NM` | `87102` | `8727` | `True` | `STE 400, STE 410` |
| 146 | `2565 PARK AVE` | `NEW YORK` | `NY` | `10012` | `3301` | `False` | `—` |
| 147 | `2582 S TRYON ST APT 2B` | `CHARLOTTE` | `NC` | `28202` | `1929` | `True` | `APT 2B, APT 2C` |
| 148 | `2599 CALIFORNIA ST` | `FARGO` | `ND` | `58102` | `2030` | `False` | `—` |
| 149 | `2616 CONGRESS AVE` | `COLUMBUS` | `OH` | `43215` | `3131` | `False` | `—` |
| 150 | `2633 LOUISIANA ST STE 1200` | `OKLAHOMA CITY` | `OK` | `73102` | `4232` | `True` | `STE 1200, STE 1210` |

---

## 2. NCOALink Movers Reference (`movers_reference` — 120 Rows)

| # | `std_first_name` | `std_last_name` | `old_std_address` | `old_zip5` | `new_address_line_1` | `new_city` | `new_state` | `new_zip5` | `new_zip4` | `move_date` |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `TIMOTHY` | `GARCIA` | `100 N MICHIGAN AVE STE 400` | `35203` | `253 MARKET ST` | `WASHINGTON` | `DC` | `20500` | `0003` | `2026-11-01` |
| 2 | `KELLY` | `MORALES` | `117 PARK AVE` | `99501` | `270 ROSS AVE` | `MIAMI` | `FL` | `33131` | `3310` | `2026-10-21` |
| 3 | `ROBERT` | `NICHOLSON` | `134 S TRYON ST APT 2B` | `85004` | `287 SUNSET BLVD STE 300` | `ORLANDO` | `FL` | `32801` | `1408` | `2026-10-10` |
| 4 | `JASON` | `MORRISON` | `151 CALIFORNIA ST` | `72201` | `304 N MICHIGAN AVE STE 400` | `ATLANTA` | `GA` | `30303` | `1802` | `2026-09-29` |
| 5 | `JAMIE` | `LEWIS` | `168 CONGRESS AVE` | `90028` | `321 PARK AVE` | `HONOLULU` | `HI` | `96813` | `2509` | `2026-09-18` |
| 6 | `JILL` | `MORGAN` | `185 LOUISIANA ST STE 1200` | `94105` | `338 S TRYON ST APT 2B` | `BOISE` | `ID` | `83702` | `3610` | `2026-09-07` |
| 7 | `SHELBY` | `SIMPSON` | `202 MAIN ST` | `80202` | `355 CALIFORNIA ST` | `CHICAGO` | `IL` | `60601` | `2204` | `2026-08-27` |
| 8 | `DOUGLAS` | `DELGADO` | `219 PEACHTREE ST NE` | `06103` | `372 CONGRESS AVE` | `CHICAGO` | `IL` | `60611` | `4412` | `2026-08-16` |
| 9 | `MICHELLE` | `JONES` | `236 LAKE SHORE DR APT 12C` | `19801` | `389 LOUISIANA ST STE 1200` | `INDIANAPOLIS` | `IN` | `46204` | `1711` | `2026-08-05` |
| 10 | `JOSEPH` | `COBB` | `253 MARKET ST` | `20500` | `406 MAIN ST` | `DES MOINES` | `IA` | `50309` | `2812` | `2026-07-25` |
| 11 | `LINDSEY` | `WILLIAMS` | `270 ROSS AVE` | `33131` | `423 PEACHTREE ST NE` | `WICHITA` | `KS` | `67202` | `3913` | `2026-07-14` |
| 12 | `JORGE` | `SHEPHERD` | `287 SUNSET BLVD STE 300` | `32801` | `440 LAKE SHORE DR APT 12C` | `LOUISVILLE` | `KY` | `40202` | `4114` | `2026-07-03` |
| 13 | `JESSICA` | `PUGH` | `304 N MICHIGAN AVE STE 400` | `30303` | `457 MARKET ST` | `NEW ORLEANS` | `LA` | `70112` | `5215` | `2026-06-22` |
| 14 | `DONALD` | `FOWLER` | `321 PARK AVE` | `96813` | `474 ROSS AVE` | `PORTLAND` | `ME` | `04101` | `6316` | `2026-06-11` |
| 15 | `FERNANDO` | `FREEMAN` | `338 S TRYON ST APT 2B` | `83702` | `491 SUNSET BLVD STE 300` | `BALTIMORE` | `MD` | `21201` | `7417` | `2026-05-31` |
| 16 | `THOMAS` | `PAUL` | `355 CALIFORNIA ST` | `60601` | `508 N MICHIGAN AVE STE 400` | `BOSTON` | `MA` | `02108` | `8518` | `2026-05-20` |
| 17 | `SAMUEL` | `BARTLETT` | `372 CONGRESS AVE` | `60611` | `525 PARK AVE` | `DETROIT` | `MI` | `48226` | `3402` | `2026-05-09` |
| 18 | `JASON` | `COOK` | `389 LOUISIANA ST STE 1200` | `46204` | `542 S TRYON ST APT 2B` | `MINNEAPOLIS` | `MN` | `55401` | `9619` | `2026-04-28` |
| 19 | `CRYSTAL` | `MORENO` | `406 MAIN ST` | `50309` | `559 CALIFORNIA ST` | `JACKSON` | `MS` | `39201` | `1020` | `2026-04-17` |
| 20 | `LINDA` | `DELEON` | `423 PEACHTREE ST NE` | `67202` | `576 CONGRESS AVE` | `ST LOUIS` | `MO` | `63101` | `2121` | `2026-04-06` |
| 21 | `JOHN` | `PHAM` | `440 LAKE SHORE DR APT 12C` | `40202` | `593 LOUISIANA ST STE 1200` | `BILLINGS` | `MT` | `59101` | `3222` | `2026-03-26` |
| 22 | `TIMOTHY` | `WEISS` | `457 MARKET ST` | `70112` | `610 MAIN ST` | `OMAHA` | `NE` | `68102` | `4323` | `2026-03-15` |
| 23 | `CHRISTOPHER` | `GOMEZ` | `474 ROSS AVE` | `04101` | `627 PEACHTREE ST NE` | `LAS VEGAS` | `NV` | `89101` | `5424` | `2026-03-04` |
| 24 | `ALAN` | `FRYE` | `491 SUNSET BLVD STE 300` | `21201` | `644 LAKE SHORE DR APT 12C` | `MANCHESTER` | `NH` | `03101` | `6525` | `2026-02-21` |
| 25 | `CHRISTINE` | `CONNER` | `508 N MICHIGAN AVE STE 400` | `02108` | `661 MARKET ST` | `NEWARK` | `NJ` | `07102` | `7626` | `2026-02-10` |
| 26 | `RANDY` | `MORGAN` | `525 PARK AVE` | `48226` | `678 ROSS AVE` | `ALBUQUERQUE` | `NM` | `87102` | `8727` | `2026-01-30` |
| 27 | `ROBERT` | `ALVARADO` | `542 S TRYON ST APT 2B` | `55401` | `695 SUNSET BLVD STE 300` | `NEW YORK` | `NY` | `10012` | `3301` | `2026-01-19` |
| 28 | `SHAUN` | `WOLF` | `559 CALIFORNIA ST` | `39201` | `712 N MICHIGAN AVE STE 400` | `CHARLOTTE` | `NC` | `28202` | `1929` | `2026-01-08` |
| 29 | `RONALD` | `HANEY` | `576 CONGRESS AVE` | `63101` | `729 PARK AVE` | `FARGO` | `ND` | `58102` | `2030` | `2025-12-28` |
| 30 | `CHRISTINA` | `MAY` | `593 LOUISIANA ST STE 1200` | `59101` | `746 S TRYON ST APT 2B` | `COLUMBUS` | `OH` | `43215` | `3131` | `2025-12-17` |
| 31 | `JENNIFER` | `DAVIS` | `610 MAIN ST` | `68102` | `763 CALIFORNIA ST` | `OKLAHOMA CITY` | `OK` | `73102` | `4232` | `2025-12-06` |
| 32 | `KENT` | `OWENS` | `627 PEACHTREE ST NE` | `89101` | `780 CONGRESS AVE` | `PORTLAND` | `OR` | `97204` | `5333` | `2025-11-25` |
| 33 | `JENNIFER` | `ROMAN` | `644 LAKE SHORE DR APT 12C` | `03101` | `797 LOUISIANA ST STE 1200` | `PHILADELPHIA` | `PA` | `19102` | `2100` | `2025-11-14` |
| 34 | `SARAH` | `KING` | `661 MARKET ST` | `07102` | `814 MAIN ST` | `PROVIDENCE` | `RI` | `02903` | `6434` | `2025-11-03` |
| 35 | `JOHN` | `MANNING` | `678 ROSS AVE` | `87102` | `831 PEACHTREE ST NE` | `COLUMBIA` | `SC` | `29201` | `7535` | `2025-10-23` |
| 36 | `ELIZABETH` | `RUSH` | `695 SUNSET BLVD STE 300` | `10012` | `848 LAKE SHORE DR APT 12C` | `SIOUX FALLS` | `SD` | `57104` | `8636` | `2025-10-12` |
| 37 | `BRIAN` | `TOWNSEND` | `712 N MICHIGAN AVE STE 400` | `28202` | `865 MARKET ST` | `NASHVILLE` | `TN` | `37219` | `9737` | `2025-10-01` |
| 38 | `ABIGAIL` | `BENTON` | `729 PARK AVE` | `58102` | `882 ROSS AVE` | `AUSTIN` | `TX` | `78701` | `3228` | `2025-09-20` |
| 39 | `KIMBERLY` | `STUART` | `746 S TRYON ST APT 2B` | `43215` | `899 SUNSET BLVD STE 300` | `DALLAS` | `TX` | `75201` | `1838` | `2025-09-09` |
| 40 | `ROBERT` | `SANDERS` | `763 CALIFORNIA ST` | `73102` | `916 N MICHIGAN AVE STE 400` | `SALT LAKE CITY` | `UT` | `84111` | `2939` | `2025-08-29` |
| 41 | `ANGELA` | `ROBINSON` | `780 CONGRESS AVE` | `97204` | `933 PARK AVE` | `BURLINGTON` | `VT` | `05401` | `3040` | `2025-08-18` |
| 42 | `MARK` | `WALKER` | `797 LOUISIANA ST STE 1200` | `19102` | `950 S TRYON ST APT 2B` | `RICHMOND` | `VA` | `23219` | `4141` | `2025-08-07` |
| 43 | `ALICIA` | `KLINE` | `814 MAIN ST` | `02903` | `967 CALIFORNIA ST` | `SEATTLE` | `WA` | `98101` | `1604` | `2025-07-27` |
| 44 | `RHONDA` | `BROWN` | `831 PEACHTREE ST NE` | `29201` | `984 CONGRESS AVE` | `CHARLESTON` | `WV` | `25301` | `5242` | `2025-07-16` |
| 45 | `SAMUEL` | `WU` | `848 LAKE SHORE DR APT 12C` | `57104` | `1001 LOUISIANA ST STE 1200` | `MILWAUKEE` | `WI` | `53202` | `6343` | `2025-07-05` |
| 46 | `JULIE` | `KELLY` | `865 MARKET ST` | `37219` | `1018 MAIN ST` | `CHEYENNE` | `WY` | `82001` | `7444` | `2025-06-24` |
| 47 | `JACQUELINE` | `BENSON` | `882 ROSS AVE` | `78701` | `1035 PEACHTREE ST NE` | `BIRMINGHAM` | `AL` | `35203` | `2001` | `2025-06-13` |
| 48 | `GLORIA` | `MILLER` | `899 SUNSET BLVD STE 300` | `75201` | `1052 LAKE SHORE DR APT 12C` | `ANCHORAGE` | `AK` | `99501` | `1102` | `2025-06-02` |
| 49 | `AUSTIN` | `SOSA` | `916 N MICHIGAN AVE STE 400` | `84111` | `1069 MARKET ST` | `PHOENIX` | `AZ` | `85004` | `2203` | `2025-05-22` |
| 50 | `BARBARA` | `ROSS` | `933 PARK AVE` | `05401` | `1086 ROSS AVE` | `LITTLE ROCK` | `AR` | `72201` | `3304` | `2025-05-11` |
| 51 | `DANIELLE` | `CHAMBERS` | `950 S TRYON ST APT 2B` | `23219` | `1103 SUNSET BLVD STE 300` | `LOS ANGELES` | `CA` | `90028` | `5501` | `2025-04-30` |
| 52 | `MEGAN` | `JONES` | `967 CALIFORNIA ST` | `98101` | `1120 N MICHIGAN AVE STE 400` | `SAN FRANCISCO` | `CA` | `94105` | `4102` | `2025-04-19` |
| 53 | `DEREK` | `LIVINGSTON` | `984 CONGRESS AVE` | `25301` | `1137 PARK AVE` | `DENVER` | `CO` | `80202` | `1905` | `2025-04-08` |
| 54 | `DARLENE` | `GARDNER` | `1001 LOUISIANA ST STE 1200` | `53202` | `1154 S TRYON ST APT 2B` | `HARTFORD` | `CT` | `06103` | `2106` | `2025-03-28` |
| 55 | `TONY` | `LEWIS` | `1018 MAIN ST` | `82001` | `1171 CALIFORNIA ST` | `WILMINGTON` | `DE` | `19801` | `3007` | `2025-03-17` |
| 56 | `PATRICIA` | `WILLIAMS` | `1035 PEACHTREE ST NE` | `35203` | `1188 CONGRESS AVE` | `WASHINGTON` | `DC` | `20500` | `0003` | `2025-03-06` |
| 57 | `LORI` | `RODRIGUEZ` | `1052 LAKE SHORE DR APT 12C` | `99501` | `1205 LOUISIANA ST STE 1200` | `MIAMI` | `FL` | `33131` | `3310` | `2025-02-23` |
| 58 | `BRIAN` | `FOX` | `1069 MARKET ST` | `85004` | `1222 MAIN ST` | `ORLANDO` | `FL` | `32801` | `1408` | `2025-02-12` |
| 59 | `MARK` | `SMITH` | `1086 ROSS AVE` | `72201` | `1239 PEACHTREE ST NE` | `ATLANTA` | `GA` | `30303` | `1802` | `2025-02-01` |
| 60 | `BRENT` | `BOND` | `1103 SUNSET BLVD STE 300` | `90028` | `1256 LAKE SHORE DR APT 12C` | `HONOLULU` | `HI` | `96813` | `2509` | `2025-01-21` |
| 61 | `CHRISTINE` | `SERRANO` | `1120 N MICHIGAN AVE STE 400` | `94105` | `1273 MARKET ST` | `BOISE` | `ID` | `83702` | `3610` | `2025-01-10` |
| 62 | `STEPHANIE` | `CHAPMAN` | `1137 PARK AVE` | `80202` | `1290 ROSS AVE` | `CHICAGO` | `IL` | `60601` | `2204` | `2024-12-30` |
| 63 | `JOHN` | `SMITH` | `1154 S TRYON ST APT 2B` | `06103` | `1307 SUNSET BLVD STE 300` | `CHICAGO` | `IL` | `60611` | `4412` | `2024-12-19` |
| 64 | `LISA` | `ADKINS` | `1171 CALIFORNIA ST` | `19801` | `1324 N MICHIGAN AVE STE 400` | `INDIANAPOLIS` | `IN` | `46204` | `1711` | `2024-12-08` |
| 65 | `BREANNA` | `GARCIA` | `1188 CONGRESS AVE` | `20500` | `1341 PARK AVE` | `DES MOINES` | `IA` | `50309` | `2812` | `2024-11-27` |
| 66 | `LISA` | `JUAREZ` | `1205 LOUISIANA ST STE 1200` | `33131` | `1358 S TRYON ST APT 2B` | `WICHITA` | `KS` | `67202` | `3913` | `2024-11-16` |
| 67 | `CARLY` | `GREENE` | `1222 MAIN ST` | `32801` | `1375 CALIFORNIA ST` | `LOUISVILLE` | `KY` | `40202` | `4114` | `2024-11-05` |
| 68 | `HEATHER` | `JIMENEZ` | `1239 PEACHTREE ST NE` | `30303` | `1392 CONGRESS AVE` | `NEW ORLEANS` | `LA` | `70112` | `5215` | `2024-10-25` |
| 69 | `MICHELLE` | `CAMPBELL` | `1256 LAKE SHORE DR APT 12C` | `96813` | `1409 LOUISIANA ST STE 1200` | `PORTLAND` | `ME` | `04101` | `6316` | `2024-10-14` |
| 70 | `ANTHONY` | `BERRY` | `1273 MARKET ST` | `83702` | `1426 MAIN ST` | `BALTIMORE` | `MD` | `21201` | `7417` | `2024-10-03` |
| 71 | `AMY` | `MURILLO` | `1290 ROSS AVE` | `60601` | `1443 PEACHTREE ST NE` | `BOSTON` | `MA` | `02108` | `8518` | `2024-09-22` |
| 72 | `CRYSTAL` | `SNYDER` | `1307 SUNSET BLVD STE 300` | `60611` | `1460 LAKE SHORE DR APT 12C` | `DETROIT` | `MI` | `48226` | `3402` | `2024-09-11` |
| 73 | `CHERYL` | `ZAMORA` | `1324 N MICHIGAN AVE STE 400` | `46204` | `1477 MARKET ST` | `MINNEAPOLIS` | `MN` | `55401` | `9619` | `2024-08-31` |
| 74 | `KRISTIN` | `KELLY` | `1341 PARK AVE` | `50309` | `1494 ROSS AVE` | `JACKSON` | `MS` | `39201` | `1020` | `2024-08-20` |
| 75 | `STEPHANIE` | `MITCHELL` | `1358 S TRYON ST APT 2B` | `67202` | `1511 SUNSET BLVD STE 300` | `ST LOUIS` | `MO` | `63101` | `2121` | `2024-08-09` |
| 76 | `DIANA` | `HICKS` | `1375 CALIFORNIA ST` | `40202` | `1528 N MICHIGAN AVE STE 400` | `BILLINGS` | `MT` | `59101` | `3222` | `2024-07-29` |
| 77 | `MONICA` | `PADILLA` | `1392 CONGRESS AVE` | `70112` | `1545 PARK AVE` | `OMAHA` | `NE` | `68102` | `4323` | `2024-07-18` |
| 78 | `JENNIFER` | `GARCIA` | `1409 LOUISIANA ST STE 1200` | `04101` | `1562 S TRYON ST APT 2B` | `LAS VEGAS` | `NV` | `89101` | `5424` | `2024-07-07` |
| 79 | `REBECCA` | `MCKINNEY` | `1426 MAIN ST` | `21201` | `1579 CALIFORNIA ST` | `MANCHESTER` | `NH` | `03101` | `6525` | `2024-06-26` |
| 80 | `BRITTANY` | `ANDERSON` | `1443 PEACHTREE ST NE` | `02108` | `1596 CONGRESS AVE` | `NEWARK` | `NJ` | `07102` | `7626` | `2024-06-15` |
| 81 | `DON` | `BURTON` | `1460 LAKE SHORE DR APT 12C` | `48226` | `1613 LOUISIANA ST STE 1200` | `ALBUQUERQUE` | `NM` | `87102` | `8727` | `2024-06-04` |
| 82 | `DIANA` | `WATKINS` | `1477 MARKET ST` | `55401` | `1630 MAIN ST` | `NEW YORK` | `NY` | `10012` | `3301` | `2024-05-24` |
| 83 | `CHARLES` | `ANDREWS` | `1494 ROSS AVE` | `39201` | `1647 PEACHTREE ST NE` | `CHARLOTTE` | `NC` | `28202` | `1929` | `2024-05-13` |
| 84 | `MICHELLE` | `CHEN` | `1511 SUNSET BLVD STE 300` | `63101` | `1664 LAKE SHORE DR APT 12C` | `FARGO` | `ND` | `58102` | `2030` | `2024-05-02` |
| 85 | `ROBERTA` | `OWENS` | `1528 N MICHIGAN AVE STE 400` | `59101` | `1681 MARKET ST` | `COLUMBUS` | `OH` | `43215` | `3131` | `2024-04-21` |
| 86 | `PATRICK` | `TYLER` | `1545 PARK AVE` | `68102` | `1698 ROSS AVE` | `OKLAHOMA CITY` | `OK` | `73102` | `4232` | `2024-04-10` |
| 87 | `LAURA` | `CARTER` | `1562 S TRYON ST APT 2B` | `89101` | `1715 SUNSET BLVD STE 300` | `PORTLAND` | `OR` | `97204` | `5333` | `2024-03-30` |
| 88 | `CATHY` | `MILLER` | `1579 CALIFORNIA ST` | `03101` | `1732 N MICHIGAN AVE STE 400` | `PHILADELPHIA` | `PA` | `19102` | `2100` | `2024-03-19` |
| 89 | `TIMOTHY` | `BURGESS` | `1596 CONGRESS AVE` | `07102` | `1749 PARK AVE` | `PROVIDENCE` | `RI` | `02903` | `6434` | `2024-03-08` |
| 90 | `ANGELA` | `TREVINO` | `1613 LOUISIANA ST STE 1200` | `87102` | `1766 S TRYON ST APT 2B` | `COLUMBIA` | `SC` | `29201` | `7535` | `2024-02-26` |
| 91 | `CHRISTOPHER` | `HARDIN` | `1630 MAIN ST` | `10012` | `1783 CALIFORNIA ST` | `SIOUX FALLS` | `SD` | `57104` | `8636` | `2024-02-15` |
| 92 | `OLIVIA` | `BROOKS` | `1647 PEACHTREE ST NE` | `28202` | `1800 CONGRESS AVE` | `NASHVILLE` | `TN` | `37219` | `9737` | `2024-02-04` |
| 93 | `LISA` | `JOHNSON` | `1664 LAKE SHORE DR APT 12C` | `58102` | `1817 LOUISIANA ST STE 1200` | `AUSTIN` | `TX` | `78701` | `3228` | `2024-01-24` |
| 94 | `BEVERLY` | `MOORE` | `1681 MARKET ST` | `43215` | `1834 MAIN ST` | `DALLAS` | `TX` | `75201` | `1838` | `2024-01-13` |
| 95 | `TERESA` | `DIAZ` | `1698 ROSS AVE` | `73102` | `1851 PEACHTREE ST NE` | `SALT LAKE CITY` | `UT` | `84111` | `2939` | `2024-01-02` |
| 96 | `KRISTY` | `ACEVEDO` | `1715 SUNSET BLVD STE 300` | `97204` | `1868 LAKE SHORE DR APT 12C` | `BURLINGTON` | `VT` | `05401` | `3040` | `2023-12-22` |
| 97 | `CHRISTOPHER` | `CASTRO` | `1732 N MICHIGAN AVE STE 400` | `19102` | `1885 MARKET ST` | `RICHMOND` | `VA` | `23219` | `4141` | `2023-12-11` |
| 98 | `CARLA` | `JACKSON` | `1749 PARK AVE` | `02903` | `1902 ROSS AVE` | `SEATTLE` | `WA` | `98101` | `1604` | `2023-11-30` |
| 99 | `ANGELA` | `MOORE` | `1766 S TRYON ST APT 2B` | `29201` | `1919 SUNSET BLVD STE 300` | `CHARLESTON` | `WV` | `25301` | `5242` | `2023-11-19` |
| 100 | `MATTHEW` | `BROWN` | `1783 CALIFORNIA ST` | `57104` | `1936 N MICHIGAN AVE STE 400` | `MILWAUKEE` | `WI` | `53202` | `6343` | `2023-11-08` |
| 101 | `DANIELLE` | `TAPIA` | `1800 CONGRESS AVE` | `37219` | `1953 PARK AVE` | `CHEYENNE` | `WY` | `82001` | `7444` | `2023-10-28` |
| 102 | `ASHLEY` | `BROWN` | `1817 LOUISIANA ST STE 1200` | `78701` | `1970 S TRYON ST APT 2B` | `BIRMINGHAM` | `AL` | `35203` | `2001` | `2023-10-17` |
| 103 | `JOHN` | `MOLINA` | `1834 MAIN ST` | `75201` | `1987 CALIFORNIA ST` | `ANCHORAGE` | `AK` | `99501` | `1102` | `2023-10-06` |
| 104 | `CHRISTINE` | `YATES` | `1851 PEACHTREE ST NE` | `84111` | `2004 CONGRESS AVE` | `PHOENIX` | `AZ` | `85004` | `2203` | `2023-09-25` |
| 105 | `SARAH` | `WALLACE` | `1868 LAKE SHORE DR APT 12C` | `05401` | `2021 LOUISIANA ST STE 1200` | `LITTLE ROCK` | `AR` | `72201` | `3304` | `2023-09-14` |
| 106 | `MORGAN` | `WRIGHT` | `1885 MARKET ST` | `23219` | `2038 MAIN ST` | `LOS ANGELES` | `CA` | `90028` | `5501` | `2023-09-03` |
| 107 | `DEAN` | `PATTON` | `1902 ROSS AVE` | `98101` | `2055 PEACHTREE ST NE` | `SAN FRANCISCO` | `CA` | `94105` | `4102` | `2023-08-23` |
| 108 | `GABRIEL` | `ESTES` | `1919 SUNSET BLVD STE 300` | `25301` | `2072 LAKE SHORE DR APT 12C` | `DENVER` | `CO` | `80202` | `1905` | `2023-08-12` |
| 109 | `MELISSA` | `THOMAS` | `1936 N MICHIGAN AVE STE 400` | `53202` | `2089 MARKET ST` | `HARTFORD` | `CT` | `06103` | `2106` | `2023-08-01` |
| 110 | `JEFFREY` | `ROBERTS` | `1953 PARK AVE` | `82001` | `2106 ROSS AVE` | `WILMINGTON` | `DE` | `19801` | `3007` | `2023-07-21` |
| 111 | `MICHAEL` | `HENRY` | `1970 S TRYON ST APT 2B` | `35203` | `2123 SUNSET BLVD STE 300` | `WASHINGTON` | `DC` | `20500` | `0003` | `2023-07-10` |
| 112 | `DANIEL` | `MCDONALD` | `1987 CALIFORNIA ST` | `99501` | `2140 N MICHIGAN AVE STE 400` | `MIAMI` | `FL` | `33131` | `3310` | `2023-06-29` |
| 113 | `RENEE` | `EVANS` | `2004 CONGRESS AVE` | `85004` | `2157 PARK AVE` | `ORLANDO` | `FL` | `32801` | `1408` | `2023-06-18` |
| 114 | `MARK` | `CARTER` | `2021 LOUISIANA ST STE 1200` | `72201` | `2174 S TRYON ST APT 2B` | `ATLANTA` | `GA` | `30303` | `1802` | `2023-06-07` |
| 115 | `WESLEY` | `MATTHEWS` | `2038 MAIN ST` | `90028` | `2191 CALIFORNIA ST` | `HONOLULU` | `HI` | `96813` | `2509` | `2023-05-27` |
| 116 | `JAMIE` | `MARTINEZ` | `2055 PEACHTREE ST NE` | `94105` | `2208 CONGRESS AVE` | `BOISE` | `ID` | `83702` | `3610` | `2023-05-16` |
| 117 | `KIARA` | `RIDDLE` | `2072 LAKE SHORE DR APT 12C` | `80202` | `2225 LOUISIANA ST STE 1200` | `CHICAGO` | `IL` | `60601` | `2204` | `2023-05-05` |
| 118 | `CARLA` | `LARSEN` | `2089 MARKET ST` | `06103` | `2242 MAIN ST` | `CHICAGO` | `IL` | `60611` | `4412` | `2023-04-24` |
| 119 | `LORI` | `JOHNSON` | `2106 ROSS AVE` | `19801` | `2259 PEACHTREE ST NE` | `INDIANAPOLIS` | `IN` | `46204` | `1711` | `2023-04-13` |
| 120 | `GARRETT` | `HOOVER` | `2123 SUNSET BLVD STE 300` | `20500` | `2276 LAKE SHORE DR APT 12C` | `DES MOINES` | `IA` | `50309` | `2812` | `2023-04-02` |

---

## 3. Acxiom Vendor Suppression Feed (`acxiom_suppression_feed` — 120 Rows)

| # | `list_type` | `std_first_name` | `std_last_name` | `std_address_line_1` | `zip5` | `reason_detail` |
|---|---|---|---|---|---|---|
| 1 | `DO_NOT_MAIL` | `JESSICA` | `VALDEZ` | `151 CALIFORNIA ST` | `72201` | Acxiom DMA Opt-Out Registry (US) |
| 2 | `DO_NOT_MAIL` | `BENJAMIN` | `DUNCAN` | `168 CONGRESS AVE` | `90028` | Acxiom DMA Opt-Out Registry (US) |
| 3 | `DO_NOT_MAIL` | `SANDRA` | `HOLMES` | `185 LOUISIANA ST STE 1200` | `94105` | Acxiom DMA Opt-Out Registry (US) |
| 4 | `DO_NOT_MAIL` | `RICHARD` | `ADAMS` | `202 MAIN ST` | `80202` | Acxiom DMA Opt-Out Registry (US) |
| 5 | `DO_NOT_MAIL` | `YVETTE` | `WHITE` | `219 PEACHTREE ST NE` | `06103` | Acxiom DMA Opt-Out Registry (US) |
| 6 | `DO_NOT_MAIL` | `JESSICA` | `BUSH` | `236 LAKE SHORE DR APT 12C` | `19801` | Acxiom DMA Opt-Out Registry (US) |
| 7 | `DO_NOT_MAIL` | `STACY` | `CAMPBELL` | `253 MARKET ST` | `20500` | Acxiom DMA Opt-Out Registry (US) |
| 8 | `DO_NOT_MAIL` | `TINA` | `GARCIA` | `270 ROSS AVE` | `33131` | Acxiom DMA Opt-Out Registry (US) |
| 9 | `DO_NOT_MAIL` | `ZACHARY` | `ROBBINS` | `287 SUNSET BLVD STE 300` | `32801` | Acxiom DMA Opt-Out Registry (US) |
| 10 | `DO_NOT_MAIL` | `ALISON` | `JOHNSON` | `304 N MICHIGAN AVE STE 400` | `30303` | Acxiom DMA Opt-Out Registry (US) |
| 11 | `DO_NOT_MAIL` | `BRANDON` | `JONES` | `321 PARK AVE` | `96813` | Acxiom DMA Opt-Out Registry (US) |
| 12 | `DO_NOT_MAIL` | `TIFFANY` | `DURAN` | `338 S TRYON ST APT 2B` | `83702` | Acxiom DMA Opt-Out Registry (US) |
| 13 | `DO_NOT_MAIL` | `PAUL` | `MARTIN` | `355 CALIFORNIA ST` | `60601` | Acxiom DMA Opt-Out Registry (US) |
| 14 | `DO_NOT_MAIL` | `BRETT` | `MOORE` | `372 CONGRESS AVE` | `60611` | Acxiom DMA Opt-Out Registry (US) |
| 15 | `DO_NOT_MAIL` | `BRIAN` | `MOORE` | `389 LOUISIANA ST STE 1200` | `46204` | Acxiom DMA Opt-Out Registry (US) |
| 16 | `DO_NOT_MAIL` | `ALEX` | `REYNOLDS` | `406 MAIN ST` | `50309` | Acxiom DMA Opt-Out Registry (US) |
| 17 | `DO_NOT_MAIL` | `CHRISTOPHER` | `DIAZ` | `423 PEACHTREE ST NE` | `67202` | Acxiom DMA Opt-Out Registry (US) |
| 18 | `DO_NOT_MAIL` | `DAVID` | `STEPHENSON` | `440 LAKE SHORE DR APT 12C` | `40202` | Acxiom DMA Opt-Out Registry (US) |
| 19 | `DO_NOT_MAIL` | `KEVIN` | `PITTS` | `457 MARKET ST` | `70112` | Acxiom DMA Opt-Out Registry (US) |
| 20 | `DO_NOT_MAIL` | `MATTHEW` | `THOMAS` | `474 ROSS AVE` | `04101` | Acxiom DMA Opt-Out Registry (US) |
| 21 | `DO_NOT_MAIL` | `SAMANTHA` | `HUGHES` | `491 SUNSET BLVD STE 300` | `21201` | Acxiom DMA Opt-Out Registry (US) |
| 22 | `DO_NOT_MAIL` | `BELINDA` | `WATKINS` | `508 N MICHIGAN AVE STE 400` | `02108` | Acxiom DMA Opt-Out Registry (US) |
| 23 | `DO_NOT_MAIL` | `DAWN` | `MITCHELL` | `525 PARK AVE` | `48226` | Acxiom DMA Opt-Out Registry (US) |
| 24 | `DO_NOT_MAIL` | `ANDREW` | `PRICE` | `542 S TRYON ST APT 2B` | `55401` | Acxiom DMA Opt-Out Registry (US) |
| 25 | `DO_NOT_MAIL` | `ERICA` | `WALKER` | `559 CALIFORNIA ST` | `39201` | Acxiom DMA Opt-Out Registry (US) |
| 26 | `DO_NOT_MAIL` | `TIFFANY` | `TYLER` | `576 CONGRESS AVE` | `63101` | Acxiom DMA Opt-Out Registry (US) |
| 27 | `DO_NOT_MAIL` | `MARIO` | `EVANS` | `593 LOUISIANA ST STE 1200` | `59101` | Acxiom DMA Opt-Out Registry (US) |
| 28 | `DO_NOT_MAIL` | `KATRINA` | `KAISER` | `610 MAIN ST` | `68102` | Acxiom DMA Opt-Out Registry (US) |
| 29 | `DO_NOT_MAIL` | `JERRY` | `RIVERA` | `627 PEACHTREE ST NE` | `89101` | Acxiom DMA Opt-Out Registry (US) |
| 30 | `DO_NOT_MAIL` | `SEAN` | `GREER` | `644 LAKE SHORE DR APT 12C` | `03101` | Acxiom DMA Opt-Out Registry (US) |
| 31 | `DO_NOT_MAIL` | `BILLY` | `THOMAS` | `661 MARKET ST` | `07102` | Acxiom DMA Opt-Out Registry (US) |
| 32 | `DO_NOT_MAIL` | `AMBER` | `WOODS` | `678 ROSS AVE` | `87102` | Acxiom DMA Opt-Out Registry (US) |
| 33 | `DO_NOT_MAIL` | `CHRISTOPHER` | `GARCIA` | `695 SUNSET BLVD STE 300` | `10012` | Acxiom DMA Opt-Out Registry (US) |
| 34 | `DO_NOT_MAIL` | `MADISON` | `REED` | `712 N MICHIGAN AVE STE 400` | `28202` | Acxiom DMA Opt-Out Registry (US) |
| 35 | `DO_NOT_MAIL` | `GAIL` | `OLIVER` | `729 PARK AVE` | `58102` | Acxiom DMA Opt-Out Registry (US) |
| 36 | `DO_NOT_MAIL` | `THERESA` | `ANDERSON` | `746 S TRYON ST APT 2B` | `43215` | Acxiom DMA Opt-Out Registry (US) |
| 37 | `DO_NOT_MAIL` | `GREGORY` | `GARCIA` | `763 CALIFORNIA ST` | `73102` | Acxiom DMA Opt-Out Registry (US) |
| 38 | `DO_NOT_MAIL` | `GREG` | `DAVIS` | `780 CONGRESS AVE` | `97204` | Acxiom DMA Opt-Out Registry (US) |
| 39 | `DO_NOT_MAIL` | `JONATHAN` | `LUCAS` | `797 LOUISIANA ST STE 1200` | `19102` | Acxiom DMA Opt-Out Registry (US) |
| 40 | `DO_NOT_MAIL` | `VICTORIA` | `DENNIS` | `814 MAIN ST` | `02903` | Acxiom DMA Opt-Out Registry (US) |
| 41 | `DO_NOT_MAIL` | `VICTOR` | `MERCER` | `831 PEACHTREE ST NE` | `29201` | Acxiom DMA Opt-Out Registry (US) |
| 42 | `DO_NOT_MAIL` | `KATHLEEN` | `JACKSON` | `848 LAKE SHORE DR APT 12C` | `57104` | Acxiom DMA Opt-Out Registry (US) |
| 43 | `DO_NOT_MAIL` | `DANA` | `THOMPSON` | `865 MARKET ST` | `37219` | Acxiom DMA Opt-Out Registry (US) |
| 44 | `DO_NOT_MAIL` | `CHARLES` | `HERNANDEZ` | `882 ROSS AVE` | `78701` | Acxiom DMA Opt-Out Registry (US) |
| 45 | `DO_NOT_MAIL` | `ELIZABETH` | `KRAMER` | `899 SUNSET BLVD STE 300` | `75201` | Acxiom DMA Opt-Out Registry (US) |
| 46 | `DO_NOT_MAIL` | `NICHOLAS` | `BARNES` | `916 N MICHIGAN AVE STE 400` | `84111` | Acxiom DMA Opt-Out Registry (US) |
| 47 | `DO_NOT_MAIL` | `TYLER` | `SCHWARTZ` | `933 PARK AVE` | `05401` | Acxiom DMA Opt-Out Registry (US) |
| 48 | `DO_NOT_MAIL` | `SUSAN` | `TRAN` | `950 S TRYON ST APT 2B` | `23219` | Acxiom DMA Opt-Out Registry (US) |
| 49 | `DO_NOT_MAIL` | `HEATHER` | `SPENCE` | `967 CALIFORNIA ST` | `98101` | Acxiom DMA Opt-Out Registry (US) |
| 50 | `DO_NOT_MAIL` | `JENNIFER` | `WATSON` | `984 CONGRESS AVE` | `25301` | Acxiom DMA Opt-Out Registry (US) |
| 51 | `DO_NOT_MAIL` | `NICOLE` | `JOHNSON` | `1001 LOUISIANA ST STE 1200` | `53202` | Acxiom DMA Opt-Out Registry (US) |
| 52 | `DO_NOT_MAIL` | `JOHN` | `WEBER` | `1018 MAIN ST` | `82001` | Acxiom DMA Opt-Out Registry (US) |
| 53 | `DO_NOT_MAIL` | `HEATHER` | `GROSS` | `1035 PEACHTREE ST NE` | `35203` | Acxiom DMA Opt-Out Registry (US) |
| 54 | `DO_NOT_MAIL` | `LEE` | `PHILLIPS` | `1052 LAKE SHORE DR APT 12C` | `99501` | Acxiom DMA Opt-Out Registry (US) |
| 55 | `DO_NOT_MAIL` | `AMBER` | `SUAREZ` | `1069 MARKET ST` | `85004` | Acxiom DMA Opt-Out Registry (US) |
| 56 | `DO_NOT_MAIL` | `CRAIG` | `HANSEN` | `1086 ROSS AVE` | `72201` | Acxiom DMA Opt-Out Registry (US) |
| 57 | `DO_NOT_MAIL` | `BIANCA` | `GARZA` | `1103 SUNSET BLVD STE 300` | `90028` | Acxiom DMA Opt-Out Registry (US) |
| 58 | `DO_NOT_MAIL` | `CARRIE` | `SMITH` | `1120 N MICHIGAN AVE STE 400` | `94105` | Acxiom DMA Opt-Out Registry (US) |
| 59 | `DO_NOT_MAIL` | `TERESA` | `BLAIR` | `1137 PARK AVE` | `80202` | Acxiom DMA Opt-Out Registry (US) |
| 60 | `DO_NOT_MAIL` | `JO` | `CAMPOS` | `1154 S TRYON ST APT 2B` | `06103` | Acxiom DMA Opt-Out Registry (US) |
| 61 | `DECEASED` | `LUIS` | `DIXON` | `1171 CALIFORNIA ST` | `19801` | Acxiom SSA Death Master File (US) |
| 62 | `DECEASED` | `AMBER` | `HOWELL` | `1188 CONGRESS AVE` | `20500` | Acxiom SSA Death Master File (US) |
| 63 | `DECEASED` | `DEBBIE` | `GARCIA` | `1205 LOUISIANA ST STE 1200` | `33131` | Acxiom SSA Death Master File (US) |
| 64 | `DECEASED` | `RICHARD` | `ROY` | `1222 MAIN ST` | `32801` | Acxiom SSA Death Master File (US) |
| 65 | `DECEASED` | `JONATHAN` | `STOUT` | `1239 PEACHTREE ST NE` | `30303` | Acxiom SSA Death Master File (US) |
| 66 | `DECEASED` | `THOMAS` | `COOPER` | `1256 LAKE SHORE DR APT 12C` | `96813` | Acxiom SSA Death Master File (US) |
| 67 | `DECEASED` | `JORDAN` | `COLE` | `1273 MARKET ST` | `83702` | Acxiom SSA Death Master File (US) |
| 68 | `DECEASED` | `LEAH` | `CHANDLER` | `1290 ROSS AVE` | `60601` | Acxiom SSA Death Master File (US) |
| 69 | `DECEASED` | `CRISTIAN` | `PERRY` | `1307 SUNSET BLVD STE 300` | `60611` | Acxiom SSA Death Master File (US) |
| 70 | `DECEASED` | `DEBRA` | `WOODS` | `1324 N MICHIGAN AVE STE 400` | `46204` | Acxiom SSA Death Master File (US) |
| 71 | `DECEASED` | `CLAUDIA` | `BALDWIN` | `1341 PARK AVE` | `50309` | Acxiom SSA Death Master File (US) |
| 72 | `DECEASED` | `DONNA` | `MARTIN` | `1358 S TRYON ST APT 2B` | `67202` | Acxiom SSA Death Master File (US) |
| 73 | `DECEASED` | `LISA` | `PEREZ` | `1375 CALIFORNIA ST` | `40202` | Acxiom SSA Death Master File (US) |
| 74 | `DECEASED` | `APRIL` | `LE` | `1392 CONGRESS AVE` | `70112` | Acxiom SSA Death Master File (US) |
| 75 | `DECEASED` | `HANNAH` | `GREEN` | `1409 LOUISIANA ST STE 1200` | `04101` | Acxiom SSA Death Master File (US) |
| 76 | `DECEASED` | `ANDRE` | `SOLIS` | `1426 MAIN ST` | `21201` | Acxiom SSA Death Master File (US) |
| 77 | `DECEASED` | `SHEILA` | `DAVIDSON` | `1443 PEACHTREE ST NE` | `02108` | Acxiom SSA Death Master File (US) |
| 78 | `DECEASED` | `DALTON` | `SANTIAGO` | `1460 LAKE SHORE DR APT 12C` | `48226` | Acxiom SSA Death Master File (US) |
| 79 | `DECEASED` | `ANTHONY` | `FOSTER` | `1477 MARKET ST` | `55401` | Acxiom SSA Death Master File (US) |
| 80 | `DECEASED` | `BELINDA` | `STEELE` | `1494 ROSS AVE` | `39201` | Acxiom SSA Death Master File (US) |
| 81 | `DECEASED` | `PATRICIA` | `EDWARDS` | `1511 SUNSET BLVD STE 300` | `63101` | Acxiom SSA Death Master File (US) |
| 82 | `DECEASED` | `MARK` | `WILLIAMS` | `1528 N MICHIGAN AVE STE 400` | `59101` | Acxiom SSA Death Master File (US) |
| 83 | `DECEASED` | `ANNA` | `RAMIREZ` | `1545 PARK AVE` | `68102` | Acxiom SSA Death Master File (US) |
| 84 | `DECEASED` | `KEITH` | `SULLIVAN` | `1562 S TRYON ST APT 2B` | `89101` | Acxiom SSA Death Master File (US) |
| 85 | `DECEASED` | `ELIZABETH` | `RANDOLPH` | `1579 CALIFORNIA ST` | `03101` | Acxiom SSA Death Master File (US) |
| 86 | `DECEASED` | `MADISON` | `HALL` | `1596 CONGRESS AVE` | `07102` | Acxiom SSA Death Master File (US) |
| 87 | `DECEASED` | `GLEN` | `PADILLA` | `1613 LOUISIANA ST STE 1200` | `87102` | Acxiom SSA Death Master File (US) |
| 88 | `DECEASED` | `JONATHAN` | `MYERS` | `1630 MAIN ST` | `10012` | Acxiom SSA Death Master File (US) |
| 89 | `DECEASED` | `LOUIS` | `MCPHERSON` | `1647 PEACHTREE ST NE` | `28202` | Acxiom SSA Death Master File (US) |
| 90 | `DECEASED` | `ALEXANDER` | `DURHAM` | `1664 LAKE SHORE DR APT 12C` | `58102` | Acxiom SSA Death Master File (US) |
| 91 | `DECEASED` | `GERALD` | `MCKAY` | `1681 MARKET ST` | `43215` | Acxiom SSA Death Master File (US) |
| 92 | `DECEASED` | `MELISSA` | `ALLEN` | `1698 ROSS AVE` | `73102` | Acxiom SSA Death Master File (US) |
| 93 | `DECEASED` | `KRISTA` | `RAMOS` | `1715 SUNSET BLVD STE 300` | `97204` | Acxiom SSA Death Master File (US) |
| 94 | `DECEASED` | `ERICA` | `RIVERA` | `1732 N MICHIGAN AVE STE 400` | `19102` | Acxiom SSA Death Master File (US) |
| 95 | `DECEASED` | `SEAN` | `MOORE` | `1749 PARK AVE` | `02903` | Acxiom SSA Death Master File (US) |
| 96 | `DECEASED` | `ANTHONY` | `WILLIS` | `1766 S TRYON ST APT 2B` | `29201` | Acxiom SSA Death Master File (US) |
| 97 | `DECEASED` | `GABRIEL` | `JONES` | `1783 CALIFORNIA ST` | `57104` | Acxiom SSA Death Master File (US) |
| 98 | `DECEASED` | `ABIGAIL` | `WILCOX` | `1800 CONGRESS AVE` | `37219` | Acxiom SSA Death Master File (US) |
| 99 | `DECEASED` | `ELIZABETH` | `ALLEN` | `1817 LOUISIANA ST STE 1200` | `78701` | Acxiom SSA Death Master File (US) |
| 100 | `DECEASED` | `MICHAEL` | `BUTLER` | `1834 MAIN ST` | `75201` | Acxiom SSA Death Master File (US) |
| 101 | `DECEASED` | `MARK` | `STEPHENS` | `1851 PEACHTREE ST NE` | `84111` | Acxiom SSA Death Master File (US) |
| 102 | `DECEASED` | `CHRISTINA` | `PETERSON` | `1868 LAKE SHORE DR APT 12C` | `05401` | Acxiom SSA Death Master File (US) |
| 103 | `DECEASED` | `JOSEPH` | `STEVENS` | `1885 MARKET ST` | `23219` | Acxiom SSA Death Master File (US) |
| 104 | `DECEASED` | `TIFFANY` | `HART` | `1902 ROSS AVE` | `98101` | Acxiom SSA Death Master File (US) |
| 105 | `DECEASED` | `KIMBERLY` | `WAGNER` | `1919 SUNSET BLVD STE 300` | `25301` | Acxiom SSA Death Master File (US) |
| 106 | `DECEASED` | `RACHAEL` | `MARTINEZ` | `1936 N MICHIGAN AVE STE 400` | `53202` | Acxiom SSA Death Master File (US) |
| 107 | `DECEASED` | `ROBERT` | `BLAKE` | `1953 PARK AVE` | `82001` | Acxiom SSA Death Master File (US) |
| 108 | `DECEASED` | `ADAM` | `COOPER` | `1970 S TRYON ST APT 2B` | `35203` | Acxiom SSA Death Master File (US) |
| 109 | `DECEASED` | `CORY` | `WEBB` | `1987 CALIFORNIA ST` | `99501` | Acxiom SSA Death Master File (US) |
| 110 | `DECEASED` | `CHRISTOPHER` | `WILLIAMS` | `2004 CONGRESS AVE` | `85004` | Acxiom SSA Death Master File (US) |
| 111 | `DECEASED` | `ERICA` | `KANE` | `2021 LOUISIANA ST STE 1200` | `72201` | Acxiom SSA Death Master File (US) |
| 112 | `DECEASED` | `ERIN` | `JOHNSON` | `2038 MAIN ST` | `90028` | Acxiom SSA Death Master File (US) |
| 113 | `DECEASED` | `JAMES` | `SMITH` | `2055 PEACHTREE ST NE` | `94105` | Acxiom SSA Death Master File (US) |
| 114 | `DECEASED` | `GINA` | `RILEY` | `2072 LAKE SHORE DR APT 12C` | `80202` | Acxiom SSA Death Master File (US) |
| 115 | `DECEASED` | `ANDREW` | `HARRISON` | `2089 MARKET ST` | `06103` | Acxiom SSA Death Master File (US) |
| 116 | `DECEASED` | `REGINALD` | `CHAVEZ` | `2106 ROSS AVE` | `19801` | Acxiom SSA Death Master File (US) |
| 117 | `DECEASED` | `KAREN` | `HOLDER` | `2123 SUNSET BLVD STE 300` | `20500` | Acxiom SSA Death Master File (US) |
| 118 | `DECEASED` | `JENNIFER` | `TERRELL` | `2140 N MICHIGAN AVE STE 400` | `33131` | Acxiom SSA Death Master File (US) |
| 119 | `DECEASED` | `TERESA` | `HERNANDEZ` | `2157 PARK AVE` | `32801` | Acxiom SSA Death Master File (US) |
| 120 | `DECEASED` | `CHRISTINA` | `BROOKS` | `2174 S TRYON ST APT 2B` | `30303` | Acxiom SSA Death Master File (US) |
