import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { Suspense, lazy, type ReactNode } from 'react';
import { useMe, useTaxonomy } from './api/hooks';
import { Shell, PersonaSwitcher, shell } from './components/Shell';
import { usePersona } from './persona/PersonaContext';
import { SessionProvider, homeFor, useSession } from './session';
import { GetHelp } from './pages/GetHelp';
import { MyRequests } from './pages/MyRequests';
import { Queue } from './pages/Queue';
import { Approvals } from './pages/Approvals';
// Admin-only screens load on demand: employees and agents never download the charts.
const Dashboard = lazy(() => import('./pages/Dashboard').then((m) => ({ default: m.Dashboard })));
const Ops = lazy(() => import('./pages/Ops').then((m) => ({ default: m.Ops })));
// The page a signed approval link opens: no sign-in, outside the shell.
const ApproveFromLink = lazy(() => import('./pages/ApproveFromLink').then((m) => ({ default: m.ApproveFromLink })));
// The guided tour for reviewers: outside the shell, needs no backend, loads on demand.
const Tour = lazy(() => import('./tour/Tour').then((m) => ({ default: m.Tour })));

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
            <Suspense fallback={<p className={shell.center}>Loading…</p>}>
              <Dashboard />
            </Suspense>
          </RequireRole>
        }
      />
      <Route
        path="/ops"
        element={
          <RequireRole roles={['admin']}>
            <Suspense fallback={<p className={shell.center}>Loading…</p>}>
              <Ops />
            </Suspense>
          </RequireRole>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export function App() {
  const { pathname } = useLocation();
  if (pathname === '/approvals/act') {
    return (
      <Suspense fallback={<p className={shell.center}>Loading…</p>}>
        <ApproveFromLink />
      </Suspense>
    );
  }
  if (pathname === '/tour') {
    return (
      <Suspense fallback={<p className={shell.center}>Loading…</p>}>
        <Tour />
      </Suspense>
    );
  }
  return <SignedInApp />;
}

function SignedInApp() {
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
