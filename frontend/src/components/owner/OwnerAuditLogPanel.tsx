"use client";

import { useState } from "react";
import { ClockCounterClockwise } from "@phosphor-icons/react";
import type { AuditLogRecord } from "@/types/owner";

export function OwnerAuditLogPanel({ logs }: { logs: AuditLogRecord[] }) {
  const [expandedId, setExpandedId] = useState<number | null>(null);

  return (
    <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
      <div className="flex items-center gap-2">
        <ClockCounterClockwise size={18} weight="fill" className="text-terracotta" aria-hidden="true" />
        <div>
          <h3 className="text-sm font-bold text-ink-display">Immutable Audit Log</h3>
          <p className="text-xs text-ink-muted">
            Every approved AI proposal, rejection, and direct business change with before/after snapshots.
          </p>
        </div>
      </div>

      {logs.length === 0 ? (
        <p className="mt-4 py-6 text-center text-xs text-ink-muted">
          No audit entries recorded yet.
        </p>
      ) : (
        <div className="mt-4 divide-y divide-border">
          {logs.map((log) => {
            const expanded = expandedId === log.id;
            return (
              <div key={log.id} className="py-3">
                <button
                  type="button"
                  onClick={() => setExpandedId(expanded ? null : log.id)}
                  className="flex w-full flex-wrap items-center justify-between gap-2 text-left"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-ink">#{log.id}</span>
                    <span className="rounded-full bg-terracotta-soft px-2.5 py-0.5 font-mono text-[11px] font-semibold text-terracotta">
                      {log.action}
                    </span>
                    <span className="text-xs text-ink-muted">
                      {log.entity_type}:{log.entity_id} · by {log.actor_name}
                    </span>
                  </div>
                  <span className="text-[11px] text-ink-subtle tabular-nums">
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                </button>
                {expanded && (
                  <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
                    <pre className="overflow-x-auto rounded-xl border border-border bg-canvas p-2.5 font-mono text-[10px] text-ink">
                      {"BEFORE\n" + JSON.stringify(log.before_state_json, null, 2)}
                    </pre>
                    <pre className="overflow-x-auto rounded-xl border border-veg/25 bg-veg-soft/40 p-2.5 font-mono text-[10px] text-ink">
                      {"AFTER\n" + JSON.stringify(log.after_state_json, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
