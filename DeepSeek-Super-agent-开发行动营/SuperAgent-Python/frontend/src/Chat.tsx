import { AgentMark, ModelIcon, ModelPicker } from './AgentMark';
import {
  PanelLeft,
  SquarePen,
  Search,
  RefreshCw,
  PanelRight,
  ArrowUp,
  Square,
  ListPlus,
  MessageSquare,
} from 'lucide-react';
import { Drawer, api, type Transfer } from './TaskForm';
import { Answer, CopyButton } from './Answer';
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
type Session = {
  updated_at: string;
  cli: string;
  session_id: string;
  title: string;
  status: string;
  error?: string;
};
type Message = {
  run_id: string;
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

type Props = { onTask: (input: Transfer) => void; openTask: (id: string) => void };
function group(date: string) {
  const today = new Date();
  const stamp = new Date(date).toDateString();
  if (stamp === today.toDateString()) return '今天';
  today.setDate(today.getDate() - 1);
  return stamp === today.toDateString() ? '昨天' : '更早';
}

export function Chat({ onTask, openTask }: Props) {
  const [collapsed, toggle] = useState(() => window.innerWidth <= 760);
  const [query, search] = useState('');
  const [menu, showMenu] = useState(false);
  const [info, setInfo] = useState(false);
  const [recent, setRecent] = useState<{ task_id: string; title: string; status: string }[]>();
  const [infoError, setInfoError] = useState(false);
  useEffect(() => {
    if (!info) return;
    const controller = new AbortController();
    setInfoError(false);
    setRecent(undefined);
    api('tasks', undefined, controller.signal)
      .then((data) => setRecent(data.tasks.slice(0, 6)))
      .catch(() => {
        if (!controller.signal.aborted) setInfoError(true);
      });
    return () => controller.abort();
  }, [info]);
  const [choices, setChoices] = useState<string[]>([]);
  const [list, setList] = useState<Session[]>([]);
  const [id, setId] = useState('');
  const [error, setError] = useState('');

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
    if (id && !id.startsWith('draft:')) sessionStorage.setItem('chat', id);
  }, [id]);
  // 草稿只在当前页面存活。首发确认后仍沿用原组件的 key，避免卸载时中断 SSE。
  const [local, setLocal] = useState<{ key: string; cli: string; text: string; sid?: string }>();
  const serial = useRef(0);
  function create(cli: string, text = '') {
    showMenu(false);
    if (window.innerWidth <= 760) toggle(true);
    search('');
    const key = 'draft:' + ++serial.current;
    setLocal({ key, cli, text });
    setId(key);
  }
  const fresh = local && local.key === id ? local : undefined;
  const selected = fresh
    ? { title: '新聊天', cli: fresh.cli }
    : list.find((s) => s.session_id === id);
  const matches = list
    .filter((s) => s.title.toLowerCase().includes(query.trim().toLowerCase()))
    .sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  const start = () => (choices.length === 1 ? void create(choices[0]) : showMenu(true));
  return (
    <div className={'workspace ' + (collapsed ? 'collapsed' : '')}>
      {!collapsed && (
        <>
          <button className="veil" aria-label="关闭会话列表" onClick={() => toggle(true)} />
          <aside className="rail">
            <div className="row">
              <strong>历史会话</strong>
              <button aria-label="收起会话列表" onClick={() => toggle(true)}>
                <PanelLeft />
              </button>
            </div>
            <button className="primary wide" disabled={!choices.length} onClick={start}>
              <SquarePen />
              新建聊天
            </button>
            <label className="search">
              <Search />
              <input
                type="search"
                placeholder="搜索会话"
                value={query}
                onChange={(e) => search(e.target.value)}
              />
            </label>
            <div className="scroll">
              {['今天', '昨天', '更早'].map((label) => {
                const items = matches.filter((s) => group(s.updated_at) === label);
                return (
                  items.length > 0 && (
                    <div key={label}>
                      <h3>{label}</h3>
                      {items.map((s) => (
                        <button
                          key={s.session_id}

                          className={'session ' + (s.session_id === id ? 'selected' : '')}
                          onClick={() => {
                            setId(s.session_id);
                            if (window.innerWidth <= 760) toggle(true);
                          }}
                        >
                          <MessageSquare />
                          <span>{s.title}</span>
                          {s.status === 'running' && <i className="dot running" />}
                        </button>
                      ))}
                    </div>
                  )
                );
              })}
              {!matches.length && (
                <p className="muted">{query ? '没有匹配的会话' : '暂无历史会话'}</p>
              )}
            </div>
            <ServiceStatus />
          </aside>
        </>
      )}
      <main className="chat">
        <header className="heading">
          <div className="inline">
            {collapsed && (
              <button aria-label="展开会话列表" onClick={() => toggle(false)}>
                <PanelLeft />
              </button>
            )}
            <strong>{selected?.title || '工作台'}</strong>
          </div>
          <div className="inline">
            <button
              aria-label="新建会话"
              title="新建聊天"
              disabled={!choices.length}
              onClick={start}
            >
              <SquarePen />
            </button>
            <button onClick={() => setInfo(true)} aria-label="工作信息">
              <PanelRight />
              <span>工作信息</span>
            </button>
          </div>
        </header>
        {error && (
          <p role="alert">
            {error} <button onClick={() => load(!id)}>重试</button>
          </p>
        )}
        <Conversation
          key={local?.sid === id ? local.key : id}
          id={id}

          reload={() => load()}
          onTask={onTask}
          start={start}
          choices={choices}
          switchModel={create}
          initialDraft={fresh?.text ?? ''}
          draftCli={fresh?.cli}
          onSaved={(sid) => {
            setLocal((prev) => (prev?.key === id ? { ...prev, sid, text: '' } : prev));
            setId((prev) => (prev === id ? sid : prev));
            void load();
          }}
        />
      </main>
      {menu && (
        <Drawer title="选择聊天模型" close={() => showMenu(false)}>
          <div className="fields">
            <p>选择模型将新建独立会话。真实模型会消耗额度。</p>
            {choices.map((cli) => (
              <button className="model" key={cli} onClick={() => create(cli)}>
                <ModelIcon cli={cli} />
                {names[cli] || cli}
                <small>
                  {cli === 'mock'
                    ? '本地模拟'
                    : cli === 'deepseek'
                      ? 'Claude Code · DeepSeek'
                      : 'Codex CLI'}
                </small>
              </button>
            ))}
          </div>
        </Drawer>
      )}
      {info && (
        <Drawer title="工作信息" close={() => setInfo(false)}>
          <div className="fields">
            <h3>当前会话</h3>
            <h2>{selected?.title || '未选择会话'}</h2>
            <p>{selected && (names[selected.cli] || selected.cli)}</p>
            <h3>最近任务</h3>
            {infoError
              ? '任务加载失败'
              : !recent
                ? '加载中…'
                : recent.length === 0
                  ? '暂无任务'
                  : recent.map((t) => (
                      <button
                        key={t.task_id}
                        className="session"
                        onClick={() => openTask(t.task_id)}
                      >
                        <i className={'dot ' + t.status} />
                        <span>{t.title}</span>
                      </button>
                    ))}
          </div>
        </Drawer>
      )}
    </div>
  );
}

function Conversation({
  id,
  reload,

  onTask,
  start,
  choices,
  switchModel,
  initialDraft,
  draftCli,
  onSaved,
}: {
  id: string;
  reload: () => void;

  onTask: Props['onTask'];
  start: () => void;
  choices: string[];
  switchModel: (cli: string, text: string) => void;
  initialDraft: string;
  draftCli?: string;
  onSaved: (sid: string) => void;
}) {
  const [history, setHistory] = useState<History | undefined>(() =>
    draftCli
      ? {
          cli: draftCli,
          session_id: '',
          messages: [],
          title: '新聊天',
          status: 'idle',
          updated_at: '',
        }
      : undefined,
  );
  const [draft, setDraft] = useState(initialDraft);
  const [notice, setNotice] = useState('');
  const [phase, setPhase] = useState('');
  const [pending, setPending] = useState('');
  const [reply, setReply] = useState('');
  const [cut, setCut] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const revision = useRef(0);
  async function refresh(sid = id) {
    if (!sid || sid.startsWith('draft:')) return;
    const n = ++revision.current;
    try {
      const data = await request('/' + sid + '/messages');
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
    let savedId = id;
    let warning = '连接已断开，请核对历史后决定是否重发';
    try {
      const path = draftCli ? '/messages' : '/' + id + '/messages';
      const response = await fetch(base + path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: draft, cli: draftCli }),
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
      for await (const { type, data, session_id } of events(response.body)) {
        // 后端确认接收后才清空草稿。流式文字用于即时展示，结束后重新读取已保存的历史。
        if (type === 'accepted') {
          if (draftCli && !abort.signal.aborted) {
            savedId = session_id;
            onSaved(savedId);
          }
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
        await refresh(savedId);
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

  const messages = history?.messages ?? [];
  const users = messages.filter((m) => m.role === 'user');
  const latest = pending || users.at(-1)?.content || '';
  // 历史记录中每一轮的提问和回答共享 run_id，不能用最后一条需求替代旧回答的来源。
  const goals = new Map(users.map((m) => [m.run_id, m.content]));
  const input = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const area = input.current;
    if (area) {
      area.style.height = 'auto';
      area.style.height = area.scrollHeight + 'px';
    }
  }, [draft, id]);
  function transfer(goal: string, answer?: string) {
    if (!goal.trim() || !id) return;
    onTask({
      source: history?.title || '当前会话',
      draft: {
        goal,
        title: Array.from(goal.trim().split('\n')[0]).slice(0, 48).join(''),
        source_session_id: draftCli ? undefined : id,
      },
      answer,
    });
  }
  const canSend = !running && draft.trim().length > 0 && history?.status === 'idle';
  const warning =
    notice ||
    phase ||
    (blocked
      ? '会话阻塞，' + (reasons[history.error ?? ''] || history.error) + '，请新建聊天'
      : history?.status === 'save_failed'
        ? '保存失败，请稍后刷新'
        : running
          ? '运行中，请刷新查看结果'
          : '');
  return (
    <>
      <div className="scroll thread">
        {!messages.length && !pending ? (
          <div className="welcome">
            <div className="hero">
              <AgentMark />
            </div>
            <h1>今天，想完成什么工作？</h1>
            <p>
              {id
                ? '先聊聊想法，准备好后可以转为后台任务。'
                : '新建一次聊天，开始与 SuperAgent 协作。'}
            </p>
            {!id ? (
              <button className="primary" disabled={!choices.length} onClick={start}>
                <SquarePen />
                开始聊天
              </button>
            ) : (
              <div className="prompts">
                {['整理项目周报', '分析运行日志', '梳理需求清单'].map((t) => (
                  <button
                    key={t}
                    className="outline"
                    disabled={!!draft}
                    onClick={() => {
                      setDraft('帮我' + t);
                      input.current?.focus();
                    }}
                  >
                    {t}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <div className="content">
            {messages.map((m) => {
              const user = m.role === 'user';
              const goal = user ? m.content : goals.get(m.run_id);
              return (
                <article key={m.message_id} className={user ? 'user' : 'assistant'}>
                  {user ? (
                    <div className="bubble">{m.content}</div>
                  ) : (
                    <>
                      <strong className="by">
                        <AgentMark />
                        SuperAgent
                      </strong>
                      <Answer text={m.content} />
                    </>
                  )}
                  {(m.error || m.truncated || (m.status && m.status !== 'succeeded')) && (
                    <small>
                      {states[m.status ?? '']} {m.error && (reasons[m.error] || m.error)}{' '}
                      {m.truncated && '回复已截断'}
                    </small>
                  )}
                  <div className="actions">
                    {m.content && <CopyButton text={m.content} />}
                    {goal?.trim() && (
                      <button onClick={() => transfer(goal, user ? undefined : m.content)}>
                        <ListPlus />
                        转为任务
                      </button>
                    )}
                    {m.usage?.source && (
                      <details>
                        <summary>用量详情</summary>
                        {m.usage.source === 'test' ? 'Mock 测试' : m.usage.source} · 输入{' '}
                        {m.usage.input_tokens ?? '未知'} / 输出 {m.usage.output_tokens ?? '未知'}{' '}
                        tokens
                      </details>
                    )}
                  </div>
                </article>
              );
            })}
            {pending && (
              <>
                <article className="user">
                  <div className="bubble">{pending}</div>
                </article>
                <article className="assistant">
                  <strong className="by">
                    <AgentMark active />
                    SuperAgent
                  </strong>
                  <Answer text={reply} />
                  {cut && '回复已截断'}
                </article>
              </>
            )}
            <div ref={end} />
          </div>
        )}
      </div>
      {id && (
        <div className="content dock">
          {warning && <div role="status">{warning}</div>}
          <div className="composer">
            <textarea
              rows={1}
              ref={input}
              aria-label="工作目标"
              placeholder="输入消息，或把需求转为任务…"
              value={draft}
              disabled={!!phase}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  if (canSend) void send();
                }
              }}
            />
            <div className="row">
              <div className="inline">
                {history && (
                  <ModelPicker
                    cli={history.cli}
                    choices={choices}
                    names={names}
                    disabled={running || !!phase}
                    select={(cli) => switchModel(cli, draft)}
                  />
                )}
                <button
                  aria-label="刷新历史"
                  title="刷新历史"
                  disabled={!!phase}
                  onClick={() => {
                    setNotice('');
                    void refresh();
                    reload();
                  }}
                >
                  <RefreshCw />
                </button>
              </div>
              <div className="inline">
                <button
                  className="convert"
                  disabled={!draft.trim() && !latest.trim()}
                  onClick={() => transfer(draft.trim() ? draft : latest)}
                >
                  <ListPlus />
                  {draft.trim() || !latest ? '转为任务' : '最近需求转任务'}
                </button>
                {running ? (
                  <button
                    className="primary send"
                    aria-label="停止"
                    disabled={phase === '发送中'}
                    onClick={stop}
                  >
                    <Square />
                  </button>
                ) : (
                  <button
                    className="primary send"
                    aria-label="发送"
                    disabled={!canSend}
                    onClick={send}
                  >
                    <ArrowUp />
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
