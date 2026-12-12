import type { CSSProperties } from "react";
import type { PlotStatus } from "@/lib/api";
import { STATUS } from "@/lib/status";

export function StatusBadge({ status }: { status: PlotStatus }) {
  const { label, color, hint } = STATUS[status];
  return (
    <span className="badge" style={{ "--c": color } as CSSProperties} title={hint}>
      {label}
    </span>
  );
}
