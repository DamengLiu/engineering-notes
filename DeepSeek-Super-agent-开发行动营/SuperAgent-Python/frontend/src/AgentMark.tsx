import { Bot, Check, ChevronDown } from 'lucide-react';
import { useRef, useState } from 'react';

export function AgentMark({ active = false }: { active?: boolean }) {
  return <img alt="" className={active ? 'agent-mark thinking' : 'agent-mark'} src="/ascend.svg" />;
}

export function ModelIcon({ cli }: { cli: string }) {
  return cli === 'codex' || cli === 'deepseek' ? (
    <img className="model-icon" alt="" src={'/' + cli + '.svg'} />
  ) : (
    <Bot className="model-icon" aria-hidden color="#687086" />
  );
}

const hints: Record<string, string> = {
  mock: '本地模拟 · 不消耗额度',
  codex: 'OpenAI · Codex CLI',
  deepseek: 'DeepSeek · Claude Code',
};

export function ModelPicker({
  cli,
  choices,
  names,
  disabled,
  select,
}: {
  cli: string;
  choices: string[];
  names: Record<string, string>;
  disabled: boolean;
  select: (value: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  return (
    <div
      className="model-picker"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(e) => {
        if (e.key === 'Escape') {
          setOpen(false);
          trigger.current?.focus();
        }
      }}
    >
      <button
        type="button"
        ref={trigger}
        className="model-trigger"
        data-cli={cli}
        aria-expanded={open}
        disabled={disabled || choices.length < 2}
        onClick={() => setOpen(!open)}
      >
        <ModelIcon cli={cli} />
        {names[cli] || cli}
        {choices.length > 1 && <ChevronDown />}
      </button>
      {open && (
        <div className="model-options" role="group" aria-label="选择模型">
          <small>选择聊天模型</small>
          {choices.map((key) => (
            <button
              type="button"
              disabled={disabled}
              key={key}
              data-cli={key}
              aria-pressed={cli === key}
              onClick={() => {
                setOpen(false);
                trigger.current?.focus();
                if (key !== cli) select(key);
              }}
            >
              <ModelIcon cli={key} />
              <span>
                {names[key] || key}
                <small>{hints[key]}</small>
              </span>
              {key === cli && <Check />}
            </button>
          ))}
          <small>切换会新建会话并保留草稿，真实模型消耗额度。</small>
        </div>
      )}
    </div>
  );
}
