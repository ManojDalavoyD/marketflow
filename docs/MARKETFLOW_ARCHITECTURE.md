<style>
  @page {
    size: A4;
    margin: 0;
  }
  * {
    box-sizing: border-box;
  }
  body {
    margin: 0;
    padding: 0;
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
    color: #1e293b;
    background: #ffffff;
    font-size: 9.5pt;
    line-height: 1.48;
  }
  .page {
    width: 210mm;
    min-height: 297mm;
    padding: 12mm 16mm 12mm 16mm;
    border-top: 4px solid #0f766e;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    page-break-after: always;
    break-after: page;
  }
  .page:last-child {
    page-break-after: auto;
    break-after: auto;
  }
  .page-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 6px;
    border-bottom: 1px solid #cbd5e1;
    margin-bottom: 14px;
  }
  .brand {
    font-size: 12.5pt;
    font-weight: 800;
    color: #0f2942;
    letter-spacing: -0.01em;
  }
  .doc-tag {
    font-size: 8.5pt;
    font-weight: 700;
    color: #0f766e;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .page-body {
    flex: 1;
  }
  .page-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 6px;
    border-top: 1px solid #cbd5e1;
    margin-top: 12px;
    font-size: 8.2pt;
    color: #475569;
  }
  .page-num {
    font-weight: 700;
    color: #0f766e;
  }
  h1.title {
    font-size: 21pt;
    font-weight: 800;
    color: #0f2942;
    margin: 0 0 6px 0;
    line-height: 1.15;
  }
  .subtitle {
    font-size: 10pt;
    color: #475569;
    margin: 0 0 14px 0;
  }
  h2.sec-title {
    font-size: 11.5pt;
    font-weight: 700;
    color: #0f766e;
    margin: 14px 0 6px 0;
  }
  p {
    margin: 0 0 8px 0;
    color: #334155;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 4px 0 12px 0;
    font-size: 8.6pt;
  }
  th {
    background-color: #0f2942;
    color: #ffffff;
    text-align: left;
    padding: 6px 9px;
    font-weight: 700;
    border: none;
  }
  td {
    padding: 5.5px 9px;
    border-bottom: 1px solid #e2e8f0;
    vertical-align: top;
  }
  tr:nth-child(even) td {
    background-color: #f0f9f7;
  }
  tr:nth-child(odd) td {
    background-color: #ffffff;
  }
  td.key-col {
    font-weight: 700;
    color: #0f2942;
    width: 27%;
    white-space: nowrap;
  }
  .mermaid {
    margin: 8px 0 12px 0;
  }
  .mermaid svg {
    width: 100% !important;
    max-width: 100% !important;
    max-height: 390px !important;
    height: auto !important;
    display: block;
    margin: 0 auto;
  }
  @media print {
    table, tr, .mermaid {
      break-inside: avoid !important;
      page-break-inside: avoid !important;
    }
  }
</style>

<!-- PAGE 1 -->
<div class="page">
  <div class="page-header">
    <div class="brand">MarketFlow</div>
    <div class="doc-tag">Architecture</div>
  </div>
  <div class="page-body">
    <h1 class="title">AWS deployment architecture</h1>
    <p class="subtitle">MarketFlow prepares partner mailing files and records how each recipient was selected. The API handles user requests while dedicated ECS Fargate workers process campaign data asynchronously.</p>

```mermaid
flowchart TB
    U["User's browser"] -->|HTTP / HTTPS| ALB["Application Load Balancer\n(Public Subnets)"]
    ALB -->|"/* UI"| FE["ECS: Frontend\nNginx + React SPA (:80)"]
    ALB -->|"/api/* API"| API["ECS: FastAPI service (:8000)"]

    subgraph ECS["Amazon ECS Fargate (Private Subnets)"]
        FE
        API
        BEAT["ECS: Celery Beat\n(60s SQS Poller)"]
        WRK["ECS: Celery + Polars worker"]
    end

    API -->|Queue a run| REDIS[("ElastiCache: Redis queue")]
    SQS["Amazon SQS:\ns3-intake-events"] --> BEAT -->|Schedule poll| REDIS
    REDIS -->|Deliver task| WRK
    API -->|Config &amp; run status| CRM[("Company CRM RDS:\nmarketflow-dev-pg")]
    WRK -->|Counts &amp; lineage| CRM
    WRK -->|CASS / NCOA / Seeds| ACX[("Acxiom RDS:\nleadflow-db")]
    API -->|Raw upload| S3["5 Amazon S3 buckets:\nlanding, raw, outputs, reference, seed-decoy"]
    WRK -->|Read inputs &amp; write outputs| S3
    WRK -->|DBM reports| SES["Amazon SES"]
```

    <h2 class="sec-title">Following a file through the platform</h2>
    <p>The Application Load Balancer (<code>marketflow-dev-alb</code>) in public subnets routes browser traffic to the Nginx React SPA container and forwards <code>/api/*</code> requests to FastAPI inside private subnets over VPC local routing. FastAPI verifies 4-role RBAC and partner access, stores the raw file in S3, and records the job in Company CRM RDS (<code>marketflow-dev-pg</code>).</p>
    <p>With <code>USE_CELERY_DISPATCH=true</code>, FastAPI queues the job ID in ElastiCache Redis and returns immediately so large files never trigger ALB <code>504</code> timeouts. The Celery worker pulls the task, merges Acxiom RDS (<code>leadflow-db</code>) and S3 reference overlays, runs the 100% visual-order Polars pipeline, writes CSV/Parquet/PDF outputs to S3, and dispatches DBM reports via Amazon SES.</p>
  </div>
  <div class="page-footer">
    <span>MarketFlow &nbsp;/&nbsp; Architecture</span>
    <span class="page-num">01</span>
  </div>
</div>

<!-- PAGE 2 -->
<div class="page">
  <div class="page-header">
    <div class="brand">MarketFlow</div>
    <div class="doc-tag">Architecture</div>
  </div>
  <div class="page-body">
    <h1 class="title">Services and data ownership</h1>
    <p class="subtitle">Four containerized ECS Fargate services run in private VPC subnets using Terraform IaC (<code>ap-southeast-2</code>). Backend services share one ECR image with separate startup commands.</p>

    <h2 class="sec-title">Compute on Amazon ECS Fargate</h2>
    <table>
      <thead>
        <tr><th>Service</th><th>Responsibility &amp; Sizing</th></tr>
      </thead>
      <tbody>
        <tr><td class="key-col">FastAPI API</td><td><code>1024 CPU / 2048 MB</code>. Authenticates JWT users, enforces 4-role RBAC, validates intake files, manages campaigns/pipelines, and queues runs in Redis.</td></tr>
        <tr><td class="key-col">Celery worker</td><td><code>1024 CPU / 4096 MB</code> (<code>12 GB</code> for 1M runs). Executes visual-order Polars transforms, AI/ML scoring, Parquet checkpoints, PDF generation, and SES delivery.</td></tr>
        <tr><td class="key-col">Celery Beat</td><td><code>256 CPU / 512 MB</code>. Polls Amazon SQS (<code>marketflow-dev-s3-intake-events</code>) every 60 seconds to auto-trigger jobs dropped in S3 partner inboxes.</td></tr>
        <tr><td class="key-col">Frontend SPA</td><td><code>256 CPU / 512 MB</code>. Nginx container serving the compiled React 18 + TypeScript + Vite production bundle inside the private VPC.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Dual databases, storage and messaging</h2>
    <table>
      <thead>
        <tr><th>Component</th><th>Data and purpose</th></tr>
      </thead>
      <tbody>
        <tr><td class="key-col">Company CRM RDS</td><td><code>marketflow-dev-pg</code> (PostgreSQL 16). Stores users, partners, layouts, campaigns, pooled mailings, pipelines, widgets, runs, lineage, DBM reports, and approvals.</td></tr>
        <tr><td class="key-col">Acxiom RDS</td><td><code>leadflow-db</code> (PostgreSQL 16). Isolates external USPS CASS reference, NCOA movers, global/client suppressions, state exclusions, and FMG Seed/Decoy addresses.</td></tr>
        <tr><td class="key-col">5 Amazon S3 buckets</td><td><code>landing</code> (inbox/staged), <code>raw</code> (immutable uploads), <code>outputs</code> (mail/reject CSVs, Parquet checkpoints, PDFs), <code>reference</code> (dynamic CASS/NCOA), <code>seed-decoy</code> (FMG seeds).</td></tr>
        <tr><td class="key-col">ElastiCache Redis &amp; SQS</td><td>Redis queues Celery tasks from FastAPI and Beat; SQS captures S3 <code>ObjectCreated</code> events for zero-touch partner auto-intake.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">AI/ML engines and verified 1M-row capacity</h2>
    <p>Four integrated models power scoring and hygiene: <code>marketflow-propensity-v1</code> (Logistic Propensity), <code>HistGradientBoosting</code> (400k rows, <code>ROC-AUC 0.8443</code>), Beta <code>IsolationForest</code> Anomaly Guardrail (<code>F1 0.9524</code>), and Beta <code>TF-IDF</code> Fuzzy CASS Repair (<code>92.5%</code> accuracy). On live AWS ECS, <code>1,000,000</code> rows (<code>ALLY_1M_DEMO_2026</code> / Job #467) completed core Polars execution in <code>51.74s</code> and full end-to-end persistence in <code>297.17s</code>.</p>

    <h2 class="sec-title">Security, encryption and observability</h2>
    <p>Security Groups enforce least-privilege chaining (<code>ALB-SG &rarr; ECS-SG &rarr; Data-SG</code>) with zero public database access (SSM Bastion for private pgAdmin tunneling). PII fields in <code>record_lineage</code> are Fernet-encrypted at rest and role-masked for <code>ANALYST</code> and <code>READ_ONLY</code>. AWS Secrets Manager injects credentials, KMS encrypts storage, and CloudWatch collects logs.</p>
  </div>
  <div class="page-footer">
    <span>MarketFlow &nbsp;/&nbsp; Architecture</span>
    <span class="page-num">02</span>
  </div>
</div>

<!-- PAGE 3 -->
<div class="page">
  <div class="page-header">
    <div class="brand">MarketFlow</div>
    <div class="doc-tag">Architecture</div>
  </div>
  <div class="page-body">
    <h1 class="title">Pipeline stages and widgets</h1>
    <p class="subtitle">MarketFlow executes pipelines in <strong>100% node-by-node visual order</strong> (<code>sorted(nodes_json, key=order)</code>) across 18 core widgets, 2 Beta AI widgets, and custom Python/SQL widgets. Nodes 1 and 2 are locked at intake.</p>

    <h2 class="sec-title">Prepare the file and verify addresses</h2>
    <table>
      <tbody>
        <tr><td class="key-col">1 File upload (Locked)</td><td>Verifies extension, size, UTF-8/delimiter, column count, and SHA-256 duplicate guard before staging.</td></tr>
        <tr><td class="key-col">2 File standardisation (Locked)</td><td>Maps partner headers via active Partner Layout (with AI Auto-Map support) into canonical fields.</td></tr>
        <tr><td class="key-col">19 Beta AI anomaly guardrail</td><td><code>IsolationForest</code> scores intake batches and flags synthetic/bot rows (<code>AI_ANOMALY_RISK_HIGH</code>).</td></tr>
        <tr><td class="key-col">3 Client rules</td><td>Applies ZIP5, US state, age range, required-field, and junk-token validation rules (<code>VAL_*</code>).</td></tr>
        <tr><td class="key-col">4 Address hygiene (CASS)</td><td>Standardizes streets to USPS format, appends ZIP+4, and checks DPV deliverability against Acxiom + S3.</td></tr>
        <tr><td class="key-col">5 Post-hygiene audit (NCOA)</td><td>Applies National Change of Address mover updates from Acxiom RDS + S3 <code>ncoa/</code> overlay.</td></tr>
        <tr><td class="key-col">20 Beta AI fuzzy CASS</td><td><code>TF-IDF</code> cosine similarity repairs misspelled street names and suffixes after CASS.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Build and match the campaign audience</h2>
    <table>
      <tbody>
        <tr><td class="key-col">6 Media link</td><td>Attaches creative and offer metadata (<code>offer_code</code>) from the selected active campaign.</td></tr>
        <tr><td class="key-col">7 Universe assembly</td><td>Combines incoming records with the configured campaign universe context.</td></tr>
        <tr><td class="key-col">8 Member match</td><td>Identifies existing bank customers from Company CRM records (<code>is_existing_customer</code>).</td></tr>
        <tr><td class="key-col">9 Prospect/member split</td><td>Filters to <code>ALL</code>, <code>PROSPECT_ONLY</code>, or <code>MEMBER_ONLY</code> based on campaign strategy.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Apply suppression and deduplication</h2>
    <table>
      <tbody>
        <tr><td class="key-col">10 Global drops</td><td>Applies shared safeguards including do-not-mail and deceased-person lists from Acxiom RDS.</td></tr>
        <tr><td class="key-col">11 State filter</td><td>Enforces regulatory product-state exclusions and campaign licensed <code>allowed_states</code>.</td></tr>
        <tr><td class="key-col">12 Deduplication</td><td>Runs <code>STRICT</code> (<code>1-Mail-Per-Roof</code> household merge) or relaxed individual deduplication (<code>DEDUPE_*</code>).</td></tr>
        <tr><td class="key-col">13 Client suppression</td><td>Applies partner CRM exclusion lists and prior-responder suppression rules.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Select, verify and deliver</h2>
    <table>
      <tbody>
        <tr><td class="key-col">14 Seed / decoy QA</td><td>Injects FMG Seed/Decoy postal addresses merged from Acxiom RDS and S3 <code>seed-decoy</code>.</td></tr>
        <tr><td class="key-col">15 Selection &amp; AI propensity</td><td>Applies <code>control_holdout_pct</code>, ranks by AI propensity, and enforces <code>max_mail_qty</code> cap.</td></tr>
        <tr><td class="key-col">16–18 Output &amp; QC</td><td>Assigns Spoken Keys (<code>MF-000001</code>), runs Fulfilment QC, and writes Mail/Rejects CSVs + PDFs.</td></tr>
      </tbody>
    </table>
  </div>
  <div class="page-footer">
    <span>MarketFlow &nbsp;/&nbsp; Architecture</span>
    <span class="page-num">03</span>
  </div>
</div>

<!-- PAGE 4 -->
<div class="page">
  <div class="page-header">
    <div class="brand">MarketFlow</div>
    <div class="doc-tag">Architecture</div>
  </div>
  <div class="page-body">
    <h1 class="title">Configuration, governance and delivery</h1>
    <p class="subtitle">A published pipeline connects each partner's file layout, active campaign rules, widget versions, and reference overlays. Every job links these choices to full row-level lineage and deliverables.</p>

    <h2 class="sec-title">From configuration to publication</h2>
    <table>
      <thead>
        <tr><th>Component</th><th>Design responsibility</th></tr>
      </thead>
      <tbody>
        <tr><td class="key-col">Pipeline Designer</td><td>Operations arranges widgets visually, configures per-node thresholds/settings, validates dependencies, and publishes partner-scoped versions.</td></tr>
        <tr><td class="key-col">Widget Registry</td><td>Authorized users author reusable Python (AST-sandboxed <code>polars</code>/<code>re</code>/<code>math</code>/<code>datetime</code>) and read-only SQL (<code>SELECT</code>/<code>WITH</code>) widgets, or archive/delete custom widgets.</td></tr>
        <tr><td class="key-col">Rules Sandbox</td><td>Evaluates draft rules and tolerance thresholds in memory against historical runs without mutating production DB tables or S3 outputs.</td></tr>
        <tr><td class="key-col">Campaign Governance</td><td>Enforces <code>ACTIVE</code>-only selection, <code>end_date &gt;= start_date</code>, cumulative target caps, budgets, and control holdout percentages.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Quality review, Maker-Checker and traceability</h2>
    <p>Each executed node records input, pass, and drop counts plus a stage <code>.parquet</code> checkpoint in S3. If a stage's rejection percentage breaches its configured <code>stop_pct</code>, the pipeline pauses cleanly in <code>NEEDS_REVIEW</code>. Operations (<code>DATA_OPS</code>) can reject the file back to the partner or request an override; a second independent user (<code>ADMIN</code>) must approve in <code>/approvals</code> to resume execution from that exact checkpoint.</p>
    <p>Row-level lineage preserves per-record stage trails and reason codes (<code>VAL_*</code>, <code>SUPP_*</code>, <code>DEDUPE_*</code>, <code>SEL_*</code>) with paginated inspection in Run Detail and DBM Reports.</p>

    <h2 class="sec-title">Deliverables and outputs</h2>
    <table>
      <thead>
        <tr><th>Deliverable</th><th>Purpose &amp; Role Behavior</th></tr>
      </thead>
      <tbody>
        <tr><td class="key-col">Accepted Mail CSV</td><td>Final mailable audience with USPS ZIP+4, Spoken Key, Offer Code, and Seeds (role-based PII masking applied on download).</td></tr>
        <tr><td class="key-col">Rejects With Reasons CSV</td><td>Every excluded record paired with its deciding stage and human-readable <code>reject_reason_code</code>.</td></tr>
        <tr><td class="key-col">Compliance &amp; Seed PDFs</td><td>Signed <code>compliance_certificate.pdf</code> and <code>seed_decoy_qa_report.pdf</code> generated via <code>fpdf2</code>.</td></tr>
        <tr><td class="key-col">DBM Report &amp; SES Email</td><td>Automated DBM Team report with stage funnel, AI conversion predictions, and Amazon SES email notification.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Deployment and offline parity</h2>
    <p>Container images for backend (API/Worker/Beat) and frontend (Nginx SPA) are pushed to Amazon ECR and rolled out to ECS Fargate behind the ALB with zero downtime, backed by Terraform IaC in <code>infra/terraform/</code>. The entire stack also runs identically offline using SQLite + <code>STORAGE_BACKEND=local</code> and is verified by 300 Playwright E2E tests and backend <code>pytest</code> suites.</p>
  </div>
  <div class="page-footer">
    <span>MarketFlow &nbsp;/&nbsp; Architecture</span>
    <span class="page-num">04</span>
  </div>
</div>
