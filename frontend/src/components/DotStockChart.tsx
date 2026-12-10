import { useEffect, useMemo, useRef, useState } from "react"
import { cn } from "@/lib/utils"

export interface StockDatum {
  name: string
  amount: number
  volume: number
}

interface DotStockChartProps {
  data: StockDatum[]
  metric: "units" | "ml"
}

const PLOT_H = 240
const BASELINE_PAD = 26
const PLOT_TOP = 52
const PLOT_AREA_H = PLOT_H - BASELINE_PAD - PLOT_TOP

function formatTick(n: number) {
  return Number.isInteger(n)
    ? n.toLocaleString()
    : n.toLocaleString(undefined, { maximumFractionDigits: 1 })
}

export default function DotStockChart({ data, metric }: DotStockChartProps) {
  const values = useMemo(
    () => data.map((d) => (metric === "units" ? d.amount : d.volume)),
    [data, metric]
  )
  const max = Math.max(1, ...values)
  const [active, setActive] = useState(() => values.indexOf(max))
  const metricRef = useRef(metric)

  useEffect(() => {
    // Only jump back to the tallest bar when the metric changes or the
    // current selection falls out of range — not on every data poll,
    // which would steal the user's hover/focus selection every few seconds.
    if (metricRef.current !== metric) {
      metricRef.current = metric
      setActive(values.indexOf(max))
      return
    }
    setActive((prev) => (prev >= 0 && prev < data.length ? prev : values.indexOf(max)))
  }, [data, metric, max, values])

  if (data.length === 0) {
    return (
      <div className="flex h-[240px] items-center justify-center text-sm text-muted-foreground">
        No stock data available.
      </div>
    )
  }

  const activeDatum = data[active] ?? data[0]
  const activeValue = metric === "units" ? activeDatum.amount : activeDatum.volume
  const activePct = ((active + 0.5) / data.length) * 100

  return (
    <div>
      <div className="flex gap-3">
        <div
          className="flex w-10 flex-none flex-col justify-between text-right text-[11px] tabular-nums text-muted-foreground"
          style={{ height: PLOT_H - BASELINE_PAD, paddingTop: PLOT_TOP }}
        >
          <span>{formatTick(max)}</span>
          <span>{formatTick(max / 2)}</span>
          <span>0</span>
        </div>

        <div className="relative flex-1" style={{ height: PLOT_H }}>
          {[0.5, 1].map((f) => (
            <div
              key={f}
              className="absolute left-0 right-0 border-t border-dashed border-[#e9e3d4]"
              style={{ bottom: BASELINE_PAD + f * PLOT_AREA_H }}
            />
          ))}
          <div
            className="absolute left-0 right-0 border-t border-[#ddd6c8]"
            style={{ bottom: BASELINE_PAD }}
          />

          <div
            className="absolute inset-0 grid"
            style={{ gridTemplateColumns: `repeat(${data.length}, minmax(0, 1fr))` }}
            role="group"
            aria-label="Available blood stock by group"
          >
            {data.map((datum, i) => {
              const labelValue = metric === "units" ? datum.amount : datum.volume
              const fraction = labelValue / max
              const isActive = i === active
              return (
                <button
                  key={datum.name}
                  type="button"
                  aria-pressed={isActive}
                  aria-label={`${datum.name}: ${datum.amount} units, ${datum.volume.toLocaleString()} millilitres available`}
                  onMouseEnter={() => setActive(i)}
                  onFocus={() => setActive(i)}
                  onClick={() => setActive(i)}
                  className="group relative rounded-sm outline-none focus-visible:ring-1 focus-visible:ring-ring"
                >
                  {fraction > 0 && (
                    <span
                      className={cn(
                        "absolute left-1/2 -translate-x-1/2 rounded-t-sm bg-primary transition-[height] duration-300",
                        !isActive && "opacity-75 group-hover:opacity-90"
                      )}
                      style={{
                        bottom: BASELINE_PAD,
                        width: "min(44px, 72%)",
                        height: Math.max(3, fraction * PLOT_AREA_H),
                      }}
                    />
                  )}
                  <span
                    className={cn(
                      "pointer-events-none absolute left-1/2 -translate-x-1/2 text-[11px] font-medium tabular-nums",
                      fraction === 0
                        ? "text-muted-foreground/60"
                        : isActive
                          ? "font-semibold text-foreground"
                          : "text-muted-foreground"
                    )}
                    style={{
                      bottom: `calc(${BASELINE_PAD}px + ${(fraction * PLOT_AREA_H).toFixed(1)}px + 6px)`,
                    }}
                  >
                    {labelValue.toLocaleString()}
                  </span>
                  <span
                    className={cn(
                      "absolute bottom-0 left-1/2 -translate-x-1/2 text-xs font-medium",
                      isActive ? "text-foreground" : "text-muted-foreground"
                    )}
                  >
                    {datum.name}
                  </span>
                </button>
              )
            })}
          </div>

          <span
            className="pointer-events-none absolute top-0 whitespace-nowrap rounded-sm bg-foreground px-2 py-1 text-[11px] font-medium text-background"
            style={{
              left: `${Math.min(91, Math.max(9, activePct))}%`,
              transform: "translateX(-50%)",
            }}
          >
            {activeDatum.amount} units · {activeDatum.volume.toLocaleString()} mL
          </span>
        </div>
      </div>

      <p className="mt-4 text-center text-sm font-medium tabular-nums text-primary" aria-live="polite">
        {activeValue.toLocaleString()} {metric === "units" ? "units" : "mL"} available · {activeDatum.name}
        <span className="font-normal text-muted-foreground">
          {"  "}({metric === "units" ? `${activeDatum.volume.toLocaleString()} mL` : `${activeDatum.amount} units`})
        </span>
      </p>
    </div>
  )
}
