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

export type UserRole = "consultant" | "stakeholder";

export type ApprovalStatus = "draft" | "in_review" | "approved" | "rejected";

export type EngagementStatus = "draft" | "active" | "completed";

export type WorkflowStep =
  | "streams"
  | "process"
  | "ontology"
  | "teleology"
  | "connectors"
  | "review";

export interface Participant {
  userId: string;
  displayName: string;
  role: UserRole;
  functionUnits?: FunctionalUnit[];
}

export interface ValueStream {
  id: string;
  type: ValueStreamType;
  label?: string;
  enabled?: boolean;
  baselineId: string;
  baselineLoaded: boolean;
  approvalStatus: ApprovalStatus;
}

// Per-engagement value-stream config from the industry profile: the stream
// `type` (open string, extensible) plus its industry-appropriate label.
export interface ValueStreamConfig {
  type: string;
  label: string;
  enabled?: boolean;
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
  functionUnit: FunctionalUnit;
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
  functionUnits: FunctionalUnit[];
  valueStreams: Array<{
    type: string;
    label: string;
    enabled: boolean;
  }>;
}

/** Real per-step completion, derived from artefact state by the API. */
export interface EngagementProgress {
  streams: boolean;
  process: boolean;
  ontology: boolean;
  teleology: boolean;
  connectors: boolean;
  review: boolean;
  firstLoadedStream: ValueStreamType | null;
}

export type AgentScheduleJobType = "process-tags" | "ontology-links";

export interface AgentSchedule {
  id: string;
  engagementId: string;
  streamType: ValueStreamType;
  jobType: AgentScheduleJobType;
  enabled: boolean;
  intervalHours: number;
  lastRunAt: string | null;
  nextDueAt: string | null;
  updatedAt: string;
}

export interface UpdateAgentScheduleInput {
  streamType: ValueStreamType;
  jobType: AgentScheduleJobType;
  enabled: boolean;
  intervalHours: number;
}

export interface BaselineTemplate {
  id: string;
  streamType: ValueStreamType;
  name: string;
  description: string;
  processCount: number;
  ontologyClasses: number;
}

export interface AiTagSuggestion {
  functionUnit: FunctionalUnit;
  systems: string[];
  rationale: string;
  source?: string;
}

export interface BpmnElementMeta {
  functionUnit?: FunctionalUnit;
  /** Enterprise systems realizing this step (system catalog ids). */
  systems?: string[];
  /** Display label override (stakeholder-safe; does not rewrite BPMN XML). */
  label?: string;
  /** AI-proposed tags — cleared on accept or dismiss. */
  aiSuggestion?: AiTagSuggestion | null;
}

export interface SystemDef {
  id: string;
  name: string;
  category: string;
}

export interface ProcessComment {
  id: string;
  engagementId: string;
  streamType: ValueStreamType;
  authorId: string;
  authorName: string;
  role: UserRole;
  targetType: "bpmn_element";
  targetId: string;
  targetLabel: string;
  functionUnit?: FunctionalUnit;
  body: string;
  createdAt: string;
  resolved: boolean;
}

export interface ProcessState {
  engagementId: string;
  streamType: ValueStreamType;
  bpmnXml: string;
  elementMeta: Record<string, BpmnElementMeta>;
}

export interface AiGapSuggestion {
  id: string;
  severity: "warning" | "info";
  elementId?: string;
  elementLabel?: string;
  message: string;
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

export type OrgTheme = "revenue" | "cost" | "cx" | "ttm";

export interface OrgAmbitions {
  revenue: string[];
  cost: string[];
  cx: string[];
  ttm: string[];
}

export interface TeleologyRow {
  id: string;
  engagementId: string;
  streamType: ValueStreamType;
  functionUnit?: FunctionalUnit;
  goals: string[];
  gaps: string[];
  ambitions: string[];
  orgAmbitions: OrgAmbitions;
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
  streamType: ValueStreamType;
}

export interface ImportPreviewItem {
  id: string;
  sourceField: string;
  sourceValue: string;
  targetField: string;
  targetLabel: string;
  targetType: ConnectorTargetType;
  streamType: ValueStreamType;
  status: ImportPreviewStatus;
  note?: string;
}

export interface ImportPreviewResult {
  connectorType: ConnectorType;
  streamType: ValueStreamType;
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
  stepNames: string[];
}

export interface AlignmentUnit {
  functionUnit: FunctionalUnit | null;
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
  streamType: ValueStreamType;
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
}

export interface RealityAlignmentSlice {
  streamScore: number;
  unitScores: Record<string, number>;
}

export interface RealityReport {
  engagementId: string;
  streamType: ValueStreamType;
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
  streamType: ValueStreamType;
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
  streamType: ValueStreamType;
  role: string;
  stepNames: string[];
  classLabels: string[];
}

export interface Initiative {
  id: string;
  engagementId: string;
  name: string;
  narrative: string;
  streams: ValueStreamType[];
  functionUnits: FunctionalUnit[];
  streamLinks: InitiativeStreamLink[];
  consolidates: string[];
  orgImpact: Partial<Record<OrgTheme, string>>;
  horizon: InitiativeHorizon;
  status: SolutionStatus;
  source: string;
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
  streamType: ValueStreamType;
  functionUnit?: FunctionalUnit;
  title: string;
  subtitle: string;
  approvalStatus: ApprovalStatus | "open";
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
