import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

type Page = '工作台' | '任务' | '工作成果' | '管理';
type Status = 'loading' | 'ready' | 'down';
const pages: Page[] = ['工作台', '任务', '工作成果', '管理'];
function App() {
  const [page, setPage] = useState<Page>('工作台');
  const [status, setStatus] = useState<Status>('loading');
  async function checkStatus() {
    setStatus('loading');
    try {
      const response = await fetch('/api/v1/health/ready', { cache: 'no-store' });
      const body = await response.json();
      setStatus(response.ok && body.data?.status === 'ready' ? 'ready' : 'down');
    } catch { setStatus('down'); }
  }
  useEffect(() => { void checkStatus(); }, []);
  return <><header className="topbar"><div className="brand"><span className="brand-mark">✦</span> SuperAgent</div><nav aria-label="主导航">{pages.map(p => <button key={p} className={page === p ? 'active' : ''} onClick={() => setPage(p)}>{p}</button>)}</nav><span className="workspace-label">企业工作空间</span></header>
    {page === '工作台' ? <div className="layout"><aside className="agents"><div className="section-title">我的 Agent <span>后续实现</span></div><div className="agent-selected"><span className="orb">✦</span><div><strong>SuperAgent</strong><small>工作助手</small></div></div><p className="muted side-note">Agent 选择将在后续接入</p></aside>
      <main className="chat"><div className="chat-heading"><strong>SuperAgent</strong><span>工作台</span></div><div className="welcome"><div className="welcome-icon">✦</div><h1>今天，一起完成什么工作？</h1><p>从一个清晰的工作目标开始，让工作有序推进。</p><div className="status-card" role="status"><span className={'dot '+status}></span><span>服务状态：{status === 'loading' ? '检查中' : status === 'ready' ? '可用' : '不可用'}</span><button onClick={() => void checkStatus()} disabled={status === 'loading'}>重试</button></div></div><div className="composer"><textarea aria-label="工作目标" placeholder="和 SuperAgent 说说，你想完成什么工作？" disabled></textarea><div className="composer-bottom"><span>＋ 资料入口 · 后续实现</span><button disabled>发送</button></div></div><p className="disclaimer">聊天、资料与任务功能将在后续课程接入</p></main>
      <aside className="info"><div className="profile"><span className="orb">✦</span><div><strong>SuperAgent</strong><small>理解目标，协调工作</small></div></div><div className="info-section"><h2>工作信息</h2><p>工作信息将在后续课程接入。</p></div><div className="info-section"><h2>最近任务</h2><p>暂无任务</p></div><div className="info-section"><h2>工作成果</h2><p>暂无工作成果</p></div></aside></div> : <main className="page"><h1>{page}</h1>{page === '管理' ? <><p>管理企业的工作配置，以下功能将在后续课程接入。</p><div className="cards">{['用户','Agent','模型','用量'].map(item => <div className="card" key={item}><strong>{item}</strong><span>后续实现</span></div>)}</div></> : <div className="empty"><div>◇</div><h2>暂无{page}</h2><p>{page}功能将在后续课程接入。</p></div>}</main>}
  </>;
}

createRoot(document.getElementById('root')!).render(<App />);
