import { useState } from 'react';
import { Copy, Check } from 'lucide-react';
import Markdown from 'react-markdown';
import gfm from 'remark-gfm';
export function CopyButton({ text }: { text: string }) {
  const [state, setState] = useState('');
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState('已复制');
    } catch {
      setState('请手动复制');
    }
    setTimeout(() => setState(''), 1800);
  }
  return (
    <button onClick={copy} aria-label="复制">
      {state === '已复制' ? <Check /> : <Copy />}
      {state || '复制'}
    </button>
  );
}
export function Answer({ text }: { text: string }) {
  return (
    <div className="answer">
      <Markdown
        skipHtml
        remarkPlugins={[gfm]}
        components={{
          img: ({ alt }) => <span>{alt}</span>,
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noreferrer">
              {children}
            </a>
          ),
          table: ({ children }) => (
            <div className="overflow">
              <table>{children}</table>
            </div>
          ),
          pre: ({ children }) => <div className="code">{children}</div>,
          code: ({ className, children }) => {
            const lang = className?.replace('language-', '');
            const value = String(children);
            return lang || value.endsWith('\n') ? (
              <>
                <div className="code-head">
                  {lang || '文本'}
                  <CopyButton text={value} />
                </div>
                <pre>
                  <code>{children}</code>
                </pre>
              </>
            ) : (
              <code>{children}</code>
            );
          },
        }}
      >
        {text}
      </Markdown>
    </div>
  );
}
