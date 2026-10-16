import { useId } from "react";

/** Presentation only: counts and denominator belong to the same consulted origin. */
export function CountDistribution({
  label,
  rows,
  total,
}: {
  label: string;
  rows: { label: string; count: number | undefined }[];
  total: number;
}) {
  const caption = useId();
  return (
    <figure className="count-distribution" aria-labelledby={caption}>
      <figcaption id={caption} className="metadata">
        {label} · base: {total} documentos nesta origem
      </figcaption>
      {rows.length ? (
        <ul className="count-list">
          {rows.map((row) => (
            <li key={row.label}>
              <span>{row.label}</span>
              <strong>{row.count ?? "Indisponível"}</strong>
              {row.count !== undefined && (
                <div className="count-track" aria-hidden="true">
                  <div
                    style={{
                      width: `${total > 0 ? Math.min(100, (row.count / total) * 100) : 0}%`,
                    }}
                  />
                </div>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p>Distribuição indisponível.</p>
      )}
    </figure>
  );
}
