import { ForkKnife } from "@phosphor-icons/react/dist/ssr";

export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-terracotta text-white shadow-warm-sm">
        <ForkKnife size={20} weight="fill" aria-hidden="true" />
      </div>
      {!compact && (
        <div className="leading-tight">
          <p className="text-[19px] font-bold tracking-tight text-ink-display">
            NearBite
          </p>
          <p className="text-[11px] font-medium text-ink-muted">
            Mess &amp; Home Food Near You
          </p>
        </div>
      )}
    </div>
  );
}
