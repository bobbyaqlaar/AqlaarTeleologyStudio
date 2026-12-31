"""Applications a client may well run: suggestions, not anyone's inventory.

The only vendor list (PB-108). A client's own applications are rows in
`applications`; one picked from here keeps the id below.
"""

from __future__ import annotations

from typing import NamedTuple


class Vendor(NamedTuple):
    id: str
    name: str
    category: str


SUGGESTED = (
    Vendor("sap-erp", "SAP S/4HANA", "ERP"),
    Vendor("oracle-erp", "Oracle ERP Cloud", "ERP"),
    Vendor("netsuite", "NetSuite", "ERP"),
    Vendor("salesforce", "Salesforce", "CRM"),
    Vendor("dynamics", "Microsoft Dynamics 365", "CRM"),
    Vendor("hubspot", "HubSpot", "CRM"),
    Vendor("workday", "Workday", "HCM"),
    Vendor("successfactors", "SAP SuccessFactors", "HCM"),
    Vendor("servicenow", "ServiceNow", "ITSM"),
    Vendor("jira", "Jira", "Work management"),
    Vendor("coupa", "Coupa", "Procurement"),
    Vendor("ariba", "SAP Ariba", "Procurement"),
    Vendor("zuora", "Zuora", "Billing"),
    Vendor("stripe", "Stripe", "Payments"),
    Vendor("amdocs", "Amdocs (BSS)", "Telecom BSS"),
    Vendor("netcracker", "Netcracker (OSS)", "Telecom OSS"),
    Vendor("spreadsheet", "Spreadsheets / manual", "Other"),
)

#: Not suggested: a client's own application has a name now. An older screen,
#: or an AI proposal stored before PB-108, can still send it.
CUSTOM = Vendor("custom", "Custom / in-house", "Other")

VENDORS = {vendor.id: vendor for vendor in (*SUGGESTED, CUSTOM)}
VENDOR_ID_BY_NAME = {vendor.name.casefold(): vendor.id for vendor in VENDORS.values()}
