import type { ThesaurusFramework } from "@/lib/types";

export const THESAURUS_FRAMEWORKS: Array<{
  id: ThesaurusFramework;
  label: string;
}> = [
  { id: "apqc", label: "APQC PCF" },
  { id: "etom", label: "TM Forum eTOM" },
  { id: "sid", label: "TM Forum SID" },
  { id: "schema", label: "Schema.org" },
  { id: "dc", label: "Dublin Core" },
];
