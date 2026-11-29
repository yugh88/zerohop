import s from './Background.module.css';

/** The one fixed decorative layer: three blurred orbs behind every screen (one floats). */
export function Background() {
  return (
    <div className={s.layer} aria-hidden="true" data-testid="background">
      <span className={`${s.orb} ${s.apricot}`} />
      <span className={`${s.orb} ${s.rose}`} />
      <span className={`${s.orb} ${s.lilac}`} />
    </div>
  );
}
