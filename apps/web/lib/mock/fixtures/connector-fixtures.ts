import type { ConnectorType, FieldMapping, ValueStreamType } from "@/lib/types";

export interface ConnectorFixture {
  connectorType: ConnectorType;
  label: string;
  description: string;
  supportedStreams: ValueStreamType[];
  defaultMappings: Omit<FieldMapping, "id" | "engagementId">[];
}

export const CONNECTOR_FIXTURES: ConnectorFixture[] = [
  {
    connectorType: "salesforce",
    label: "Salesforce",
    description:
      "Pull opportunities, accounts, and orders to pre-fill O2C process steps.",
    supportedStreams: ["o2c", "c2m"],
    defaultMappings: [
      {
        connectorType: "salesforce",
        sourceField: "Opportunity.StageName",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "o2c",
      },
      {
        connectorType: "salesforce",
        sourceField: "Account.CreditScore",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "o2c",
      },
      {
        connectorType: "salesforce",
        sourceField: "Order.FulfillmentStatus",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "o2c",
      },
      {
        connectorType: "salesforce",
        sourceField: "Invoice.Status",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "o2c",
      },
      {
        connectorType: "salesforce",
        sourceField: "Payment.AmountReceived",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "o2c",
      },
      {
        connectorType: "salesforce",
        sourceField: "Product2.Name",
        targetField: "ots:ProductConcept",
        targetType: "owl_class",
        targetLabel: "Product concept",
        streamType: "c2m",
      },
    ],
  },
  {
    connectorType: "jira",
    label: "Jira",
    description:
      "Import issue workflows to pre-fill T2R incident and resolution steps.",
    supportedStreams: ["t2r", "h2r"],
    defaultMappings: [
      {
        connectorType: "jira",
        sourceField: "IssueType.name",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "t2r",
      },
      {
        connectorType: "jira",
        sourceField: "Priority.name",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "t2r",
      },
      {
        connectorType: "jira",
        sourceField: "Status.name",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "t2r",
      },
      {
        connectorType: "jira",
        sourceField: "Resolution.name",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "t2r",
      },
      {
        connectorType: "jira",
        sourceField: "CustomField.slaBreached",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "t2r",
      },
      {
        connectorType: "jira",
        sourceField: "IssueType.name",
        targetField: "",
        targetType: "bpmn_task",
        targetLabel: "",
        streamType: "h2r",
      },
    ],
  },
];

export const CONNECTOR_FIXTURE_MAP = Object.fromEntries(
  CONNECTOR_FIXTURES.map((fixture) => [fixture.connectorType, fixture]),
) as Record<ConnectorType, ConnectorFixture>;
