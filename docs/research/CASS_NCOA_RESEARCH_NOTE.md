# Research Note: Real USPS CASS Certification & NCOALink Licensing (In-Housing Assessment)

**Purpose:** Evaluate what it would take for LBG to bring real USPS **CASS** address hygiene and **NCOALink** change-of-address processing in-house, replacing external vendor DataCrest Solutions (DCS).

---

## 1. USPS CASS Certification & Add-Ons (DPV, LACSLink)
- **What CASS Is:** The **Coding Accuracy Support System (CASS)** is the USPS certification program that verifies address-matching software against the official USPS Address Management System (AMS) database.
- **How Certification Works:**
  - Vendors/in-house engines must pass annual USPS **CASS Cycle** testing (e.g., Cycle N / Cycle O) by scoring above strict accuracy thresholds on standardized test decks (ZIP+4, carrier route, street/unit standardisation).
  - **DPV (Delivery Point Validation):** Confirms whether an exact house/apartment number actually receives mail (flagging `confirmed`, `missing_unit`, or `not_deliverable`), preventing wasted print/postage on non-existent units.
  - **LACSLink:** Automatically converts old rural-route / box-style addresses to city-style 911 addresses.
- **Commercial Eligibility:** Mailers must process lists through CASS-certified software within **180 days** (or per USPS cycle rules) to qualify for discounted presort/automation postage rates.

## 2. USPS NCOALink Licensing & the 95-Day Move Update Rule
- **What NCOALink Is:** A secure USPS dataset of ~160 million permanent Change-of-Address (COA) records filed by individuals, families, and businesses.
- **95-Day Move Update Standard:** To claim USPS First-Class Mail or Marketing Mail commercial discounts, mailers must update their mailing lists against NCOALink (or an approved alternative) within **95 days prior to the mailing date**.
- **License Tiers:**
  1. **End User License (18 months of move history):** For mailers processing only their own lists in-house. Lower annual fee, but still requires USPS certification, security audit, and monthly/weekly data updates.
  2. **Limited Service Provider (18 months):** Processes client lists (up to defined thresholds) with PAF tracking.
  3. **Full Service Provider (48 months of move history):** Highest annual licensing fee, full 4-year move history, and strictest USPS physical/cyber security & audit obligations.

## 3. What In-Housing Requires for LBG
1. **Licensing & Annual Fees:** Direct USPS NCOALink End User (or CASS/DPV/LACSLink engine) licensing, or embedding a licensed OEM SDK (e.g., Melissa, Pitney Bowes, Smarty) inside MarketFlow's postal adapter.
2. **Security & Compliance Controls:** Encrypted storage at rest and in transit, strict access control, non-disclosure/PAF (Processing Acknowledgement Form) record-keeping, and periodic USPS security audits (which MarketFlow's Module 9 & 11 controls already align with).
3. **Operational Cadence:** Automated weekly/monthly USPS reference database ingestion, versioned reference-table management (Module 12), and deterministic lineage logging of old vs. new addresses.
4. **Recommendation:** Keep MarketFlow's **adapter pattern** for `PostalProcessor`—using self-built reference tables during MVP/QA, and plugging in either a licensed OEM CASS/NCOA engine or USPS End User dataset when LBG transitions off DCS.
