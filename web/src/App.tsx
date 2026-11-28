import { Navigate, Route, Routes } from 'react-router-dom';
import type { ReactNode } from 'react';
import { useMe, useTaxonomy } from './api/hooks';
import { Shell, PersonaSwitcher, shell } from './components/Shell';
import { usePersona } from './persona/PersonaContext';
import { SessionProvider, homeFor, useSession } from './session';
import { GetHelp } from './pages/GetHelp';
import { MyRequests } from './pages/MyRequests';
import { Queue } from './pages/Queue';
import { Approvals } from './pages/Approvals';
import { Dashboard } from './pages/Dashboard';
import { Ops } from './pages/Ops';

function RequireRole({ roles, children }: { roles: string[]; children: ReactNode }) {
  const { me } = useSession();
  if (!roles.some((r) => me.roles.includes(r))) return <Navigate to={homeFor(me.roles)} replace />;
  return <>{children}</>;
}

function AppRoutes() {
  const { me } = useSession();
  return (
    <Routes>
      <Route
        path="/"
        element={me.roles.includes('employee') ? <GetHelp /> : <Navigate to={homeFor(me.roles)} replace />}
      />
      <Route
        path="/requests"
        element={
          <RequireRole roles={['employee']}>
            <MyRequests />
          </RequireRole>
        }
      />
      <Route
        path="/queue"
        element={
          <RequireRole roles={['agent']}>
            <Queue />
          </RequireRole>
        }
      />
      <Route
        path="/approvals"
        element={
          <RequireRole roles={['approver']}>
            <Approvals />
          </RequireRole>
        }
      />
      <Route
        path="/dashboard"
        element={
          <RequireRole roles={['admin', 'analyst']}>
            <Dashboard />
          </RequireRole>
        }
      />
      <Route
        path="/ops"
        element={
          <RequireRole roles={['admin']}>
            <Ops />
          </RequireRole>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export function App() {
  const { personaId, loading, demo } = usePersona();
  const me = useMe(personaId);
  const taxonomy = useTaxonomy(me.isSuccess);
  if (loading || (personaId && (me.isLoading || taxonomy.isLoading))) {
    return <p className={shell.center}>Loading…</p>;
  }
  if (!me.data || !taxonomy.data) {
    return (
      <div className={shell.center}>
        <p>{demo ? 'Choose who you are to continue.' : 'Sign in through your company account to continue.'}</p>
        <PersonaSwitcher />
      </div>
    );
  }
  return (
    <SessionProvider me={me.data} taxonomy={taxonomy.data}>
      <Shell>
        <AppRoutes />
      </Shell>
    </SessionProvider>
  );
}
