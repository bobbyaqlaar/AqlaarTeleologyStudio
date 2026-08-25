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
import {
  getAuthSession,
  setDemoFunctionUnits,
  setDemoIdentity,
  type AuthSession,
} from "@/lib/auth/session";
import {
  canEditElement as scopedCanEditElement,
  canEditUnit as scopedCanEditUnit,
} from "@/lib/auth/scoped-edit";
import type { FunctionalUnit, UserRole } from "@/lib/types";

interface RoleContextValue {
  role: UserRole;
  setRole: (role: UserRole) => void;
  functionUnits: FunctionalUnit[];
  setFunctionUnits: (units: FunctionalUnit[]) => void;
  /** Consultant-only structural / agent actions (legacy name kept). */
  canEdit: boolean;
  canEditAll: boolean;
  canApprove: boolean;
  canEditUnit: (unit: FunctionalUnit | null | undefined) => boolean;
  canEditElement: (unit: FunctionalUnit | null | undefined) => boolean;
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
  const [role, setRole] = useState<UserRole>("consultant");
  const [session, setSession] = useState<AuthSession | null>(null);
  const [functionUnits, setFunctionUnits] = useState<FunctionalUnit[]>([
    "finance",
    "operations",
  ]);

  // Adopt an SSO session (created by /auth/callback) after mount.
  useEffect(() => {
    const existing = getAuthSession();
    if (existing) {
      setSession(existing);
      setRole(roleFromSession(existing));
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
        setRole(roleFromSession(nextSession));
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
      setDemoFunctionUnits(functionUnits);
      return;
    }
    setDemoIdentity(
      role === "stakeholder"
        ? { id: "user-stakeholder-1", name: "Jordan Lee", role }
        : { id: "user-consultant-1", name: "Alex Morgan", role },
    );
    setDemoFunctionUnits(functionUnits);
  }, [role, session, functionUnits]);

  const value = useMemo<RoleContextValue>(() => {
    const canEditAll = role === "consultant";
    const actor = { canEditAll, functionUnits };
    return {
      role,
      setRole,
      functionUnits,
      setFunctionUnits,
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
  }, [role, functionUnits, session]);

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
