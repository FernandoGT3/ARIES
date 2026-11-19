import type { ReactNode } from "react";
import { safeUrl } from "../services/contracts";

/**
 * Texto importado (não confiável) com um subconjunto mínimo de Markdown:
 * parágrafos, listas com "-" ou "*", títulos "#" como ênfase, **negrito**,
 * *itálico*, `código` e [rótulo](url). Tudo vira elemento React com texto
 * escapado; nenhum HTML é interpretado. Links só são criados para URLs http(s)
 * sem credenciais, em nova aba e sem acesso à janela de origem; os demais
 * viram texto simples.
 */
const INLINE =
  /(\*\*[^*\n]+\*\*|`[^`\n]+`|\[[^\]\n]+\]\([^)\s]+\)|\*[^*\s\n][^*\n]*\*)/g;

function inline(text: string, key: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  let last = 0;
  let index = 0;
  for (const match of text.matchAll(INLINE)) {
    const token = match[0];
    const start = match.index;
    if (start > last) nodes.push(text.slice(last, start));
    const id = `${key}-${index++}`;
    if (token.startsWith("**"))
      nodes.push(<strong key={id}>{token.slice(2, -2)}</strong>);
    else if (token.startsWith("`"))
      nodes.push(
        <code key={id} className="inline-code">
          {token.slice(1, -1)}
        </code>,
      );
    else if (token.startsWith("[")) {
      const split = token.indexOf("](");
      const label = token.slice(1, split);
      const url = safeUrl(token.slice(split + 2, -1));
      nodes.push(
        url ? (
          <a
            key={id}
            className="text-link"
            href={url}
            target="_blank"
            rel="noopener noreferrer"
          >
            {label}
          </a>
        ) : (
          label
        ),
      );
    } else nodes.push(<em key={id}>{token.slice(1, -1)}</em>);
    last = start + token.length;
  }
  if (last < text.length) nodes.push(text.slice(last));
  return nodes;
}

const BULLET = /^\s*[-*]\s+/;
const HEADING = /^\s*#{1,6}\s+/;

export function SafeText({
  text,
  className = "",
}: {
  text: string | null;
  className?: string;
}) {
  if (!text) return null;
  const blocks = text.replace(/\r\n?/g, "\n").split(/\n{2,}/);
  return (
    <div className={`safe-text ${className}`}>
      {blocks.map((block, b) => {
        const lines = block.split("\n").filter((line) => line.trim() !== "");
        if (lines.length === 0) return null;
        if (lines.every((line) => BULLET.test(line)))
          return (
            <ul key={b} className="plain-list safe-text-list">
              {lines.map((line, l) => (
                <li key={l}>{inline(line.replace(BULLET, ""), `${b}-${l}`)}</li>
              ))}
            </ul>
          );
        return (
          <p key={b}>
            {lines.map((line, l) => (
              <span key={l}>
                {l > 0 && <br />}
                {HEADING.test(line) ? (
                  <strong>
                    {inline(line.replace(HEADING, ""), `${b}-${l}`)}
                  </strong>
                ) : (
                  inline(line, `${b}-${l}`)
                )}
              </span>
            ))}
          </p>
        );
      })}
    </div>
  );
}
