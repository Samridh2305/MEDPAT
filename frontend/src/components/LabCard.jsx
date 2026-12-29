const FLAGS = { low: "Low", high: "High" };

function rangeText(lab) {
  if (!lab.reference_range) return "No range on report";
  if (lab.range_status === null) {
    return `Range: ${lab.reference_range} (not compared)`;
  }
  return `Range: ${lab.reference_range}`;
}

function LabCard({ lab }) {
  const flag = FLAGS[lab.range_status];

  return (
    <div className={flag ? "lab-card outside-range" : "lab-card"}>
      <span className="lab-name">{lab.normalized_name || lab.raw_name}</span>

      <span className="lab-value">
        {lab.value} {lab.unit}
      </span>

      {flag && <span className="lab-flag">{flag}</span>}

      <span className="lab-range">{rangeText(lab)}</span>
    </div>
  );
}

export default LabCard;
