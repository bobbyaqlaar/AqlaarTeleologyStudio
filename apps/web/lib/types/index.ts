export type FunctionalUnit =
  | "sales"
  | "marketing"
  | "customer_care"
  | "finance"
  | "procurement_scm"
  | "production"
  | "operations"
  | "hr"
  | "products"
  | "it"
  | "networks";

export type ValueStreamType = "o2c" | "p2p" | "c2m" | "h2r" | "t2r";

export type UserRole = "administrator" | "consultant" | "stakeholder";

export type ApprovalStatus = "draft" | "in_review" | "approved" | "rejected";

export type EngagementStatus = "draft" | "active" | "completed";

export type WizardStep =
  | "scope"
  | "current-flow"
  | "data-model"
  | "target-state"
  | "gap-analysis"
  | "initiatives"
  | "handoff";

export type WorkflowStep =
  | WizardStep
  | "streams"
  | "process"
  | "ontology"
  | "teleology"
  | "connectors"
  | "review";

export type ProcessOrigin = "native" | "copied" | "custom";

export interface EnterpriseFunction {
  id: string;
  label: string;
  standardId?: FunctionalUnit | null;
  isCustom: boolean;
  token: string;
  usageCount?: number;
}

export interface IndustryProfile {
  industry: Industry;
  label: string;
  functionUnits: FunctionalUnit[];
  valueStreams: Array<{ type: string; label: string }>;
}

export interface Participant {
  userId: string;
  displayName: string;
  role: UserRole;
  /** Ids from the engagement's directory, which can hold its own functions. */
  functionUnits?: string[];
}

/** Someone who has signed in and can be put on an engagement. */
export interface Person {
  userId: string;
  name: string;
  username: string | null;
  role: UserRole;
  lastSeenAt: string;
}

export interface PeopleSearch {
  people: Person[];
  /** How many match, shown or not. */
  total: number;
}

export interface ValueStream {
  id: string;
  /** Canonical stream family or `custom-*` slug from Step 1. */
  type: string;
  label?: string;
  enabled?: boolean;
  origin?: ProcessOrigin;
  sourceIndustry?: Industry | null;
  baselineId: string;
  baselineLoaded: boolean;
  approvalStatus: ApprovalStatus;
}

// Per-engagement value-stream config from the industry profile: the stream
// `type` (open string, extensible) plus its industry-appropriate label and provenance.
export interface ValueStreamConfig {
  type: string;
  label: string;
  enabled?: boolean;
  origin?: ProcessOrigin;
  sourceIndustry?: Industry | null;
}

// --- Actor–Method process model (see docs/superpowers/specs/
// 2026-07-13-actor-method-process-model-design.md) ---

export interface ProcessMethodParam {
  direction: "input" | "output";
  name: string;
  conceptUri: string;
  conceptLabel?: string | null;
  required: boolean;
  seq: number;
}

export interface ProcessActor {
  id: string;
  engagementId?: string | null;
  name: string;
  kind: string;
  functionUnit: string;
  description?: string | null;
}

export interface ProcessMethod {
  id: string;
  actorId: string;
  engagementId?: string | null;
  name: string;
  description?: string | null;
  params: ProcessMethodParam[];
}

export interface ProcessStep {
  id: string;
  engagementId: string;
  streamType: string;
  methodId: string;
  seq: number;
  inputBindings: Record<string, string>;
  outputBindings: Record<string, string>;
  label?: string | null;
  method?: ProcessMethod | null;
}

export interface ProcessGlobal {
  id: string;
  engagementId: string;
  streamType: string;
  name: string;
  conceptUri: string;
  conceptLabel?: string | null;
  initialValue?: string | null;
}

export interface ProcessProblem {
  stepId: string;
  seq: number;
  method: string;
  input?: string | null;
  output?: string | null;
  boundTo?: string | null;
  expected?: string;
  expectedLabel?: string | null;
  compatible?: string[];
  kind: string;
  severity?: "error" | "warning";
  message: string;
  suggestions: string[];
}

export interface ProcessModel {
  steps: ProcessStep[];
  globals: ProcessGlobal[];
  problems: ProcessProblem[];
  /**
   * False when the stored BPMN holds something a straight line of steps cannot
   * represent. Editing steps regenerates the diagram, so a step write would
   * delete it. Computed server-side; see process_model_router.py's
   * bpmn_non_representable_nodes.
   */
  stepsEditable: boolean;
  /** Why editing is blocked, in the words the screen shows. Null when it is not. */
  stepsBlockedReason: string | null;
}

// Industry baseline slug. Open-ended: the set of available industries is
// discovered at runtime from GET /api/v1/ontology/baselines (any folder under
// data/baselines/ with stream TTLs). "generic" and "telecom" are always present.
export type Industry = string;

export interface Engagement {
  id: string;
  name: string;
  client: string;
  status: EngagementStatus;
  description?: string;
  industry: Industry;
  participants: Participant[];
  valueStreams: ValueStream[];
  // Per-engagement config resolved from the industry profile (API-backed). Optional
  // so mock/UI-only construction still typechecks; consumers fall back to the full
  // function-unit library / default value-stream order when absent.
  functionUnits?: FunctionalUnit[];
  enterpriseFunctions?: EnterpriseFunction[];
  valueStreamConfig?: ValueStreamConfig[];
  createdAt: string;
  updatedAt: string;
}

export interface CreateEngagementInput {
  name: string;
  client: string;
  description?: string;
  industry?: Industry;
}

export interface UpdateEngagementConfigInput {
  industry?: Industry;
  functionUnits?: string[];
  enterpriseFunctions?: Array<{
    id: string;
    label: string;
    standardId?: string | null;
    isCustom: boolean;
    token: string;
  }>;
  valueStreams: Array<{
    type: string;
    label: string;
    enabled: boolean;
    origin?: ProcessOrigin;
    sourceIndustry?: Industry | null;
  }>;
  autoLoadTemplates?: boolean;
}

/** Real per-step completion, derived from artefact state by the API. */
export interface EngagementProgress {
  scope?: boolean;
  currentFlow?: boolean;
  dataModel?: boolean;
  targetState?: boolean;
  gapAnalysis?: boolean;
  initiatives?: boolean;
  handoff?: boolean;
  streams: boolean;
  process: boolean;
  ontology: boolean;
  teleology: boolean;
  connectors: boolean;
  review: boolean;
  firstLoadedStream: string | null;
}

export type AgentScheduleJobType = "process-tags" | "ontology-links";

export interface AgentSchedule {
  id: string;
  engagementId: string;
  streamType: string;
  jobType: AgentScheduleJobType;
  enabled: boolean;
  intervalHours: number;
  lastRunAt: string | null;
  nextDueAt: string | null;
  updatedAt: string;
}

export interface UpdateAgentScheduleInput {
  streamType: string;
  jobType: AgentScheduleJobType;
  enabled: boolean;
  intervalHours: number;
}

export interface BaselineTemplate {
  id: string;
  streamType: string;
  name: string;
  description: string;
}

export interface AiTagSuggestion {
  functionUnit: string;
  systems: string[];
  rationale: string;
  source?: string;
}

export interface BpmnElementMeta {
  functionUnit?: string;
  /** Ids of the applications this step runs on, from the inventory. */
  systems?: string[];
  /** Display label override (stakeholder-safe; does not rewrite BPMN XML). */
  label?: string;
  /** AI-proposed tags — cleared on accept or dismiss. */
  aiSuggestion?: AiTagSuggestion | null;
}

/** What is known about something the client runs. `null` is "not known" (PB-108). */
export interface PlatformFacts {
  name: string;
  /** An id in the engagement's directory of functions. */
  ownerFunction: string | null;
  ownerContact: string | null;
  origin: "bought" | "built" | null;
  /** `YYYY-MM-DD` */
  inUseSince: string | null;
  inUseSinceApproximate: boolean;
}

export interface ApplicationFacts extends PlatformFacts {
  /** Ids of the platforms it runs on. Empty is "not known". */
  platformIds: string[];
}

interface Stored {
  id: string;
  updatedAt: string;
}

export interface Platform extends PlatformFacts, Stored {}
export interface Application extends ApplicationFacts, Stored {}

/** A vendor's product that this client has not recorded. */
export interface ApplicationSuggestion {
  id: string;
  name: string;
  category: string;
}

export interface Inventory {
  applications: Application[];
  platforms: Platform[];
  suggestions: ApplicationSuggestion[];
}

/** One of the client's two lists. */
export type InventoryList = "applications" | "platforms";

/** What to change on a step. Without `systems`, what is there stays. */
export interface ApplicationTagChange {
  systems?: string[];
  /** Added to the inventory too. `primary` puts it first on the step. */
  newApplication?: { name: string; primary?: boolean };
}

export interface ProcessComment {
  id: string;
  engagementId: string;
  streamType: string;
  authorId: string;
  authorName: string;
  role: UserRole;
  targetType: "bpmn_element";
  targetId: string;
  targetLabel: string;
  functionUnit?: string;
  body: string;
  createdAt: string;
  resolved: boolean;
}

export interface ProcessState {
  engagementId: string;
  streamType: string;
  bpmnXml: string;
  elementMeta: Record<string, BpmnElementMeta>;
  /** Plan S15 — F9. The row's write stamp, as the API returned it. A client
   * quotes it back as `expectedUpdatedAt` so a stale save is refused with 409
   * instead of overwriting a newer one. Optional: a response from an API that
   * predates the field simply carries none (`two-owners-two-cadences`). */
  updatedAt?: string;
}

export interface AiGapSuggestion {
  id: string;
  severity: "warning" | "info";
  elementId?: string;
  elementLabel?: string;
  message: string;
}

/** `gaps/analyze`'s reply. Read `source` with `lib/ai/model-source.ts`. */
export interface GapAnalysis {
  suggestions: AiGapSuggestion[];
  source: string;
}

export interface ShaclViolation {
  focus: string;
  path: string;
  message: string;
  severity: string;
}

export interface OwlClass {
  uri: string;
  label: string;
  functionUnit?: FunctionalUnit;
  linkedBpmnElements: string[];
  mappedConcepts: string[];
  /** Teleology row ids this class supports (ots:supportsGoal). */
  supportsGoals: string[];
  /** Schema.org / DC IRIs linked via equivalentClass or seeds-graph join. */
  equivalentSeeds?: string[];
  /**
   * PB-127: which of `mappedConcepts` are promoted to engagement seeds.
   * `equivalentSeeds` is a class-level fact and cannot answer this per
   * concept. Optional on purpose — an API older than that change omits it,
   * and `conceptSeedState` reads the absence as "the server did not say".
   */
  promotedConcepts?: string[];
  /**
   * PB-126: which of `mappedConcepts` have a curated seed to promote to. Null
   * when the server could not read it, absent from an older API.
   */
  promotableConcepts?: string[] | null;
  /** PB-156: false for a concept that came with the process, which stays. */
  addedByConsultant?: boolean;
}

export type ThesaurusFramework =
  | "apqc"
  | "etom"
  | "sid"
  | "schema"
  | "dc";

export interface ThesaurusConcept {
  uri: string;
  label: string;
  notation?: string;
  definition?: string;
  broaderUri?: string;
}

export interface OntologyEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  edgeType: "subClassOf" | "precedes" | "relation";
}

export interface OntologyGraph {
  graphUri: string;
  classes: OwlClass[];
  edges: OntologyEdge[];
  seedClasses?: OwlClass[];
}

export interface InitializeGraphResult {
  graphUri: string;
  initialized: boolean;
  tripleCount: number;
}

/** A business value (PB-109). `lib/constants/org-themes.ts` names them. */
export type OrgTheme =
  | "revenue"
  | "cost"
  | "cx"
  | "ttm"
  | "ix"
  | "risk"
  | "brand";

export type OrgAmbitions = Record<OrgTheme, string[]>;

/** What the client is for, and what it wants for each business value. */
export interface ClientPurpose {
  statement: string;
  ambitions: OrgAmbitions;
  /** The name of whoever wrote it last. */
  updatedBy: string;
  updatedAt: string;
}

export interface ClientPurposeWrite
  extends Pick<ClientPurpose, "statement" | "ambitions"> {
  /** The `updatedAt` that was opened, or null when there was no purpose. */
  expectedUpdatedAt: string | null;
}

/** Measurable Target State objective (PB-090). */
export interface TeleologyObjective {
  id: string;
  statement: string;
  kpi?: string | null;
  currentValue?: string | null;
  targetValue?: string | null;
  horizon?: string | null;
  ownerFunctionId?: string | null;
}

export interface TeleologyRow {
  id: string;
  engagementId: string;
  streamType: string;
  functionUnit?: string;
  goals: string[];
  gaps: string[];
  ambitions: string[];
  orgAmbitions: OrgAmbitions;
  /** Measurable objectives; when empty, UI may synthesize from goals. */
  objectives?: TeleologyObjective[];
  approvalStatus: ApprovalStatus;
  updatedAt: string;
}

export interface TeleologyMatrix {
  engagementId: string;
  rows: TeleologyRow[];
}

export interface UpdateTeleologyRowInput {
  goals?: string[];
  gaps?: string[];
  ambitions?: string[];
  orgAmbitions?: Partial<OrgAmbitions>;
  objectives?: TeleologyObjective[];
}

export type ConnectorType = "salesforce" | "jira";

export type ConnectorTargetType = "bpmn_task" | "owl_class" | "process_meta";

export type ImportPreviewStatus = "ready" | "conflict" | "unmapped";

export interface ConnectorConnection {
  engagementId: string;
  connectorType: ConnectorType;
  connected: boolean;
  instanceUrl: string;
  lastSyncAt: string | null;
  lastPreviewAt: string | null;
  lastAppliedAt: string | null;
}

export interface FieldMapping {
  id: string;
  engagementId: string;
  connectorType: ConnectorType;
  sourceField: string;
  targetField: string;
  targetType: ConnectorTargetType;
  targetLabel: string;
  streamType: string;
}

export interface ImportPreviewItem {
  id: string;
  sourceField: string;
  sourceValue: string;
  targetField: string;
  targetLabel: string;
  targetType: ConnectorTargetType;
  streamType: string;
  status: ImportPreviewStatus;
  note?: string;
}

export interface ImportPreviewResult {
  connectorType: ConnectorType;
  streamType: string;
  /**
   * The stored extract this preview was matched against. Apply sends it back
   * so the import writes the evidence shown here. Null when the extract
   * failed, in which case nothing was stored and there is nothing to import.
   */
  snapshotId?: string | null;
  items: ImportPreviewItem[];
  summary: {
    ready: number;
    conflict: number;
    unmapped: number;
  };
  error?: string;
}

export interface ApplyImportResult {
  applied: number;
  skipped: number;
  message: string;
}

export interface UpdateFieldMappingInput {
  sourceField?: string;
  targetField?: string;
  targetLabel?: string;
  targetType?: ConnectorTargetType;
}

// --- Alignment (current state vs teleology) --------------------------------

export interface AlignmentScoreBreakdown {
  goalsDefined: number; // /20
  processEvidence: number; // /20
  systemCoverage: number; // /20
  ontologyCoverage: number; // /20
  goalTraceability: number; // /10
  feedbackClear: number; // /10
}

export interface AlignmentUnitEvidence {
  stepCount: number;
  stepsWithSystems: number;
  systems: string[];
  ontologyClasses: number;
  bpmnLinkedClasses: number;
  goalLinkedClasses: number;
  openComments: number;
  commentCount: number;
  stepNames: string[];
}

export interface AlignmentUnit {
  functionUnit: string | null;
  teleologyRowId: string | null;
  approvalStatus: ApprovalStatus;
  goals: string[];
  gaps: string[];
  ambitions: string[];
  orgAmbitions: OrgAmbitions;
  evidence: AlignmentUnitEvidence;
  score: number;
  scoreBreakdown: AlignmentScoreBreakdown;
}

export interface AlignmentStream {
  streamType: string;
  approvalStatus: ApprovalStatus;
  units: AlignmentUnit[];
}

export interface AlignmentReport {
  engagementId: string;
  generatedAt: string;
  streams: AlignmentStream[];
}

// --- Reality ↔ Objectives compare -----------------------------------------

export interface RealityStep {
  id: string;
  name: string;
  functionUnit?: FunctionalUnit | null;
  systems: string[];
  labelOverride?: string | null;
  linkedClassUris: string[];
  linkedGoalRowIds: string[];
}

export interface RealityClass {
  uri: string;
  label: string;
  functionUnit?: FunctionalUnit | null;
  linkedBpmnElements: string[];
  supportedGoalIds: string[];
}

export interface RealityObjectiveRow {
  id: string;
  functionUnit?: FunctionalUnit | null;
  goals: string[];
  gaps: string[];
  ambitions: string[];
  approvalStatus: ApprovalStatus;
  implementingStepIds: string[];
  implementingClassUris: string[];
}

export interface RealityDiff {
  addedStepIds: string[];
  removedStepIds: string[];
  changedStepIds: string[];
  unlinkedToObjectives: number;
  /** False when no process has been stored. That is not a measured diff. */
  customised: boolean;
  /** False when no objective has goals, gaps, or ambitions. */
  teleologyRecorded: boolean;
}

export interface RealityAlignmentSlice {
  streamScore: number;
  unitScores: Record<string, number>;
}

export interface RealityReport {
  engagementId: string;
  streamType: string;
  industry: string;
  baseline: RealityStep[];
  reality: RealityStep[];
  classes: RealityClass[];
  objectives: RealityObjectiveRow[];
  diff: RealityDiff;
  alignment: RealityAlignmentSlice;
}

// --- Solution options + initiatives (gap-bridge agents) --------------------

export type SolutionOptionType =
  | "quick_win"
  | "strategic"
  | "transformational";

export type SolutionStatus = "draft" | "accepted" | "dismissed";

export type ProposedChangeKind =
  | "add_step"
  | "modify_step"
  | "tag_system"
  | "add_class"
  | "link_class_goal"
  | "update_teleology"
  | "other";

export interface ProposedChange {
  kind: ProposedChangeKind;
  description: string;
  targetId?: string | null;
  targetLabel?: string | null;
}

export interface SolutionOption {
  id: string;
  engagementId: string;
  streamType: string;
  functionUnit: FunctionalUnit | null;
  teleologyRowId: string | null;
  title: string;
  optionType: SolutionOptionType;
  rationale: string;
  proposedChanges: ProposedChange[];
  impactedSteps: Array<{ name: string }>;
  impactedClasses: Array<{ label: string; uri?: string | null }>;
  effort: "low" | "medium" | "high";
  impact: "low" | "medium" | "high";
  status: SolutionStatus;
  source: string;
  createdAt: string;
  updatedAt: string;
}

export type InitiativeHorizon = "now" | "next" | "later";

export interface InitiativeStreamLink {
  streamType: string;
  role: string;
  stepNames: string[];
  classLabels: string[];
}

/** What an initiative does to one of the client's applications (PB-108). */
export type ApplicationEffect = "replaces" | "changes";

export interface InitiativeApplication {
  applicationId: string;
  /** What it is called now. */
  name: string;
  effect: ApplicationEffect;
  /** Which features, when it is not all of it. */
  note: string;
}

export interface Initiative {
  id: string;
  engagementId: string;
  name: string;
  narrative: string;
  streams: string[];
  functionUnits: string[];
  streamLinks: InitiativeStreamLink[];
  consolidates: string[];
  orgImpact: Partial<Record<OrgTheme, string>>;
  applications: InitiativeApplication[];
  horizon: InitiativeHorizon;
  status: SolutionStatus;
  /** Where the row came from; `manual` is written by hand. */
  source: string;
  /** A person wrote or changed the content, so a new AI draft keeps it. */
  editedByPerson: boolean;
  createdAt: string;
  updatedAt: string;
}

export type ReviewArtefactType =
  | "value_stream"
  | "teleology_row"
  | "process_feedback"
  | "solution_option"
  | "initiative";

export interface ReviewQueueItem {
  id: string;
  engagementId: string;
  artefactType: ReviewArtefactType;
  streamType: string;
  functionUnit?: string;
  title: string;
  subtitle: string;
  approvalStatus: ApprovalStatus | "open" | "accepted";
  updatedAt: string;
  commentBody?: string;
  targetId?: string;
  teleologyRowId?: string;
  href: string;
}

export interface ReviewSummary {
  inReview: number;
  approved: number;
  rejected: number;
  openFeedback: number;
  /** Consultant-accepted AI drafts. Not stakeholder sign-off. */
  accepted: number;
}

export interface ReviewQueue {
  engagementId: string;
  items: ReviewQueueItem[];
  summary: ReviewSummary;
}

export interface AuditEvent {
  id: number;
  actorId: string;
  actorName: string;
  actorRole: UserRole | string;
  action: string;
  artefactType: string;
  artefactId: string;
  engagementId: string | null;
  detail: Record<string, unknown>;
  createdAt: string;
}
