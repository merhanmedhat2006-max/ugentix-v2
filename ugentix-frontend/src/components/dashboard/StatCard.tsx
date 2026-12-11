import { Icon, type IconName } from '../../icons';
import './dashboard.css';

interface Props { label: string; value: number; icon: IconName; tint: string }

export function StatCard({ label, value, icon, tint }: Props) {
  return (
    <div className="stat-card">
      <span className="stat-card__icon" style={{ background: tint }}><Icon name={icon} size={22} /></span>
      <div>
        <p className="stat-card__value">{value}</p>
        <p className="stat-card__label">{label}</p>
      </div>
    </div>
  );
}
