import { NavLink } from 'react-router-dom';
import type { ReactNode } from 'react';
import { useApprovalCount } from '../api/hooks';
import { usePersona } from '../persona/PersonaContext';
import { useSession } from '../session';
import s from './Shell.module.css';

const ROLE_LABEL: Record<string, string> = {
  employee: 'Employee',
  agent: 'Agent',
  approver: 'Approver',
  admin: 'Admin',
  analyst: 'Analyst',
};

export function PersonaSwitcher() {
  const { personas, personaId, setPersona, demo } = usePersona();
  if (!demo) return null;
  return (
    <div className={s.persona}>
      <label htmlFor="persona" className="visually-hidden">
        Viewing as
      </label>
      <select id="persona" value={personaId ?? ''} onChange={(e) => setPersona(e.target.value)}>
        {personas.map((p) => {
          const role = p.roles.filter((r) => r !== 'employee' || p.roles.length === 1).map((r) => ROLE_LABEL[r] ?? r);
          const arm = p.arm ? ` · ${p.arm === 'TREATMENT' ? 'pilot' : 'comparison'}` : '';
          return (
            <option key={p.id} value={p.id}>
              {p.name} · {role.join(', ')}
              {arm}
            </option>
          );
        })}
      </select>
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const { has } = useSession();
  const { demo } = usePersona();
  const approvals = useApprovalCount(has('approver'));
  const pending = approvals.data?.pending ?? 0;
  const link = ({ isActive }: { isActive: boolean }) => `${s.link} ${isActive ? s.active : ''}`;
  return (
    <>
      <header className={s.bar}>
        <NavLink to="/" className={s.mark}>
          ZeroHop
        </NavLink>
        <nav className={s.nav} aria-label="Main">
          {has('employee') && (
            <>
              <NavLink to="/" end className={link}>
                Get help
              </NavLink>
              <NavLink to="/requests" className={link}>
                My requests
              </NavLink>
            </>
          )}
          {has('agent') && (
            <NavLink to="/queue" className={link}>
              Queue
            </NavLink>
          )}
          {has('approver') && (
            <NavLink to="/approvals" className={link}>
              Approvals
              {pending > 0 && (
                <span className={s.badge} aria-label={`${pending} waiting`}>
                  {pending}
                </span>
              )}
            </NavLink>
          )}
          {(has('admin') || has('analyst')) && (
            <NavLink to="/dashboard" className={link}>
              Pilot dashboard
            </NavLink>
          )}
          {has('admin') && (
            <NavLink to="/ops" className={link}>
              Ops
            </NavLink>
          )}
        </nav>
        <PersonaSwitcher />
      </header>
      {demo && <div className={s.strip}>Demo environment: simulated data</div>}
      <main className={s.main}>{children}</main>
    </>
  );
}

export const shell = s;
