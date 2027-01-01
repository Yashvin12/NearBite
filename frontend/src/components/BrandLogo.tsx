import { ForkKnife } from "@phosphor-icons/react/dist/ssr";

export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand text-white">
        <ForkKnife size={19} weight="fill" aria-hidden="true" />
      </div>
      {!compact && (
        <div className="leading-tight">
          <p className="text-[18px] font-extrabold tracking-tight text-ink">
            NearBite
          </p>
          <p className="text-[11px] font-medium text-ink-muted">
            Nearby Mess Discovery
          </p>
        </div>
      )}
    </div>
  );
}
