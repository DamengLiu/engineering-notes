import { useEffect, useState } from 'react';
import './tasks.css';

type Draft = {
  goal: string;
  title?: string;
  acceptance_criteria?: string;
  input_template_id?: string | null;
  source_session_id?: string | null;
  parent_task_id?: string | null;
};
type Summary = {
  task_id: string;
  title: string;
  status: string;
  stop_requested: boolean;
  created_at: string;
};
type Task = Summary &
  Draft & {
    review_status: string;
    review_comment: string;
    reviewer: string;
    reviewed_at: string;
    run?: {
      status: string;
      cli: string;
      model: string;
      environment: string;
      config: { timeout: number };
      result: string;
      truncated: boolean;
      error: string;
      usage: Record<string, string | number | null>;
      cleanup_confirmed: boolean;
      warnings: string[];
    };
  };
type Item = { sequence: number; type: string; content: string; truncated: boolean };
type FileItem = { artifact_id: string; name: string; size: number; download_url: string };
const labels: Record<string, string> = {
  queued: '排队中',
  running: '执行中',
  succeeded: '执行完成，待查看结果',
  failed: '执行失败',
  cancelled: '已取消',
  interrupted: '已中断',
  pending: '待审阅',
  accepted: '已接受',
  changes_requested: '要求修改',
};
function active(t: Summary) {
  return ['running', 'queued'].includes(t.status);
}
function state(t: Summary) {
  return t.stop_requested ? '停止中' : labels[t.status];
}
async function api(path: string, body?: object, signal?: AbortSignal) {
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
export function Tasks({ initial }: { initial?: Draft }) {
  const [draft, setDraft] = useState<Draft | undefined>(initial);
  const [id, setId] = useState('');
  const [tasks, setTasks] = useState<Summary[]>([]);
  const [templates, setTemplates] = useState<{ id: string; name: string; description: string }[]>(
    [],
  );
  const [task, setTask] = useState<Task>();
  const [files, setFiles] = useState<FileItem[]>([]);
  const [events, setEvents] = useState<Item[]>([]);
  const [comment, setComment] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [version, refresh] = useState(0);
  function select(key: string, input?: Draft) {
    setId(key);
    setTask(undefined);
    setDraft(input);
    setComment('');
    setError('');
    refresh((v) => v + 1);
  }
  useEffect(() => {
    let timer: number | undefined;
    let controller: AbortController | undefined;
    let cursor = '';
    let history: Item[] = [];
    async function load() {
      window.clearTimeout(timer);
      controller?.abort();
      if (document.hidden) return;
      controller = new AbortController();
      const signal = controller.signal;
      const get = (url: string) => api(url, undefined, signal);
      try {
        const list: Summary[] = (await get('tasks')).tasks;
        if (signal.aborted) return;
        setTasks(list);
        if (draft) {
          const data = await get('input-templates');
          if (!signal.aborted) setTemplates(data.templates);
          return;
        }
        let running = list.some(active);
        if (id) {
          const path = 'tasks/' + id;
          const current: Task = await get(path);
          running = active(current);
          do {
            const page = await get(path + '/events' + (cursor ? '?cursor=' + cursor : ''));
            if (signal.aborted) return;
            history = history.concat(page.events);
            cursor = page.resume_cursor || '';
            if (!page.next_cursor) break;
          } while (true);
          const data = await get(path + '/artifacts');
          if (signal.aborted) return;
          setEvents(history);
          setFiles(data.artifacts);
          setTask(current);
        }
        if (running && !signal.aborted) timer = window.setTimeout(load, 3000);
      } catch {
        if (!signal.aborted) setError('查询失败，之前的数据可能已过期。');
      }
    }
    void load();
    document.addEventListener('visibilitychange', load);
    return () => {
      controller?.abort();
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', load);
    };
  }, [id, version, !!draft]);
  async function submit(action: string, body: object) {
    setBusy(true);
    try {
      const data = await api(action, body);
      select(data.task_id);
    } catch (e) {
      setError(
        String(e).includes('422')
          ? '请检查必填内容和长度。'
          : action === 'tasks'
            ? '创建结果未确认，请先刷新列表核对，再决定是否重新提交。'
            : '操作未确认，请重新查询。',
      );
    } finally {
      setBusy(false);
    }
  }
  const run = task?.run;
  return (
    <div className="task-grid">
      <aside>
        <button className="primary" disabled={busy} onClick={() => select('', { goal: '' })}>
          ＋ 新建任务
        </button>
        <h2>我的任务</h2>
        <button
          onClick={() => {
            setError('');
            refresh((v) => v + 1);
          }}
        >
          刷新列表
        </button>
        {tasks.map((t) => (
          <button
            disabled={busy}
            className={id === t.task_id ? 'picked row' : 'row'}
            key={t.task_id}
            onClick={() => select(t.task_id)}
          >
            {t.title}
            <small>
              {state(t)} · {new Date(t.created_at).toLocaleString()}
            </small>
          </button>
        ))}
      </aside>
      <section>
        {error && (
          <p role="alert">
            {error}{' '}
            <button
              onClick={() => {
                setError('');
                refresh((v) => v + 1);
              }}
            >
              重试查询
            </button>
          </p>
        )}
        {draft ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submit('tasks', draft);
            }}
          >
            <h1>{draft.parent_task_id ? '创建返工任务' : '新建任务'}</h1>
            <p>
              {draft.source_session_id
                ? '已关联聊天，仅提交下方内容。'
                : '确认目标和验收要求后，任务将在后台执行。'}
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
                rows={5}
                value={draft.goal}
                onChange={(e) => setDraft({ ...draft, goal: e.target.value })}
              />
            </label>
            <label>
              验收要求
              <textarea
                rows={3}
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
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} · {t.description}
                  </option>
                ))}
              </select>
            </label>
            <button className="primary" disabled={busy || !draft.goal.trim()}>
              确认创建
            </button>
          </form>
        ) : task ? (
          <>
            <small>
              {state(task)} · {labels[task.review_status]}
            </small>
            <h1>{task.title}</h1>
            {active(task) && (
              <button
                disabled={busy || task.stop_requested}
                onClick={() => submit('tasks/' + id + '/cancel', {})}
              >
                {task.stop_requested
                  ? '停止中'
                  : task.status === 'queued'
                    ? '取消排队'
                    : '停止执行'}
              </button>
            )}
            {task.status === 'interrupted' && (
              <p role="alert">请检查旧进程、容器和已执行的外部操作。</p>
            )}
            <h2>目标与验收</h2>
            <pre>{task.goal}</pre>
            <pre>{task.acceptance_criteria || '未填写验收要求'}</pre>
            <small>
              模板 {task.input_template_id || '无'} · 来源聊天 {task.source_session_id || '无'} ·
              父任务 {task.parent_task_id || '无'}
            </small>
            {run && (
              <>
                <h2>执行过程</h2>
                <small>
                  {run.cli} / {run.model || '默认模型'} / {run.environment} · 时限{' '}
                  {run.config.timeout} 秒
                </small>
                {run.warnings.length > 0 && <p>长时间无输出提醒 {run.warnings.length} 次</p>}
                <div className="log">
                  {events.map((i) => (
                    <pre key={i.sequence}>
                      {i.sequence} · {i.type} {i.content}
                      {i.truncated ? '（已截断）' : ''}
                    </pre>
                  ))}
                </div>
                <h2>结果与文件</h2>
                {run.error && <p role="alert">{run.error}</p>}
                <pre>
                  {run.result || '暂无结果'}
                  {run.truncated ? '（输出已截断）' : ''}
                </pre>
                {files.length
                  ? files.map((f) => (
                      <p key={f.artifact_id}>
                        <a href={f.download_url} download>
                          {f.name}
                        </a>{' '}
                        · {f.size} B
                      </p>
                    ))
                  : '暂无交付文件'}
                {run.usage && (
                  <details>
                    <summary>
                      用量 ·{' '}
                      {run.usage.source === 'test' ? 'Mock 测试' : run.usage.source || '未知'}
                    </summary>
                    <pre>{JSON.stringify(run.usage, null, 2)}</pre>
                  </details>
                )}
                <h2>人工审阅 · {labels[task.review_status]}</h2>
                {task.reviewer && (
                  <p>
                    {task.reviewer} · {task.reviewed_at} {task.review_comment}
                  </p>
                )}
                {run.cleanup_confirmed && !active(task) && (
                  <>
                    <textarea
                      placeholder="审阅说明"
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                    />
                    {['accepted', 'changes_requested'].map((status) => (
                      <button
                        key={status}
                        disabled={busy || task.review_status === status}
                        onClick={() => submit('tasks/' + id + '/review', { status, comment })}
                      >
                        {status === 'accepted' ? '接受结果' : '要求修改'}
                      </button>
                    ))}
                    <button
                      disabled={busy}
                      onClick={() =>
                        select('', {
                          goal: task.goal,
                          acceptance_criteria: task.acceptance_criteria,
                          input_template_id: task.input_template_id,
                          parent_task_id: id,
                        })
                      }
                    >
                      创建返工任务
                    </button>
                  </>
                )}
              </>
            )}
          </>
        ) : (
          !error && (
            <>
              <h1>任务中心</h1>
              <p>
                {id
                  ? '正在读取任务…'
                  : '选择左侧任务查看进度，或新建任务。关闭页面后，后台仍会继续执行。'}
              </p>
            </>
          )
        )}
      </section>
    </div>
  );
}
