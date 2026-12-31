import { AgentMark } from './AgentMark';
import { useState } from 'react';
import { Layers, MessagesSquare, ListChecks, FolderOpen, Settings2 } from 'lucide-react';
import { Tasks } from './Tasks';
import { Workbench } from './Workbench';
import { PlaceholderPage } from './PlaceholderPage';

const pages = { 工作台: MessagesSquare, 任务: ListChecks, 工作成果: FolderOpen, 管理: Settings2 };
export type Page = keyof typeof pages;
export function App() {
  const [page, setPage] = useState<Page>('工作台');
  const [task, setTask] = useState('');
  return (
    <>
      <header className="topbar">
        <div className="brand">
          <AgentMark />
          SuperAgent
        </div>
        <nav aria-label="主导航">
          {(Object.keys(pages) as Page[]).map((p) => {
            const Icon = pages[p];
            return (
              <button
                key={p}
                aria-current={p === page ? 'page' : undefined}
                onClick={() => {
                  if (p !== page) setTask('');
                  setPage(p);
                }}
              >
                <Icon />
                {p}
              </button>
            );
          })}
        </nav>
        <span className="space">
          <Layers />
          企业工作空间
        </span>
      </header>
      {page === '工作台' ? (
        <Workbench
          openTask={(id) => {
            setTask(id);
            setPage('任务');
          }}
        />
      ) : page === '任务' ? (
        <Tasks initial={task} />
      ) : (
        <PlaceholderPage page={page} />
      )}
    </>
  );
}
