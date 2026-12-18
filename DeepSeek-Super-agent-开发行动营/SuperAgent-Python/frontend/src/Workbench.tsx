import { ServiceStatus } from './ServiceStatus';

export function Workbench() {
  return (
    <div className="layout">
      <aside className="agents">
        <div className="section-title">
          我的 Agent <span>后续实现</span>
        </div>
        <div className="agent-selected">
          <span className="orb">✦</span>
          <div>
            <strong>SuperAgent</strong>
            <small>工作助手</small>
          </div>
        </div>
        <p className="muted side-note">Agent 选择将在后续接入</p>
      </aside>

      <main className="chat">
        <div className="chat-heading">
          <strong>SuperAgent</strong>
          <span>工作台</span>
        </div>
        <div className="welcome">
          <div className="welcome-icon">✦</div>
          <h1>今天，一起完成什么工作？</h1>
          <p>从一个清晰的工作目标开始，让工作有序推进。</p>
          <ServiceStatus />
        </div>
        <div className="composer">
          <textarea
            aria-label="工作目标"
            placeholder="和 SuperAgent 说说，你想完成什么工作？"
            disabled
          />
          <div className="composer-bottom">
            <span>＋ 资料入口 · 后续实现</span>
            <button disabled>发送</button>
          </div>
        </div>
        <p className="disclaimer">聊天、资料与任务功能将在后续课程接入</p>
      </main>

      <aside className="info">
        <div className="profile">
          <span className="orb">✦</span>
          <div>
            <strong>SuperAgent</strong>
            <small>理解目标，协调工作</small>
          </div>
        </div>
        <div className="info-section">
          <h2>工作信息</h2>
          <p>工作信息将在后续课程接入。</p>
        </div>
        <div className="info-section">
          <h2>最近任务</h2>
          <p>暂无任务</p>
        </div>
        <div className="info-section">
          <h2>工作成果</h2>
          <p>暂无工作成果</p>
        </div>
      </aside>
    </div>
  );
}
