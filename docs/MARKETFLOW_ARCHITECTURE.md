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
    font-size: 9.4pt;
    line-height: 1.48;
  }
  .page {
    width: 210mm;
    min-height: 297mm;
    padding: 12mm 16mm 12mm 16mm;
    border-top: 4px solid #1d4ed8;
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
    margin-bottom: 12px;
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
    color: #1d4ed8;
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
    margin-top: 10px;
    font-size: 8.2pt;
    color: #475569;
  }
  .page-num {
    font-weight: 700;
    color: #1d4ed8;
  }
  h1.title {
    font-size: 20.5pt;
    font-weight: 800;
    color: #0f2942;
    margin: 0 0 6px 0;
    line-height: 1.15;
  }
  .subtitle {
    font-size: 9.8pt;
    color: #475569;
    margin: 0 0 12px 0;
  }
  h2.sec-title {
    font-size: 11.2pt;
    font-weight: 700;
    color: #1d4ed8;
    margin: 12px 0 5px 0;
  }
  p {
    margin: 0 0 7px 0;
    color: #334155;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 4px 0 10px 0;
    font-size: 8.5pt;
  }
  th {
    background-color: #0f2942;
    color: #ffffff;
    text-align: left;
    padding: 5.5px 9px;
    font-weight: 700;
    border: none;
  }
  td {
    padding: 5px 9px;
    border-bottom: 1px solid #e2e8f0;
    vertical-align: top;
  }
  tr:nth-child(even) td {
    background-color: #eff6ff;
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
  code {
    background: #eff6ff;
    color: #1e3a8a;
    padding: 1px 4px;
    border-radius: 3px;
    font-size: 8.2pt;
  }
  .mermaid {
    margin: 6px 0 10px 0;
  }
  .mermaid svg {
    width: 100% !important;
    max-width: 100% !important;
    max-height: 365px !important;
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
    <h1 class="title">MarketFlow AWS &amp; System Architecture</h1>
    <p class="subtitle">MarketFlow is LBG's enterprise direct-mail operations, postal hygiene, and AI governance platform. It decouples interactive web requests from high-volume Polars batch execution across private AWS VPC subnets.</p>

```mermaid
flowchart TB
    U["User Browser\nReact 18 + TypeScript SPA"] -->|HTTP / HTTPS| ALB["Application Load Balancer\nmarketflow-dev-alb (Public Subnets)"]
    ALB -->|"/* UI Routes"| FE["ECS: Frontend\nNginx SPA (:80)"]
    ALB -->|"/api/* · /docs · /health"| API["ECS: FastAPI Service (:8000)"]

    subgraph ECS["Amazon ECS Fargate (marketflow-dev-cluster · Private Subnets)"]
        FE
        API
        BEAT["ECS: Celery Beat\n(60s SQS Poller)"]
        WRK["ECS: Celery + Polars Worker"]
    end

    API -->|Dispatch job| REDIS[("ElastiCache Redis (:6379)")]
    SQS["Amazon SQS:\ns3-intake-events"] --> BEAT -->|Auto-intake task| REDIS
    REDIS -->|Dequeue run| WRK
    API -->|Config, RBAC &amp; status| CRM[("Company CRM RDS:\nmarketflow-dev-pg")]
    WRK -->|Metrics &amp; lineage| CRM
    WRK -->|CASS, NCOA &amp; Seeds| ACX[("Acxiom RDS:\nleadflow-db")]
    API -->|Raw file upload| S3["5 Amazon S3 Buckets:\nlanding · raw · outputs · reference · seed-decoy"]
    WRK -->|Inputs, checkpoints &amp; PDFs| S3
    WRK -->|DBM notifications| SES["Amazon SES"]
```

    <h2 class="sec-title">End-to-end execution flow &amp; architectural rationale</h2>
    <p><strong>1. Public ingress &amp; private VPC isolation:</strong> All browser and API traffic enters through <code>marketflow-dev-alb</code> in public subnets. Using VPC internal <code>local</code> routing and <code>awsvpc</code> ENI target groups, the ALB forwards SPA routes to Nginx (<code>:80</code>) and API calls to FastAPI (<code>:8000</code>) without exposing any container or database to the internet.</p>
    <p><strong>2. Async queue decoupling:</strong> With <code>USE_CELERY_DISPATCH=true</code>, FastAPI validates permissions, persists the raw file to S3, creates a <code>QUEUED</code> job in <code>marketflow-dev-pg</code>, and pushes the task ID to ElastiCache Redis. This returns <code>201 Created</code> in milliseconds so 50k–1M row jobs never hit ALB <code>504</code> timeouts.</p>
    <p><strong>3. High-throughput processing &amp; Dual-RDS isolation:</strong> The Celery worker pulls the job, merges external postal/compliance data from Acxiom RDS (<code>leadflow-db</code>) and S3 reference overlays, runs the vectorized Polars pipeline, writes CSV/Parquet/PDF deliverables to S3, and sends DBM reports via Amazon SES.</p>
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
    <h1 class="title">Compute services, data stores &amp; security</h1>
    <p class="subtitle">Provisioned via Terraform IaC in <code>ap-southeast-2</code>, the platform separates stateless web/API tiers from stateful PostgreSQL 16 databases, Redis queues, and a 5-bucket S3 data lake.</p>

    <h2 class="sec-title">ECS Fargate microservices</h2>
    <table>
      <thead>
        <tr><th>Service</th><th>Sizing &amp; Architectural Role</th></tr>
      </thead>
      <tbody>
        <tr><td class="key-col">marketflow-dev-api</td><td><code>1024 CPU / 2048 MB</code>. FastAPI REST server handling JWT auth, 4-role RBAC, intake pre-checks, campaign/pipeline CRUD, Rules Sandbox dry-runs, and Celery task dispatch.</td></tr>
        <tr><td class="key-col">marketflow-dev-worker</td><td><code>1024 CPU / 4096 MB</code> (<code>12 GB</code> for 1M runs). Celery prefork worker executing Polars transformations, ML scoring, Parquet checkpoints, PDF certificates, and SES mail.</td></tr>
        <tr><td class="key-col">marketflow-dev-beat</td><td><code>256 CPU / 512 MB</code>. Lightweight scheduler polling <code>marketflow-dev-s3-intake-events</code> (SQS) every 60 seconds for hands-free partner file drops in S3.</td></tr>
        <tr><td class="key-col">marketflow-dev-frontend</td><td><code>256 CPU / 512 MB</code>. Nginx container serving the React 18 + TypeScript + Vite SPA inside private subnets behind the ALB.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Dual-RDS separation &amp; 5-bucket S3 data lake</h2>
    <table>
      <thead>
        <tr><th>Store</th><th>Identifier &amp; Purpose</th></tr>
      </thead>
      <tbody>
        <tr><td class="key-col">Company CRM RDS</td><td><code>marketflow-dev-pg</code> (PostgreSQL 16). Owns operational state: <code>users</code>, <code>partners</code>, <code>partner_layouts</code>, <code>campaigns</code>, <code>partner_pipelines</code>, <code>runs</code>, <code>record_lineage</code>, <code>dbm_job_reports</code>, and <code>approvals</code>.</td></tr>
        <tr><td class="key-col">Acxiom Reference RDS</td><td><code>leadflow-db</code> (PostgreSQL 16). Isolates third-party compliance data: USPS CASS address reference, NCOA movers, global/client suppressions, state exclusions, and FMG Seed/Decoy addresses.</td></tr>
        <tr><td class="key-col">5 Amazon S3 Buckets</td><td><code>landing</code> (partner inbox &amp; staged files), <code>raw</code> (immutable raw CSVs), <code>outputs</code> (mail/reject CSVs, Parquet checkpoints, PDFs), <code>reference</code> (dynamic CASS/NCOA), <code>seed-decoy</code> (FMG seeds).</td></tr>
        <tr><td class="key-col">Redis &amp; SQS</td><td>ElastiCache Redis queues Celery tasks from API and Beat; SQS captures S3 <code>ObjectCreated</code> events so partner drops trigger automated runs without manual uploads.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Zero-trust networking, PII encryption &amp; verified scale</h2>
    <p>Security Groups chain strictly from edge to data (<code>ALB-SG &rarr; ECS-SG &rarr; Data-SG</code>), ensuring ports <code>5432</code> and <code>6379</code> are reachable only from ECS tasks and the SSM Bastion. Sensitive PII in <code>record_lineage</code> is Fernet AES-encrypted at rest and masked for <code>ANALYST</code> and <code>READ_ONLY</code> roles. On live AWS ECS, Campaign <code>ALLY_1M_DEMO_2026</code> (Job #467, <code>1,000,000</code> rows) completed core Polars execution in <code>51.74s</code> and full end-to-end processing in <code>297.17s</code>.</p>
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
    <h1 class="title">100% visual-order pipeline &amp; AI/ML stages</h1>
    <p class="subtitle">Unlike rigid stage-locked systems, MarketFlow executes nodes in exact top-to-bottom visual order (<code>for node in sorted(nodes_json, key=order)</code>) using Polars + Apache Arrow, while locking Stage 1 intake gates.</p>

    <h2 class="sec-title">Intake, validation &amp; postal hygiene</h2>
    <table>
      <tbody>
        <tr><td class="key-col">1 File upload (Locked)</td><td>Validates file extension, byte limit, UTF-8/delimiter, column count, and SHA-256 duplicate checksum before staging.</td></tr>
        <tr><td class="key-col">2 File standardisation (Locked)</td><td>Maps partner CSV/XLSX headers via active Partner Layout (or AI Auto-Map) into canonical <code>Utf8</code> columns.</td></tr>
        <tr><td class="key-col">19 Beta AI anomaly guardrail</td><td><code>IsolationForest</code> (<code>F1 = 0.9524</code>) flags synthetic/bot batches (<code>AI_ANOMALY_RISK_HIGH</code>) before downstream processing.</td></tr>
        <tr><td class="key-col">3 Client rules</td><td>Vectorized checks for required fields, ZIP5, US state, age range, and junk tokens (<code>VAL_INVALID_ZIP</code>, <code>VAL_JUNK_VALUE</code>, etc.).</td></tr>
        <tr><td class="key-col">4 Address hygiene (CASS)</td><td>Standardizes streets to USPS format, appends ZIP+4, and verifies DPV deliverability against Acxiom RDS + S3 <code>cass/</code>.</td></tr>
        <tr><td class="key-col">5 Post-hygiene audit (NCOA)</td><td>Applies National Change of Address mover updates from Acxiom RDS + S3 <code>ncoa/</code> overlay.</td></tr>
        <tr><td class="key-col">20 Beta AI fuzzy CASS</td><td><code>TF-IDF</code> cosine similarity (<code>92.5%</code> accuracy) repairs misspelled street names and suffixes post-CASS.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Audience linking, matching &amp; suppression</h2>
    <table>
      <tbody>
        <tr><td class="key-col">6 Media link &amp; 7 Universe</td><td>Attaches campaign <code>offer_code</code> and merges incoming records with the configured campaign universe.</td></tr>
        <tr><td class="key-col">8 Member match &amp; 9 Split</td><td>Identifies existing CRM customers and filters to <code>ALL</code>, <code>PROSPECT_ONLY</code>, or <code>MEMBER_ONLY</code>.</td></tr>
        <tr><td class="key-col">10 Global &amp; 11 State filter</td><td>Drops DNC/deceased records and enforces regulatory product-state bans + campaign licensed <code>allowed_states</code>.</td></tr>
        <tr><td class="key-col">12 Deduplication</td><td>Runs <code>STRICT</code> (<code>1-Mail-Per-Roof</code> household merge) or relaxed individual deduplication (<code>DEDUPE_*</code>).</td></tr>
        <tr><td class="key-col">13 Client suppression</td><td>Applies JIT CRM exclusion lists and prior-responder suppression rules.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Selection, AI propensity &amp; fulfilment output</h2>
    <table>
      <tbody>
        <tr><td class="key-col">14 Seed / decoy QA</td><td>Injects FMG Seed/Decoy QA postal addresses merged from Acxiom RDS and S3 <code>marketflow-dev-seed-decoy</code>.</td></tr>
        <tr><td class="key-col">15 Selection &amp; AI propensity</td><td>Applies <code>control_holdout_pct</code>, scores with <code>marketflow-propensity-v1</code> &amp; <code>HistGradientBoosting</code> (<code>ROC-AUC 0.8443</code>), and caps at <code>max_mail_qty</code>.</td></tr>
        <tr><td class="key-col">16–18 Spoken key, QC &amp; Output</td><td>Assigns Spoken Keys (<code>MF-000001</code>), runs Fulfilment QC, and writes Mail/Rejects CSVs + PDFs.</td></tr>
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
    <h1 class="title">Configuration, governance &amp; delivery</h1>
    <p class="subtitle">Every published pipeline unifies a partner's column layout, active campaign budget/state controls, custom widget logic, and tolerance thresholds into an auditable, repeatable release.</p>

    <h2 class="sec-title">Design-time configuration &amp; extensibility</h2>
    <table>
      <thead>
        <tr><th>Platform Module</th><th>Architectural Responsibility</th></tr>
      </thead>
      <tbody>
        <tr><td class="key-col">Pipeline Designer</td><td>Interactive zoom/pan flowchart where DataOps arranges widgets, tunes per-node settings, validates dependencies, and publishes partner-scoped versions.</td></tr>
        <tr><td class="key-col">Widget Registry &amp; Sandboxes</td><td>Supports custom Python (AST-sandboxed <code>polars</code>/<code>re</code>/<code>math</code>/<code>datetime</code>, blocking <code>os</code>/<code>open</code>/<code>eval</code>) and read-only SQL (<code>SELECT</code>/<code>WITH</code>) widgets without redeploying containers.</td></tr>
        <tr><td class="key-col">Rules Sandbox</td><td>Dry-runs draft rules and tolerance thresholds in memory against historical S3 raw files without mutating production RDS tables or outputs.</td></tr>
        <tr><td class="key-col">Campaign Governance</td><td>Enforces <code>ACTIVE</code>-only campaign selection across Intake/Upload, <code>end_date &gt;= start_date</code>, volume caps, <code>$0.65</code>/piece spend tracking, and control holdouts.</td></tr>
      </tbody>
    </table>

    <h2 class="sec-title">Maker-Checker circuit breakers &amp; checkpointing</h2>
    <p>As each node completes, the worker records input, pass, and rejection counts alongside a stage <code>.parquet</code> checkpoint in S3. If a stage's rejection percentage breaches its configured <code>stop_pct</code>, execution halts safely in <code>NEEDS_REVIEW</code> instead of mailing corrupted data.</p>
    <p>An operator (<code>DATA_OPS</code>) can either reject the file back to the partner or request an override; a second independent user (<code>ADMIN</code>) must approve in <code>/approvals</code> to resume the job directly from its saved Parquet checkpoint.</p>

    <h2 class="sec-title">Deliverables, reporting &amp; deployment parity</h2>
    <table>
      <thead>
        <tr><th>Output / Capability</th><th>Purpose &amp; Operational Guarantee</th></tr>
      </thead>
      <tbody>
        <tr><td class="key-col">Accepted &amp; Rejects CSVs</td><td><code>final_mail_file.csv</code> (with ZIP+4, Spoken Key, Offer Code, Seeds) and <code>rejects_with_reasons.csv</code>, with role-based PII masking applied at download.</td></tr>
        <tr><td class="key-col">Compliance &amp; Seed PDFs</td><td><code>compliance_certificate.pdf</code> and <code>seed_decoy_qa_report.pdf</code> generated via <code>fpdf2</code> for audit sign-off.</td></tr>
        <tr><td class="key-col">DBM Reports &amp; SES</td><td>Automated DBM Team portal with search/verification filters, AI/ML conversion tables, and Amazon SES email delivery.</td></tr>
        <tr><td class="key-col">Cloud &amp; Local Parity</td><td>Deployed via ECR/ECS rolling updates and Terraform IaC; runs identically offline with SQLite + <code>STORAGE_BACKEND=local</code> (verified by 300 Playwright E2E tests).</td></tr>
      </tbody>
    </table>
  </div>
  <div class="page-footer">
    <span>MarketFlow &nbsp;/&nbsp; Architecture</span>
    <span class="page-num">04</span>
  </div>
</div>
