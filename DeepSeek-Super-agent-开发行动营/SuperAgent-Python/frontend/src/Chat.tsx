import { useEffect, useRef, useState } from 'react';
import { events } from './stream';
import { ServiceStatus } from './ServiceStatus';

const base = '/api/v1/chat/sessions';
const names: Record<string, string> = {
  mock: 'Mock',
  codex: 'Codex',
  deepseek: 'DeepSeek',
  claude: 'Claude',
};
type Session = { cli: string; session_id: string; title: string; status: string; error?: string };
type Message = {
  message_id: string;
  role: string;
  content: string;
  status?: string;
  truncated?: boolean;
  error?: string;
  usage?: { input_tokens: number | null; output_tokens: number | null; source: string };
};
type History = Session & { messages: Message[] };
const reasons: Record<string, string> = {
  cleanup_unconfirmed: '运行资源尚未确认回收',
  service_interrupted: '服务曾中断，旧任务状态无法确认',
  resume_failed: '恢复原会话失败',
  resume_unavailable: '此轮没有可恢复的会话',
  configuration_changed: '服务端运行配置已改变',
  start_failed: '启动失败',
  nonzero_exit: '程序异常退出',
  agent_error: '助手返回错误',
  protocol_error: '回复格式异常',
  missing_result: '未收到最终结果',
};
const states: Record<string, string> = {
  pending: '等待启动',
  running: '生成中',
  succeeded: '已完成',
  cancelled: '已取消',
  timed_out: '已超时',
  failed: '执行失败',
};
async function request(path = '', post = false, body: object = {}) {
  const response = await fetch(
    base + path,
    post
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!response.ok) throw Error();
  return (await response.json()).data;
}

type Transfer = { onTask: (goal: string, id: string) => void };
export function Chat({ onTask }: Transfer) {
  const [choices, setChoices] = useState<string[]>([]);
  const [list, setList] = useState<Session[]>([]);
  const [id, setId] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const version = useRef(0);
  async function load(select = false) {
    // 多次加载可能乱序返回，只采用最后发起的那次请求，避免旧列表覆盖新会话。
    const n = ++version.current;
    try {
      const { sessions, choices } = await request();
      if (n !== version.current) return;
      setChoices(choices);
      setList(sessions);
      if (select)
        setId(
          sessions.find((s: Session) => s.session_id === sessionStorage.getItem('chat'))
            ?.session_id ??
            sessions[0]?.session_id ??
            '',
        );
      setError('');
    } catch {
      setError('会话列表加载失败');
    }
  }
  useEffect(() => {
    void load(true);
  }, []);
  useEffect(() => {
    if (id) sessionStorage.setItem('chat', id);
  }, [id]);
  async function create(cli: string) {
    ++version.current;
    setBusy(true);
    try {
      const session = await request('', true, { cli });
      setList((previous) => [session, ...previous]);
      setId(session.session_id);
      await load();
    } catch {
      setError('新建失败，请重试');
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="chat">
      <div className="chat-heading">
        <select
          disabled={busy}
          aria-label="会话列表"
          value={id}
          onChange={(e) => setId(e.target.value)}
        >
          {!list.length && <option value="">暂无会话</option>}
          {list.map((s) => (
            <option value={s.session_id} key={s.session_id}>
              【{names[s.cli] ?? s.cli}】{s.title} {s.status === 'running' ? '· 进行中' : ''}
            </option>
          ))}
        </select>
        {choices.length === 1 && (
          <button disabled={busy} onClick={() => create(choices[0])}>
            ＋ 新建聊天
          </button>
        )}
      </div>
      {choices.length > 1 && (
        <div className="providers">
          <strong>新建聊天</strong>
          {choices.map((cli) => (
            <button disabled={busy} key={cli} onClick={() => create(cli)}>
              ＋ {names[cli]}
            </button>
          ))}
          <small>切换模型会新建独立会话。Codex 和 DeepSeek 会消耗真实额度。</small>
        </div>
      )}
      {error && (
        <p role="alert">
          {error} <button onClick={() => load(!id)}>重试</button>
        </p>
      )}
      <Conversation onTask={onTask} busy={busy} key={id} id={id} reload={() => load()} />
    </main>
  );
}
function Conversation({
  id,
  reload,
  busy,
  onTask,
}: Transfer & { busy: boolean; id: string; reload: () => void }) {
  const path = '/' + id + '/messages';
  const [history, setHistory] = useState<History>();
  const [draft, setDraft] = useState('');
  const [notice, setNotice] = useState('');
  const [phase, setPhase] = useState('');
  const [pending, setPending] = useState('');
  const [reply, setReply] = useState('');
  const [cut, setCut] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const revision = useRef(0);
  async function refresh() {
    if (!id) return;
    const n = ++revision.current;
    try {
      const data = await request(path);
      if (n !== revision.current) return;
      setHistory(data);
      setPending('');
      setReply('');
      setCut(false);
    } catch {
      setNotice('历史加载失败，请刷新后核对');
      setHistory(undefined);
    }
  }
  useEffect(() => {
    void refresh();
    // 切换会话时只断开浏览器的读取。用户点击停止才会调用后端的停止接口。
    return () => controller.current?.abort();
  }, []);
  useEffect(() => {
    if (history?.messages.length || pending) end.current?.scrollIntoView({ block: 'nearest' });
  }, [history, reply, pending]);
  async function send() {
    const abort = new AbortController();
    controller.current = abort;
    ++revision.current;
    setPhase('发送中');
    setNotice('');
    let warning = '连接已断开，请核对历史后决定是否重发';
    try {
      const response = await fetch(base + path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: draft }),
        signal: abort.signal,
      });
      if (!response.ok || !response.body) {
        warning =
          response.status === 409
            ? '会话占用或配置已变更，请刷新或新建聊天'
            : response.status === 422
              ? '请检查消息内容与长度'
              : '发送失败，请核对历史';
        return;
      }
      for await (const { type, data } of events(response.body)) {
        // 后端确认接收后才清空草稿。流式文字用于即时展示，结束后重新读取已保存的历史。
        if (type === 'accepted') {
          setPending(draft);
          setDraft('');
          setPhase('等待启动');
        }
        if (type === 'started') setPhase('生成中');
        if (type === 'error') setNotice(data.message);
        if (type === 'output') {
          setReply((r) => r + data.text);
          setCut(data.truncated);
        }
        if (type === 'finished') {
          warning = data.saved ? '' : '保存失败，请稍后刷新';
          break;
        }
      }
    } catch {
      /* 未收到 accepted 时也必须查询历史 */
    } finally {
      if (!abort.signal.aborted) {
        setNotice(warning);
        await refresh();
        reload();
        setPhase('');
      }
    }
  }
  async function stop() {
    setNotice('停止中');
    try {
      const data = await request('/' + id + '/stop', true);
      if (!data.accepted || !phase) {
        await refresh();
        setNotice(data.accepted ? '停止中，请稍后刷新' : '');
      }
    } catch {
      setNotice('停止请求失败，请重试');
    }
  }
  const running = !!phase || history?.status === 'running';
  const blocked = history?.status === 'blocked';
  return (
    <>
      {!history?.messages.length && !pending ? (
        <div className="welcome">
          <div className="welcome-icon">✦</div>
          <h1>今天，一起完成什么工作？</h1>
          <p>
            {id
              ? '从一个清晰的工作目标开始，让工作有序推进。'
              : '新建聊天，开始与 SuperAgent 对话。'}
          </p>
          <ServiceStatus />
        </div>
      ) : (
        <div className="thread">
          {history?.messages.map((m) => (
            <article className={m.role} key={m.message_id}>
              <strong>{m.role === 'user' ? '我' : 'SuperAgent'}</strong>
              <div>{m.content}</div>
              <small>
                {states[m.status ?? '']} {m.error && (reasons[m.error] ?? m.error)}{' '}
                {m.truncated && '回复已截断'}{' '}
                {m.usage?.source &&
                  ` · ${m.usage.source === 'test' ? '测试' : m.usage.source} · 输入 ${m.usage.input_tokens ?? '未知'} / 输出 ${m.usage.output_tokens ?? '未知'} tokens`}
              </small>
            </article>
          ))}
          {pending && (
            <>
              <article className="user">
                <strong>我</strong>
                <div>{pending}</div>
              </article>
              <article>
                <strong>SuperAgent</strong>
                <div>{reply}</div>
                {cut && '回复已截断'}
              </article>
            </>
          )}
          <div ref={end} />
        </div>
      )}
      <div className="composer">
        <div role="status">
          {notice ||
            phase ||
            (blocked
              ? `会话已阻塞（${reasons[history.error ?? ''] ?? history.error}），请新建聊天`
              : history?.status === 'save_failed'
                ? '保存失败，请稍后刷新'
                : running
                  ? '运行中，刷新查看结果'
                  : '')}
        </div>
        {history?.cli && (
          <strong className="active-cli">当前 · {names[history.cli] ?? history.cli}</strong>
        )}
        <textarea
          aria-label="工作目标"
          placeholder={id ? '和 SuperAgent 说说，你想完成什么工作？' : '请先新建聊天'}
          value={draft}
          disabled={busy || !id || !!phase}
          onChange={(e) => setDraft(e.target.value)}
        />
        <div className="composer-bottom">
          <button
            disabled={busy || !id || !!phase}
            onClick={() => {
              setNotice('');
              void refresh();
              reload();
            }}
          >
            刷新历史
          </button>
          {running ? (
            <button disabled={phase === '发送中'} onClick={stop}>
              停止
            </button>
          ) : (
            <button disabled={busy || !draft.trim() || history?.status !== 'idle'} onClick={send}>
              发送
            </button>
          )}
        </div>
      </div>
      <p className="disclaimer">
        <button disabled={busy || !id || !!phase} onClick={() => onTask(draft, id)}>
          用草稿创建任务
        </button>{' '}
        仅预填目标，确认后执行
      </p>
    </>
  );
}
