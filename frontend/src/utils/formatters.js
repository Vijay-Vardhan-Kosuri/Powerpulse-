/**
 * Utility formatting helpers for PowerPulse electricity portal displays.
 */
export function formatKwh(value, decimals = 2) {
  const num = Number(value ?? 0);
  return `${num.toLocaleString("en-IN", { maximumFractionDigits: decimals })} kWh`;
}

export function formatINR(value) {
  const num = Number(value ?? 0);
  return `Rs. ${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function formatShortDate(isoDate) {
  if (!isoDate) return "—";
  return new Date(isoDate).toLocaleDateString("en-IN");
}
