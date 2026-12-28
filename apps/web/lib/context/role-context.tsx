"use client";

import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { beginLogin, logout } from "@/lib/auth/oidc";
import {
  msUntilSessionRefresh,
  refreshSession,
} from "@/lib/auth/refresh-session";
import { engagementRole } from "@/lib/auth/engagement-role";
import {
  actorIdentityFromSession,
  defaultIdentityForRole,
  getAuthSession,
  setDemoIdentity,
  type AuthSession,
} from "@/lib/auth/session";
import {
  canEditElement as scopedCanEditElement,
  canEditUnit as scopedCanEditUnit,
} from "@/lib/auth/scoped-edit";
import type { Participant, UserRole } from "@/lib/types";

interface RoleContextValue {
  /** What this person may do here: on an engagement, the lower of the sign-in
   * role and the recorded one (PB-139). */
  role: UserRole;
  signInRole: UserRole;
  setRole: (role: UserRole) => void;
  userId: string;
  functionUnits: readonly string[];
  /** This person's record on the engagement that is open, or null. */
  setParticipantRecord: (record: Participant | null) => void;
  /** Consultant-only structural / agent actions (legacy name kept). */
  canEdit: boolean;
  canEditAll: boolean;
  canApprove: boolean;
  canEditUnit: (unit: string | null | undefined) => boolean;
  canEditElement: (unit: string | null | undefined) => boolean;
  /** SSO session when signed in via Keycloak; null in dev-switcher mode. */
  session: AuthSession | null;
  signIn: () => void;
  signOut: () => void;
}

const RoleContext = createContext<RoleContextValue | null>(null);

export function roleFromSession(session: AuthSession | null): UserRole {
  return session?.role ?? "consultant";
}

export function RoleProvider({ children }: { children: ReactNode }): ReactNode {
  const [signInRole, setSignInRole] = useState<UserRole>("consultant");
  const [session, setSession] = useState<AuthSession | null>(null);
  const [record, setParticipantRecord] = useState<Participant | null>(null);

  // Adopt an SSO session (created by /auth/callback) after mount.
  useEffect(() => {
    const existing = getAuthSession();
    if (existing) {
      setSession(existing);
      setSignInRole(roleFromSession(existing));
    }
  }, []);

  useEffect(() => {
    if (!session) {
      return;
    }

    let cancelled = false;
    const timeoutId = window.setTimeout(() => {
      void refreshSession().then((nextSession) => {
        if (cancelled) {
          return;
        }
        setSession(nextSession);
        setSignInRole(roleFromSession(nextSession));
      });
    }, msUntilSessionRefresh(session));

    return () => {
      cancelled = true;
      window.clearTimeout(timeoutId);
    };
  }, [session]);

  // Keep the demo identity headers in sync with the dev switcher.
  useEffect(() => {
    if (session) {
      return;
    }
    setDemoIdentity(defaultIdentityForRole(signInRole));
  }, [signInRole, session]);

  const value = useMemo<RoleContextValue>(() => {
    const role = engagementRole(signInRole, record?.role);
    const functionUnits = record?.functionUnits ?? [];
    const canEditAll = role === "consultant";
    const actor = { canEditAll, functionUnits };
    return {
      role,
      signInRole,
      setRole: (next) => {
        // Now, not in the effect above: a child's effect runs before it, and
        // would ask the API as the person who was here before.
        setDemoIdentity(defaultIdentityForRole(next));
        setSignInRole(next);
      },
      userId: actorIdentityFromSession(session, signInRole).id,
      functionUnits,
      setParticipantRecord,
      canEdit: canEditAll,
      canEditAll,
      canApprove: role === "stakeholder",
      canEditUnit: (unit) => scopedCanEditUnit(actor, unit),
      canEditElement: (unit) => scopedCanEditElement(actor, unit),
      session,
      signIn: () => {
        void beginLogin(window.location.pathname + window.location.search);
      },
      signOut: () => {
        logout(session);
        setSession(null);
      },
    };
  }, [signInRole, record, session]);

  return (
    <RoleContext.Provider value={value}>{children}</RoleContext.Provider>
  );
}

export function useRole(): RoleContextValue {
  const context = useContext(RoleContext);
  if (!context) {
    throw new Error("useRole must be used within RoleProvider");
  }
  return context;
}
