import { useEffect, useRef, useState } from 'react';
import { Check, ArrowRight, MessagesSquare, X } from 'lucide-react';

export type Draft = {
  goal: string;
  title?: string;
  acceptance_criteria?: string;
  input_template_id?: string | null;
  source_session_id?: string | null;
  parent_task_id?: string | null;
};

export type Transfer = { draft: Draft; source: string; answer?: string };
export async function api(path: string, body?: object, signal?: AbortSignal) {
  const res = await fetch('/api/v1/' + path, {
    signal,
    ...(body
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!res.ok) throw Error(String(res.status));
  return (await res.json()).data;
}

export function Drawer({
  children,
  title,
  close,
  locked = false,
}: {
  children: React.ReactNode;
  title: string;
  close: () => void;
  locked?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        if (!locked) close();
      }}
    >
      <header>
        <h2>{title}</h2>
        <button aria-label="关闭" disabled={locked} onClick={close}>
          <X />
        </button>
      </header>
      {children}
    </dialog>
  );
}

export function TaskForm({
  initial,
  source,
  answer,
  onCreated,
  close,
}: {
  initial: Draft;
  source?: string;
  answer?: string;
  onCreated: (id: string) => void;
  close: () => void;
}) {
  const [draft, setDraft] = useState(initial);
  const [include, setInclude] = useState(false);
  const [saved, setSaved] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [templates, setTemplates] = useState<{ id: string; name: string; description: string }[]>();
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const ctl = new AbortController();
    api('input-templates', undefined, ctl.signal)
      .then((data) => setTemplates(data.templates))
      .catch(() => {
        if (!ctl.signal.aborted) setError('输入模板加载失败，请重试。');
      });
    return () => ctl.abort();
  }, [retry]);
  const goal = include && answer ? draft.goal + '\n\n参考回答\n' + answer : draft.goal;
  const tooLong = new TextEncoder().encode(goal).length > 32768;
  async function submit() {
    if (busy || saved || !draft.goal.trim() || tooLong) return;
    setBusy(true);
    setError('');
    try {
      const { task_id } = await api('tasks', { ...draft, goal });
      if (source) setSaved(task_id);
      else onCreated(task_id);
    } catch (e) {
      setError(
        String(e).includes('422')
          ? '请检查内容长度。'
          : '创建结果未确认，请先在任务列表核对，避免重复提交。',
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <Drawer
      close={close}
      locked={busy}
      title={
        saved
          ? '任务已创建'
          : initial.parent_task_id
            ? '创建返工任务'
            : source
              ? '转为任务'
              : '新建任务'
      }
    >
      {saved ? (
        <div className="success">
          <Check />
          <h2>{draft.title || draft.goal.slice(0, 40)}</h2>
          <p>已提交到任务队列，可以继续聊天。</p>
          <div className="actions">
            <button className="outline" onClick={close}>
              继续聊天
            </button>
            <button className="primary" onClick={() => onCreated(saved)}>
              查看任务
              <ArrowRight />
            </button>
          </div>
        </div>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <div className="fields">
            {source && (
              <div className="source">
                <MessagesSquare />
                <span>来源 · {source}</span>
              </div>
            )}
            <p className="muted">
              {source ? '仅提交下方内容，不会自动附带聊天记录。' : '确认后任务将在后台执行。'}
            </p>
            <label>
              标题
              <input
                maxLength={200}
                placeholder="留空时从目标生成"
                value={draft.title || ''}
                onChange={(e) => setDraft({ ...draft, title: e.target.value })}
              />
            </label>
            <label>
              任务目标
              <textarea
                required
                rows={4}
                value={draft.goal}
                onChange={(e) => setDraft({ ...draft, goal: e.target.value })}
              />
            </label>
            {answer && (
              <>
                <label className="include">
                  <input
                    type="checkbox"
                    checked={include}
                    onChange={(e) => setInclude(e.target.checked)}
                  />
                  附带本轮 AI 回答
                </label>
                {include && <pre className="preview">{answer}</pre>}
              </>
            )}
            <label>
              验收要求
              <textarea
                rows={2}
                placeholder="建议写明交付文件与检查方法"
                value={draft.acceptance_criteria || ''}
                onChange={(e) => setDraft({ ...draft, acceptance_criteria: e.target.value })}
              />
            </label>
            <label>
              输入模板
              <select
                value={draft.input_template_id || ''}
                onChange={(e) => setDraft({ ...draft, input_template_id: e.target.value || null })}
              >
                <option value="">空工作区</option>
                {templates?.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} · {t.description}
                  </option>
                ))}
              </select>
            </label>

            {tooLong && <p role="alert">任务目标和附带回答合计超过 32 KiB，请缩短内容。</p>}
            {error && (
              <p role="alert">
                {error}
                {!templates && (
                  <button
                    type="button"
                    onClick={() => {
                      setError('');
                      setRetry((n) => n + 1);
                    }}
                  >
                    重试
                  </button>
                )}
              </p>
            )}
          </div>
          <footer>
            <button type="button" className="outline" onClick={close} disabled={busy}>
              取消
            </button>
            <button
              className="primary"
              disabled={!templates || !draft.goal.trim() || tooLong || busy}
            >
              {busy ? '提交中…' : '确认创建'}
            </button>
          </footer>
        </form>
      )}
    </Drawer>
  );
}
