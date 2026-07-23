const THRESHOLDS = [
  { min: 0.66, color: "var(--status-good)", label: "High" },
  { min: 0.33, color: "var(--status-warning)", label: "Medium" },
  { min: 0, color: "var(--status-critical)", label: "Low" },
];

export default function ConfidenceMeter({ value }) {
  const pct = Math.round(value * 100);
  const tier = THRESHOLDS.find((t) => value >= t.min) ?? THRESHOLDS[THRESHOLDS.length - 1];

  return (
    <div className="confidence" role="img" aria-label={`${tier.label} confidence, ${pct}%`}>
      <div className="confidence-track">
        <div className="confidence-fill" style={{ width: `${pct}%`, background: tier.color }} />
      </div>
      <span className="confidence-label">
        {tier.label} · {pct}%
      </span>
    </div>
  );
}
