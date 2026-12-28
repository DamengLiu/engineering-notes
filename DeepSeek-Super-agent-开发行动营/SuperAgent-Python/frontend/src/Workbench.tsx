import { Chat } from './Chat';

export function Workbench({ onTask }: { onTask: (goal: string, id: string) => void }) {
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

      <Chat onTask={onTask} />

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
          <p>请在顶部「任务」查看进度</p>
        </div>
        <div className="info-section">
          <h2>工作成果</h2>
          <p>暂无工作成果</p>
        </div>
      </aside>
    </div>
  );
}
