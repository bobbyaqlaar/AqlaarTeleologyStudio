/**
 * PB-127 — is THIS concept an engagement seed?
 *
 * `thesaurus-panel.tsx` used to answer with `equivalentSeeds.length > 0`.
 * `equivalentSeeds` is a property of the CLASS, so one promoted concept turned
 * `Demote` on for every promotable concept the class had, and the click sent a
 * concept URI that had never been promoted. The panel could not do better: it
 * holds concept URIs (`…/thesaurus/schema/Order`) and seed IRIs
 * (`https://schema.org/Order`) and nothing that relates them.
 *
 * The API now sends `promotedConcepts`. The third state below is the point of
 * this module: when the server did not say, the screen says it does not know
 * rather than guessing, because guessing was the defect.
 */

export type ConceptSeedState = "promoted" | "not-promoted" | "unknown";

/** Only the two fields this decision needs, so any class shape can be asked. */
export interface SeedBearingClass {
  promotedConcepts?: string[];
  equivalentSeeds?: string[];
}

export function conceptSeedState(
  owlClass: SeedBearingClass | null,
  conceptUri: string,
): ConceptSeedState {
  if (!owlClass) {
    return "unknown";
  }
  const promoted = owlClass.promotedConcepts;
  if (promoted) {
    // The pairing is the answer. The class-level seed list is not consulted:
    // a stale `owl:equivalentClass` must not make a concept look promoted.
    return promoted.includes(conceptUri) ? "promoted" : "not-promoted";
  }
  // No pairing. If the class carries no seed at all then nothing is promoted
  // and that is knowable; if it carries one, which concept it belongs to is
  // not, and this server cannot be asked.
  return (owlClass.equivalentSeeds ?? []).length > 0 ? "unknown" : "not-promoted";
}

/**
 * PB-126 — does this concept have a curated seed to promote to?
 *
 * The server's list decides. Without one (it could not be read, or the API is
 * older) only Schema.org and Dublin Core qualify: every concept in those two
 * has a seed, while most APQC concepts have none. A concept that is already
 * promoted counts too, so its Demote does not disappear with the list.
 */
export function isPromotableConcept(
  owlClass: {
    promotableConcepts?: string[] | null;
    promotedConcepts?: string[];
  } | null,
  conceptUri: string,
): boolean {
  return (
    owlClass?.promotableConcepts?.includes(conceptUri) ??
    (conceptUri.includes("/thesaurus/schema/") ||
      conceptUri.includes("/thesaurus/dc/") ||
      (owlClass?.promotedConcepts ?? []).includes(conceptUri))
  );
}

/** The per-row label. Short, because it sits on one row of several. */
export function describeUnknownSeedBadge(): string {
  return "Seed state unknown";
}

/** The explanation. Said once for the whole list, not once per row. */
export function describeUnknownSeedState(): string {
  return (
    "This class has an engagement seed, but the server did not say which " +
    "concept it belongs to. Reload the graph to find out."
  );
}
