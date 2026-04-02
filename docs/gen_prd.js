"use strict";
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, HeadingLevel, BorderStyle, WidthType,
  ShadingType, VerticalAlign, PageNumber, LevelFormat, PageBreak,
  ExternalHyperlink
} = require("docx");
const fs = require("fs");

// ─── Palette ────────────────────────────────────────────────────────────────
const NAVY     = "0F3460";
const RED      = "E94560";
const PURPLE   = "533483";
const WHITE    = "FFFFFF";
const LIGHT_BG = "EEF2FF";
const RED_BG   = "FFF0F2";
const GREEN_BG = "F0FFF4";
const AMBER_BG = "FFFBEB";
const ROW_ALT  = "F8F9FA";
const BORDER_C = "D0D5DD";
const BODY_FONT = "Calibri";

// ─── Width constants (US Letter, 1" margins) ────────────────────────────────
const PAGE_W  = 12240;  // US Letter
const PAGE_H  = 15840;
const MARGIN  = 1080;   // 0.75 inch
const CONTENT = PAGE_W - MARGIN * 2;  // 10080

// ─── Helpers ─────────────────────────────────────────────────────────────────
const border = (color = BORDER_C) => ({ style: BorderStyle.SINGLE, size: 1, color });
const borders = (c = BORDER_C) => ({ top: border(c), bottom: border(c), left: border(c), right: border(c) });
const noBorder = () => ({ style: BorderStyle.NIL, size: 0, color: WHITE });
const noBorders = () => ({ top: noBorder(), bottom: noBorder(), left: noBorder(), right: noBorder() });

const run = (text, opts = {}) => new TextRun({
  text, font: BODY_FONT,
  size: opts.size || 20,        // 10pt default
  bold: opts.bold || false,
  italics: opts.italic || false,
  color: opts.color || "1A1A2E",
  ...opts
});

const para = (children, opts = {}) => new Paragraph({
  children: Array.isArray(children) ? children : [children],
  spacing: { before: opts.before || 0, after: opts.after || 80 },
  alignment: opts.align || AlignmentType.LEFT,
  ...opts
});

const spacer = (pt = 6) => para([run("")], { before: pt * 20, after: 0 });

// Heading with red underline bar achieved via bottom border
const sectionHeading = (text) => new Paragraph({
  children: [new TextRun({ text, font: BODY_FONT, size: 26, bold: true, color: NAVY })],
  spacing: { before: 240, after: 100 },
  border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: RED, space: 2 } }
});

const h3 = (text) => new Paragraph({
  children: [new TextRun({ text, font: BODY_FONT, size: 22, bold: true, color: NAVY })],
  spacing: { before: 160, after: 60 }
});

const bullet = (text, bold_prefix = "") => new Paragraph({
  numbering: { reference: "bullets", level: 0 },
  children: bold_prefix
    ? [new TextRun({ text: bold_prefix, font: BODY_FONT, size: 20, bold: true, color: "1A1A2E" }),
       new TextRun({ text, font: BODY_FONT, size: 20, color: "1A1A2E" })]
    : [new TextRun({ text, font: BODY_FONT, size: 20, color: "1A1A2E" })],
  spacing: { before: 40, after: 40 }
});

// Simple shaded cell
const cell = (children, opts = {}) => new TableCell({
  children: Array.isArray(children) ? children : [children],
  borders: opts.noBorder ? noBorders() : borders(opts.borderColor || BORDER_C),
  shading: opts.fill ? { fill: opts.fill, type: ShadingType.CLEAR } : undefined,
  width: opts.width ? { size: opts.width, type: WidthType.DXA } : undefined,
  columnSpan: opts.span || 1,
  verticalAlign: opts.vAlign || VerticalAlign.TOP,
  margins: { top: 100, bottom: 100, left: 140, right: 140 }
});

const hCell = (text, opts = {}) => cell(
  [para([run(text, { bold: true, color: WHITE, size: opts.size || 19 })], { before: 0, after: 0 })],
  { fill: opts.fill || NAVY, width: opts.width, borderColor: opts.fill || NAVY }
);

const bodyCell = (children, opts = {}) => cell(
  Array.isArray(children) ? children : [typeof children === "string"
    ? para([run(children, opts.runOpts || {})], { before: 0, after: 0 })
    : children],
  opts
);

// ─── Colored callout paragraph ───────────────────────────────────────────────
const callout = (label, text, color = NAVY, bg = LIGHT_BG) => new Paragraph({
  children: [
    new TextRun({ text: label + "  ", font: BODY_FONT, size: 20, bold: true, color }),
    new TextRun({ text, font: BODY_FONT, size: 20, color: "1A1A2E" })
  ],
  shading: { fill: bg, type: ShadingType.CLEAR },
  border: { left: { style: BorderStyle.SINGLE, size: 16, color, space: 8 } },
  spacing: { before: 80, after: 80 },
  indent: { left: 180 }
});

// ─── Cover block (shaded header) ─────────────────────────────────────────────
const coverBlock = () => [
  new Paragraph({
    children: [new TextRun({ text: "PRODUCT REQUIREMENTS DOCUMENT", font: BODY_FONT, size: 18, bold: true, color: WHITE, allCaps: true })],
    shading: { fill: NAVY, type: ShadingType.CLEAR },
    spacing: { before: 200, after: 0 },
    indent: { left: 200, right: 200 }
  }),
  new Paragraph({
    children: [new TextRun({ text: "Dependency Mapping Tool", font: BODY_FONT, size: 52, bold: true, color: WHITE })],
    shading: { fill: NAVY, type: ShadingType.CLEAR },
    spacing: { before: 0, after: 0 },
    indent: { left: 200, right: 200 }
  }),
  new Paragraph({
    children: [new TextRun({ text: "Graph-Driven Observability, Resiliency, Testing & Chaos Engineering", font: BODY_FONT, size: 22, color: "B0C4DE", italics: true })],
    shading: { fill: NAVY, type: ShadingType.CLEAR },
    spacing: { before: 60, after: 0 },
    indent: { left: 200, right: 200 }
  }),
  new Paragraph({
    children: [],
    shading: { fill: RED, type: ShadingType.CLEAR },
    spacing: { before: 0, after: 0 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: RED } }
  }),
  spacer(4),
  // Metadata row as a no-border table
  new Table({
    width: { size: CONTENT, type: WidthType.DXA },
    columnWidths: [CONTENT / 4, CONTENT / 4, CONTENT / 4, CONTENT / 4],
    rows: [new TableRow({ children: [
      bodyCell([para([run("Version", { bold: true, size: 18, color: "999999" }), run("  v1.0", { size: 18, color: "555555" })], { before: 0, after: 0 })], { noBorder: true, width: CONTENT / 4 }),
      bodyCell([para([run("Date", { bold: true, size: 18, color: "999999" }), run("  March 2026", { size: 18, color: "555555" })], { before: 0, after: 0 })], { noBorder: true, width: CONTENT / 4 }),
      bodyCell([para([run("Status", { bold: true, size: 18, color: "999999" }), run("  Draft for Review", { size: 18, color: "555555" })], { before: 0, after: 0 })], { noBorder: true, width: CONTENT / 4 }),
      bodyCell([para([run("Owner", { bold: true, size: 18, color: "999999" }), run("  Platform / SRE", { size: 18, color: "555555" })], { before: 0, after: 0 })], { noBorder: true, width: CONTENT / 4 }),
    ]})],
  }),
];

// ─── Problem table ────────────────────────────────────────────────────────────
const problemTable = () => new Table({
  width: { size: CONTENT, type: WidthType.DXA },
  columnWidths: [3400, 3800, 2880],
  rows: [
    new TableRow({ children: [
      hCell("Problem", { width: 3400 }),
      hCell("Current State", { width: 3800 }),
      hCell("Business Impact", { width: 2880 }),
    ]}),
    ...[
      ["Architecture knowledge in silos", "Tribal knowledge; stale diagrams; no queryable map of dependencies", "Slow onboarding · risky deployments"],
      ["Incident root cause is guesswork", "Engineers manually cross-check logs across 10+ functions and 5 tables", "MTTI ~45 min per incident"],
      ["Change impact is unknown", "No way to calculate blast radius before deploying a change", "Outages from missed downstream effects"],
      ["Test scope based on intuition", "Full suite runs on every PR regardless of change; coverage gaps persist", "Wasted CI time · missed regressions"],
      ["Chaos tests lack structure", "Ad-hoc targets; no pre-defined hypotheses; catalogue goes stale", "False confidence in resilience"],
    ].map((row, i) => new TableRow({ children: [
      bodyCell(row[0], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 3400, runOpts: { bold: true, size: 19 } }),
      bodyCell(row[1], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 3800, runOpts: { size: 19 } }),
      bodyCell(row[2], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 2880, runOpts: { size: 19, color: "C62828" } }),
    ]}))
  ]
});

// ─── Why existing tools fail (compact) ───────────────────────────────────────
const existingToolsTable = () => new Table({
  width: { size: CONTENT, type: WidthType.DXA },
  columnWidths: [2200, 3200, 4680],
  rows: [
    new TableRow({ children: [
      hCell("Tool", { width: 2200 }),
      hCell("What It Does", { width: 3200 }),
      hCell("Gap", { width: 4680 }),
    ]}),
    ...[
      ["CloudWatch / APM",     "Metrics, logs, alarms",              "Tells you what is failing — not why across service boundaries"],
      ["AWS X-Ray / Tracing",  "Latency profiling, request traces",  "Only captures exercised paths; cannot model dark paths or counterfactuals"],
      ["Terraform / IaC",      "Infrastructure provisioning",        "No application-level deps, no relationship semantics, not runtime-queryable"],
      ["Architecture Diagrams","Visual overview at a point in time", "Goes stale immediately; not machine-queryable; cannot feed into pipelines"],
      ["Service Mesh",         "Network-layer HTTP/gRPC visibility",  "Irrelevant for serverless — most dependencies are event-driven, not network calls"],
    ].map((row, i) => new TableRow({ children: [
      bodyCell(row[0], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 2200, runOpts: { bold: true, size: 19 } }),
      bodyCell(row[1], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 3200, runOpts: { size: 19 } }),
      bodyCell(row[2], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 4680, runOpts: { size: 19, color: "C62828" } }),
    ]}))
  ]
});

// ─── Use case 2x2 table ───────────────────────────────────────────────────────
const useCaseTable = () => {
  const uc = (emoji, title, fillColor, points) => new TableCell({
    children: [
      para([run(emoji + "  " + title, { bold: true, size: 22, color: NAVY })], { before: 0, after: 80 }),
      ...points.map(p => bullet(p))
    ],
    shading: { fill: fillColor, type: ShadingType.CLEAR },
    borders: borders(BORDER_C),
    width: { size: CONTENT / 2, type: WidthType.DXA },
    margins: { top: 140, bottom: 140, left: 180, right: 180 },
    numbering: undefined
  });
  return new Table({
    width: { size: CONTENT, type: WidthType.DXA },
    columnWidths: [CONTENT / 2, CONTENT / 2],
    rows: [
      new TableRow({ children: [
        uc("🔍", "Observability", LIGHT_BG, [
          "Root cause traversal from any symptom",
          "Ranked probable causes with relevance score",
          "Live health overlay on topology graph",
          "MTTI reduction from ~45 min → ~5 min"
        ]),
        uc("🛡️", "Resiliency", RED_BG, [
          "Blast radius calculation before any change",
          "Single point of failure identification",
          "Workflow resilience scoring",
          "Change risk classification (High / Low)"
        ])
      ]}),
      new TableRow({ children: [
        uc("🧪", "Testing & QA", GREEN_BG, [
          "Change-scoped test plans from the graph",
          "Regression risk scored by hop distance",
          "E2E paths derived from workflow nodes",
          "CI runtime reduced by ~67% per PR"
        ]),
        uc("💥", "Chaos Engineering", AMBER_BG, [
          "SPOF-based experiment candidate discovery",
          "Structured WHEN/GIVEN/EXPECT hypotheses",
          "Arch gap surfacing (missing DLQs, alarms)",
          "Living catalogue — auto-updates with code"
        ])
      ]})
    ]
  });
};

// ─── Metrics table ────────────────────────────────────────────────────────────
const metricsTable = () => new Table({
  width: { size: CONTENT, type: WidthType.DXA },
  columnWidths: [3600, 2200, 2200, 2080],
  rows: [
    new TableRow({ children: [
      hCell("Metric", { width: 3600 }),
      hCell("Without Tool", { width: 2200 }),
      hCell("With Tool", { width: 2200 }),
      hCell("Improvement", { width: 2080 }),
    ]}),
    ...[
      ["Mean Time to Identify (MTTI)",         "~45 min",       "~5 min",    "−89%"],
      ["Pre-deployment blast radius check",     "~20 min",       "~2 min",    "−90%"],
      ["Test plan generation for a PR",         "~2 hours",      "~5 min",    "−96%"],
      ["Chaos experiment planning",             "4–8 hours",     "~30 min",   "−94%"],
      ["CI pipeline runtime per PR",            "~12 min",       "~4 min",    "−67%"],
      ["Engineer onboarding to architecture",   "~2 weeks",      "~2 days",   "−80%"],
    ].map((row, i) => new TableRow({ children: [
      bodyCell(row[0], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 3600, runOpts: { size: 19 } }),
      bodyCell(row[1], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 2200, runOpts: { size: 19 } }),
      bodyCell(row[2], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 2200, runOpts: { size: 19 } }),
      bodyCell(row[3], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 2080, runOpts: { bold: true, size: 19, color: "2E7D32" } }),
    ]}))
  ]
});

// ─── Roadmap table ────────────────────────────────────────────────────────────
const roadmapTable = () => {
  const FILLS = [GREEN_BG, LIGHT_BG, AMBER_BG, "#F3E5F5"];
  const rows_data = [
    ["✅  Phase 1", "Foundation",         "Complete",    "Graph loaded · CLI + REST API + Web UI · Root cause & impact APIs · Live health overlay · Fault simulation"],
    ["🔲  Phase 2", "Pipeline Integration","30 days",    "GitHub Actions auto-records deployments · CI scoped test suggestions · PR blast-radius comment bot · Graph auto-refresh on merge"],
    ["🔲  Phase 3", "Alerting Integration","60 days",    "CloudWatch alarms auto-ingested via EventBridge · Slack /blame command · On-call auto-trigger on alert firing"],
    ["🔲  Phase 4", "Chaos Engineering",  "90 days",     "Chaos catalogue published · CHX-001–003 experiments executed · Missing DLQ/alarm gaps remediated · SPOF dashboard"],
  ];
  return new Table({
    width: { size: CONTENT, type: WidthType.DXA },
    columnWidths: [1900, 2000, 1400, 4780],
    rows: [
      new TableRow({ children: [
        hCell("Phase",       { width: 1900 }),
        hCell("Name",        { width: 2000 }),
        hCell("Timeline",    { width: 1400 }),
        hCell("Key Deliverables", { width: 4780 }),
      ]}),
      ...rows_data.map((row, i) => new TableRow({ children: [
        bodyCell(row[0], { fill: FILLS[i], width: 1900, runOpts: { bold: true, size: 19 } }),
        bodyCell(row[1], { fill: FILLS[i], width: 2000, runOpts: { bold: true, size: 19, color: NAVY } }),
        bodyCell(row[2], { fill: FILLS[i], width: 1400, runOpts: { size: 19 } }),
        bodyCell(row[3], { fill: FILLS[i], width: 4780, runOpts: { size: 19 } }),
      ]}))
    ]
  });
};

// ─── Chaos catalogue snapshot ─────────────────────────────────────────────────
const chaosTable = () => {
  const P_FILL = { P0: "#FFE4E8", P1: "#FFF0E8", P2: AMBER_BG, P3: ROW_ALT };
  const rows_data = [
    ["CHX-001", "common-layer",       "Corrupt deployment",        "P0", "All 10 Lambdas fail; all 4 workflows degrade simultaneously"],
    ["CHX-002", "task-executor",      "Lambda exception (no DLQ)", "P1", "Scheduled tasks lost silently; no user notification; no catch-up"],
    ["CHX-003", "Cognito User Pool",  "Token validation failure",  "P1", "All authenticated actions fail — chat, REST API, document upload"],
    ["CHX-004", "connections table",  "DynamoDB unavailable",      "P2", "Chat Flow broken for all users; REST API remains healthy"],
    ["CHX-005", "bedrock nova-micro", "API throttled",             "P2", "Chat responses fail; RAG path may fall back to nova-lite"],
    ["CHX-006", "WebSocket API",      "Mid-stream disconnect",     "P2", "In-flight streaming broken; test reconnection + message consistency"],
  ];
  return new Table({
    width: { size: CONTENT, type: WidthType.DXA },
    columnWidths: [1200, 2000, 2200, 780, 3900],
    rows: [
      new TableRow({ children: [
        hCell("ID",        { width: 1200 }),
        hCell("Target",    { width: 2000 }),
        hCell("Fault",     { width: 2200 }),
        hCell("Priority",  { width: 780 }),
        hCell("Expected Blast Radius", { width: 3900 }),
      ]}),
      ...rows_data.map((row) => new TableRow({ children: [
        bodyCell(row[0], { fill: P_FILL[row[3]], width: 1200,  runOpts: { bold: true, size: 18, color: NAVY } }),
        bodyCell(row[1], { fill: P_FILL[row[3]], width: 2000,  runOpts: { size: 18 } }),
        bodyCell(row[2], { fill: P_FILL[row[3]], width: 2200,  runOpts: { size: 18 } }),
        bodyCell(row[3], { fill: P_FILL[row[3]], width: 780,   runOpts: { bold: true, size: 18, color: row[3] === "P0" ? "#C62828" : row[3] === "P1" ? "#E65100" : "#8D6E00" } }),
        bodyCell(row[4], { fill: P_FILL[row[3]], width: 3900,  runOpts: { size: 18 } }),
      ]}))
    ]
  });
};

// ─── Document assembly ────────────────────────────────────────────────────────
const doc = new Document({
  numbering: {
    config: [{
      reference: "bullets",
      levels: [{ level: 0, format: LevelFormat.BULLET, text: "\u2022", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 480, hanging: 280 }, spacing: { before: 30, after: 30 } },
                 run: { font: "Arial", size: 20 } } }]
    }]
  },
  styles: {
    default: { document: { run: { font: BODY_FONT, size: 20, color: "1A1A2E" } } }
  },
  sections: [{
    properties: {
      page: {
        size: { width: PAGE_W, height: PAGE_H },
        margin: { top: MARGIN, right: MARGIN, bottom: MARGIN, left: MARGIN }
      }
    },
    headers: {
      default: new Header({ children: [
        new Paragraph({
          children: [
            new TextRun({ text: "DEPENDENCY MAPPING TOOL  |  PRD  |  CONFIDENTIAL DRAFT", font: BODY_FONT, size: 16, color: "999999" }),
            new TextRun({ children: ["\t"], font: BODY_FONT, size: 16 }),
            new TextRun({ text: "March 2026", font: BODY_FONT, size: 16, color: "999999" }),
          ],
          alignment: AlignmentType.LEFT,
          tabStops: [{ type: "right", position: 9360 }],
          border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: BORDER_C } },
          spacing: { after: 60 }
        })
      ]})
    },
    footers: {
      default: new Footer({ children: [
        new Paragraph({
          children: [
            new TextRun({ text: "Platform Engineering  |  AWS Serverless — Personal Assistant", font: BODY_FONT, size: 16, color: "999999" }),
            new TextRun({ children: ["\t"], font: BODY_FONT, size: 16 }),
            new TextRun({ text: "Page ", font: BODY_FONT, size: 16, color: "999999" }),
            new TextRun({ children: [PageNumber.CURRENT], font: BODY_FONT, size: 16, color: "999999" }),
            new TextRun({ text: " of ", font: BODY_FONT, size: 16, color: "999999" }),
            new TextRun({ children: [PageNumber.TOTAL_PAGES], font: BODY_FONT, size: 16, color: "999999" }),
          ],
          tabStops: [{ type: "right", position: 9360 }],
          border: { top: { style: BorderStyle.SINGLE, size: 4, color: BORDER_C } },
          spacing: { before: 60 }
        })
      ]})
    },
    children: [
      // ── COVER ──────────────────────────────────────────────────────
      ...coverBlock(),
      spacer(10),

      // ── 1. EXECUTIVE SUMMARY ───────────────────────────────────────
      sectionHeading("1.  Executive Summary"),
      para([
        run("The ", { size: 20 }),
        run("Dependency Mapping Tool", { bold: true, size: 20 }),
        run(" is a graph-database-backed platform that models every component of our AWS serverless application — and the precise relationships between them — as a continuously queryable, live architecture model stored in Neo4j.", { size: 20 })
      ], { after: 80 }),
      para([run("Engineering teams currently lack a shared, machine-readable map of what depends on what. The consequence is 45-minute incidents, un-scoped regression tests, deployments whose blast radius is unknown until they cause outages, and chaos experiments that are ad-hoc and undocumented. This tool eliminates all four failure modes with a single source of structural truth that feeds directly into observability, resiliency, testing, and chaos engineering workflows.", { size: 20 })], { after: 100 }),
      callout("Bottom line:", "Turn invisible architecture risk into visible, queryable, actionable facts — before incidents, not after.", NAVY, LIGHT_BG),
      spacer(8),

      // ── 2. PROBLEM ────────────────────────────────────────────────
      sectionHeading("2.  Problem Statement"),
      problemTable(),
      spacer(8),

      // ── 3. WHY EXISTING TOOLS DON'T SOLVE IT ─────────────────────
      sectionHeading("3.  Why Existing Tools Do Not Solve This"),
      existingToolsTable(),
      callout("Key insight:", "In a serverless architecture, most dependencies are event-driven and infrastructure-mediated — not network connections. CloudWatch, X-Ray, and service meshes are structurally blind to them. Only a pre-modelled, queryable topology graph can see them.", RED, RED_BG),
      spacer(8),

      // ── 4. PRODUCT VISION ─────────────────────────────────────────
      sectionHeading("4.  Product Vision"),
      new Paragraph({
        children: [new TextRun({ text: "\"Give every engineer — on-call SRE, developer, QA, or chaos practitioner — a single tool that can answer 'what depends on what?' in under two seconds, and derive actionable plans from that answer automatically.\"", font: BODY_FONT, size: 22, italics: true, color: NAVY })],
        shading: { fill: LIGHT_BG, type: ShadingType.CLEAR },
        border: { left: { style: BorderStyle.SINGLE, size: 24, color: RED, space: 10 } },
        spacing: { before: 80, after: 80 },
        indent: { left: 200, right: 200 }
      }),
      spacer(8),

      // ── PAGE BREAK ────────────────────────────────────────────────
      new Paragraph({ children: [new PageBreak()] }),

      // ── 5. CORE USE CASES ─────────────────────────────────────────
      sectionHeading("5.  Core Use Cases"),
      useCaseTable(),
      spacer(8),

      // ── 6. WHAT WE'RE BUILDING ────────────────────────────────────
      sectionHeading("6.  What We Are Building"),
      h3("Core Capabilities"),
      bullet("Interactive graph UI (D3.js) — explore full topology, component subgraphs, workflow paths"),
      bullet("Root cause analysis API — traverse dependency graph from symptom to ranked probable causes"),
      bullet("Blast radius API — compute full downstream impact of any component failure or change"),
      bullet("Change-scoped test planning — query graph to derive minimum test scope for any PR"),
      bullet("Chaos experiment generator — derive structured hypotheses with WHEN/GIVEN/EXPECT from the graph"),
      bullet("Event store integration — correlate topology with real-time deployments, alarms, and anomalies"),
      bullet("Living chaos catalogue — 9 experiments auto-derived from the graph; updates as architecture changes"),
      bullet("CLI + REST API — scriptable for CI/CD pipeline integration"),
      spacer(4),
      h3("What We Are NOT Building"),
      bullet("A monitoring platform or log aggregator (CloudWatch remains the metrics store)"),
      bullet("A distributed tracing system (X-Ray remains the tracing tool)"),
      bullet("A deployment or IaC tool (Terraform remains the infrastructure source of truth)"),
      bullet("A chaos injection platform (we plan experiments; AWS Fault Injection Simulator executes them)"),
      spacer(8),

      // ── 7. CHAOS ENGINEERING FOCUS ───────────────────────────────
      sectionHeading("7.  Chaos Engineering — Initial Experiment Catalogue"),
      para([run("The graph has identified 9 experiments from structural analysis alone. The 6 highest-priority experiments are listed below, ordered by blast radius × coverage gap × workflow criticality.", { size: 19 })], { after: 80 }),
      chaosTable(),
      callout("Note:", "CHX-003 (Cognito failure) breaks every authenticated action in the system simultaneously and is not immediately obvious without querying the graph. It is rated P1.", RED, RED_BG),
      spacer(8),

      // ── 8. SUCCESS METRICS ────────────────────────────────────────
      sectionHeading("8.  Success Metrics"),
      metricsTable(),
      spacer(4),
      h3("Qualitative Success Criteria"),
      bullet("100% of P0 and P1 SPOFs (common-layer, Cognito) have a documented and executed chaos experiment"),
      bullet("Every production incident has a root cause identified by the tool within 5 minutes of alert firing"),
      bullet("Every PR that touches a shared component (common-layer) automatically receives a blast radius comment"),
      bullet("The chaos catalogue is reviewed and updated every sprint as part of the architecture review process"),
      spacer(8),

      // ── PAGE BREAK ────────────────────────────────────────────────
      new Paragraph({ children: [new PageBreak()] }),

      // ── 9. ROADMAP ────────────────────────────────────────────────
      sectionHeading("9.  Phased Roadmap"),
      roadmapTable(),
      spacer(8),

      // ── 10. RISKS & DEPENDENCIES ─────────────────────────────────
      sectionHeading("10.  Risks & Dependencies"),
      new Table({
        width: { size: CONTENT, type: WidthType.DXA },
        columnWidths: [2600, 4400, 3080],
        rows: [
          new TableRow({ children: [
            hCell("Risk", { width: 2600 }),
            hCell("Description", { width: 4400 }),
            hCell("Mitigation", { width: 3080 }),
          ]}),
          ...[
            ["Graph staleness", "Architecture graph diverges from actual deployed infrastructure if not updated in PRs", "Enforce graph update as PR review checklist item; CI check for cypher file changes"],
            ["Neo4j Aura availability", "Tool depends on managed Neo4j; downtime affects root cause and impact APIs", "Graph queries cacheable; event store remains functional independently"],
            ["Event store coverage", "Root cause scoring only as good as events recorded; gaps reduce accuracy", "Phase 2: auto-record deployments via GitHub Actions; Phase 3: auto-ingest CloudWatch alarms"],
            ["Chaos experiment scope creep", "Unplanned experiments run in production environment", "All experiments reviewed and approved before execution; use simulate_fault.py for dry-runs"],
          ].map((row, i) => new TableRow({ children: [
            bodyCell(row[0], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 2600, runOpts: { bold: true, size: 19 } }),
            bodyCell(row[1], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 4400, runOpts: { size: 19 } }),
            bodyCell(row[2], { fill: i % 2 === 0 ? ROW_ALT : WHITE, width: 3080, runOpts: { size: 19 } }),
          ]}))
        ]
      }),
      spacer(8),

      // ── 11. ASK / NEXT STEPS ─────────────────────────────────────
      sectionHeading("11.  Ask & Next Steps"),
      callout("Approval requested:", "Review and sign off on the product scope, phased roadmap, and Phase 2 engineering capacity allocation (estimated 5 engineering days).", NAVY, LIGHT_BG),
      spacer(4),
      para([run("Immediate actions required from stakeholders:", { bold: true, size: 20 })], { after: 40 }),
      bullet("Platform Engineering — allocate Phase 2 capacity for GitHub Actions integration and CI/CD hook"),
      bullet("SRE / On-Call team — review and prioritise the 9-experiment chaos catalogue; schedule CHX-001 game day"),
      bullet("QA — validate change-scoped test planning output on next 3 PRs; provide feedback on test scope accuracy"),
      bullet("Engineering managers — add 'update architecture_graph.cypher' to PR review checklist for all infra changes"),
      spacer(4),
      callout("Phase 1 is complete and live.", "The tool can be accessed today at http://localhost:8050 (run: python -m src.cli ui). Root cause API, impact API, and graph UI are fully functional.", "2E7D32", GREEN_BG),
    ]
  }]
});

Packer.toBuffer(doc).then(buffer => {
  fs.writeFileSync("/Users/nivead/learn/aiml/Personal_Assistant/docs/dependency_mapping_PRD.docx", buffer);
  console.log("PRD written successfully.");
});
