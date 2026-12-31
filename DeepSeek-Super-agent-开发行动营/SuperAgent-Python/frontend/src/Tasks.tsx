import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  Plus,
  RefreshCw,
  Download,
  FileText,
  ClipboardList,
  Clock3,
} from 'lucide-react';
import { TaskForm, api, type Draft } from './TaskForm';
import './tasks.css';
type Summary = {
  review_status: string;
  cleanup_confirmed: boolean;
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
type Item = {
  created_at: string;
  sequence: number;
  type: string;
  content: string;
  truncated: boolean;
};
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

function awaiting(t: Summary) {
  return !active(t) && t.cleanup_confirmed && t.review_status === 'pending';
}
function shortState(t: Summary) {
  if (t.status !== 'succeeded') return state(t);
  return labels[t.review_status] || '已完成';
}
const filters = ['全部', '进行中', '待审阅', '已结束'];
const eventNames: Record<string, string> = {
  started: '开始执行',
  output: '输出',
  warning: '提醒',
  error: '错误',
  finished: '执行结束',
};
const reasons: Record<string, string> = {
  timed_out: '运行超时',
  service_interrupted: '服务中断',
  nonzero_exit: '程序异常退出',
  cleanup_unconfirmed: '资源回收未确认',
  execution_error: '执行异常',
  no_recent_output: '长时间没有新输出',
};
export function Tasks({ initial }: { initial: string }) {
  const [draft, setDraft] = useState<Draft>();
  const [filter, setFilter] = useState(0);
  const [id, setId] = useState(initial);
  const [tasks, setTasks] = useState<Summary[]>([]);
  const [task, setTask] = useState<Task>();
  const [files, setFiles] = useState<FileItem[]>([]);
  const [events, setEvents] = useState<Item[]>([]);
  const [comment, setComment] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [version, refresh] = useState(0);
  function select(key: string) {
    setId(key);
    setTask(undefined);
    setDraft(undefined);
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
        let running = list.some(active);
        if (id) {
          const path = 'tasks/' + id;
          const current: Task = await get(path);
          running ||= active(current);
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
  }, [id, version]);
  async function submit(action: string, body: object) {
    setBusy(true);
    try {
      const data = await api(action, body);
      select(data.task_id);
    } catch (e) {
      setError(String(e).includes('422') ? '请检查必填内容和长度。' : '操作未确认，请重新查询。');
    } finally {
      setBusy(false);
    }
  }

  const run = task?.run;
  const visible = tasks.filter((t) => [true, active(t), awaiting(t), !active(t)][filter]);
  const reload = () => {
    setError('');
    refresh((v) => v + 1);
  };
  return (
    <main className={'task-grid ' + (id ? 'chosen' : '')}>
      <aside className="rail">
        <div className="row">
          <h2>我的任务</h2>
          <button aria-label="刷新列表" onClick={reload}>
            <RefreshCw />
          </button>
        </div>
        <button className="primary wide" disabled={busy} onClick={() => setDraft({ goal: '' })}>
          <Plus />
          新建任务
        </button>
        {error && !id && (
          <p role="alert">
            {error}
            <button onClick={reload}>重试查询</button>
          </p>
        )}
        <div className="tabs">
          {filters.map((f, i) => (
            <button key={f} aria-pressed={filter === i} onClick={() => setFilter(i)}>
              {f}
            </button>
          ))}
        </div>
        <div className="scroll">
          {visible.map((t) => (
            <button
              className={'task-row ' + (id === t.task_id ? 'selected' : '')}
              disabled={busy}
              key={t.task_id}
              onClick={() => select(t.task_id)}
            >
              <strong>{t.title}</strong>
              <small>
                <i className={'dot ' + (t.status === 'succeeded' ? t.review_status : t.status)} />
                {shortState(t)}
                <time>
                  {new Date(t.created_at).toLocaleString('zh-CN', {
                    month: 'numeric',
                    day: 'numeric',
                    hour: '2-digit',
                    minute: '2-digit',
                  })}
                </time>
              </small>
            </button>
          ))}
          {!visible.length && <p className="muted">暂无匹配的任务</p>}
        </div>
      </aside>
      <section className="scroll detail">
        {id && (
          <button className="back" disabled={busy} onClick={() => select('')}>
            <ArrowLeft />
            返回列表
          </button>
        )}
        {error && id && (
          <p role="alert">
            {error}
            <button onClick={reload}>重试查询</button>
          </p>
        )}
        {task ? (
          <div className="content">
            <div className="row">
              <span className="badge">
                <i className={'dot ' + task.status} />
                {state(task)}
              </span>
              {active(task) && (
                <button
                  className="outline"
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
            </div>
            <h1>{task.title}</h1>
            <small>
              {new Date(task.created_at).toLocaleString('zh-CN')} ·{' '}
              {task.input_template_id === 'member'
                ? '会员功能'
                : task.input_template_id === 'article'
                  ? '内容资料'
                  : '空工作区'}
              {task.source_session_id ? ' · 来自聊天' : ''}
            </small>
            {task.parent_task_id && (
              <button onClick={() => select(task.parent_task_id!)} disabled={busy}>
                查看原任务
              </button>
            )}
            {task.status === 'interrupted' && (
              <p role="alert">请检查旧进程、容器和已执行的外部操作。</p>
            )}
            {run?.error && !active(task) && <p role="alert">{reasons[run.error] || run.error}</p>}
            {!!run?.warnings.length && (
              <p role="status">长时间没有新输出，已提醒 {run.warnings.length} 次</p>
            )}
            <section>
              <h2>任务目标</h2>
              <pre>{task.goal}</pre>
              <h3>验收要求</h3>
              <pre>{task.acceptance_criteria || '未填写'}</pre>
            </section>
            {run && (
              <>
                <section>
                  <h2>结果与交付</h2>
                  {run.cli === 'mock' && run.result ? (
                    <details className="mock-reply">
                      <summary>Mock 模拟输出{run.truncated ? '（已截断）' : ''}</summary>
                      <pre>{run.result}</pre>
                    </details>
                  ) : (
                    <pre>
                      {run.result || '暂无结果'}
                      {run.truncated ? '（输出已截断）' : ''}
                    </pre>
                  )}
                  {files.length ? (
                    files.map((f) => (
                      <a className="file" key={f.artifact_id} href={f.download_url} download>
                        <FileText />
                        {f.name}
                        <small>{f.size} B</small>
                        <Download />
                      </a>
                    ))
                  ) : (
                    <small>暂无交付文件</small>
                  )}
                </section>
                <section>
                  <div className="inline">
                    <h2>人工审阅</h2>
                    <span className="badge">{labels[task.review_status]}</span>
                  </div>
                  {task.reviewer && (
                    <>
                      <small>
                        {task.reviewer} · {new Date(task.reviewed_at).toLocaleString('zh-CN')}
                      </small>
                      <pre>{task.review_comment}</pre>
                    </>
                  )}
                  {run.cleanup_confirmed && !active(task) ? (
                    <>
                      <textarea
                        aria-label="审阅说明"
                        placeholder="审阅说明（选填）"
                        value={comment}
                        onChange={(e) => setComment(e.target.value)}
                      />
                      <div className="actions">
                        {['accepted', 'changes_requested'].map((status) => (
                          <button
                            className={status === 'accepted' ? 'primary' : 'outline'}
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
                            setDraft({
                              goal: task.goal,
                              acceptance_criteria: task.acceptance_criteria,
                              input_template_id: task.input_template_id,
                              parent_task_id: id,
                            })
                          }
                        >
                          创建返工任务
                        </button>
                      </div>
                    </>
                  ) : (
                    <p className="muted">运行结束且确认资源回收后可审阅。</p>
                  )}
                </section>
                <details key={id} open={active(task)}>
                  <summary>
                    <Clock3 />
                    执行过程 · {events.length} 条事件
                  </summary>
                  <ol>
                    {events.map((i) => (
                      <li key={i.sequence}>
                        <small>{new Date(i.created_at).toLocaleTimeString()}</small>{' '}
                        {eventNames[i.type] || i.type}
                        <pre>
                          {i.type === 'output'
                            ? i.content
                            : labels[i.content] || reasons[i.content] || i.content}
                          {i.truncated ? '（已截断）' : ''}
                        </pre>
                      </li>
                    ))}
                  </ol>
                  <details>
                    <summary>原始事件</summary>
                    <pre>{JSON.stringify(events, null, 2)}</pre>
                  </details>
                </details>
                <details>
                  <summary>运行配置与用量</summary>
                  <p>
                    {run.cli} / {run.model || '默认模型'} / {run.environment} · 时限{' '}
                    {run.config.timeout} 秒
                  </p>
                  {run.usage && (
                    <>
                      <small>
                        用量 ·{' '}
                        {run.usage.source === 'test' ? 'Mock 测试' : run.usage.source || '未知'}
                      </small>
                      <pre>{JSON.stringify(run.usage, null, 2)}</pre>
                    </>
                  )}
                  <small>
                    来源会话 {task.source_session_id || '无'} · 父任务 {task.parent_task_id || '无'}
                  </small>
                </details>
              </>
            )}
          </div>
        ) : (
          <div className="welcome">
            <ClipboardList />
            <h1>{id ? '正在读取任务…' : '任务中心'}</h1>
            <p>选择任务查看进度、下载文件或审阅结果。</p>
            <button className="outline" onClick={() => setDraft({ goal: '' })}>
              <Plus />
              创建任务
            </button>
          </div>
        )}
      </section>
      {draft && (
        <TaskForm
          initial={draft}
          close={() => setDraft(undefined)}
          onCreated={(key) => {
            setFilter(0);
            select(key);
          }}
        />
      )}
    </main>
  );
}
